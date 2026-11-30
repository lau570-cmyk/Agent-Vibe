import os
import tempfile
import unittest

from agent import control, loop, screen
from agent.policy import Policy


class FakeLLM:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0

    def chat(self, messages):
        self.calls += 1
        if self.responses:
            return self.responses.pop(0)
        return '{"action":"done","reason":"fin"}'


class LoopTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._cap = screen.capture_png_bytes
        self._jpg = screen.png_to_jpeg
        self._exec = control.execute
        self._size = control.screen_size
        screen.capture_png_bytes = lambda max_width=1440: b"fakepng"
        screen.png_to_jpeg = lambda png, max_width=1280, quality=80: b"fakejpg"
        control.screen_size = lambda: (1920, 1080)
        self.executed = []
        control.execute = lambda a: self.executed.append(a) or "ok"

    def tearDown(self):
        screen.capture_png_bytes = self._cap
        screen.png_to_jpeg = self._jpg
        control.execute = self._exec
        control.screen_size = self._size

    def _agent(self, llm, **kw):
        return loop.Agent(llm, run_dir=os.path.join(self.tmp, "run"), log=lambda *a: None, **kw)

    def test_done_stops(self):
        llm = FakeLLM(['{"action":"click","x":5,"y":5}', '{"action":"done","reason":"fait"}'])
        hist = self._agent(llm, max_steps=10).run("test")
        self.assertEqual(hist[-1]["type"], "done")
        self.assertEqual(llm.calls, 2)
        self.assertEqual(len(self.executed), 1)

    def test_max_steps(self):
        llm = FakeLLM(['{"action":"click","x":1,"y":1}'] * 10)
        hist = self._agent(llm, max_steps=3).run("test")
        self.assertEqual(hist[-1]["type"], "max_steps")
        self.assertEqual(llm.calls, 3)

    def test_invalid_then_recover(self):
        llm = FakeLLM(['pas de json ici', '{"action":"done","reason":"ok"}'])
        hist = self._agent(llm, max_steps=5).run("test")
        self.assertEqual(hist[-1]["type"], "done")
        self.assertTrue(any(h["type"] == "error" for h in hist))

    def test_too_many_errors_aborts(self):
        llm = FakeLLM(["rien"] * 10)
        hist = self._agent(llm, max_steps=10).run("test")
        self.assertEqual(hist[-1]["type"], "abort")

    def test_confirmation_denied_continues(self):
        llm = FakeLLM(['{"action":"click","x":1,"y":1}', '{"action":"done","reason":"ok"}'])
        policy = Policy(require_confirmation=True, confirm_callback=lambda a: False)
        hist = self._agent(llm, max_steps=5, policy=policy).run("test")
        self.assertTrue(any(h["type"] == "denied" for h in hist))
        self.assertEqual(hist[-1]["type"], "done")
        self.assertEqual(self.executed, [])

    def test_stuck_detection(self):
        llm = FakeLLM(['{"action":"click","x":1,"y":1}'] * 4 + ['{"action":"done","reason":"ok"}'])
        hist = self._agent(llm, max_steps=6).run("test")
        self.assertTrue(any(h["type"] == "stuck" for h in hist))
        self.assertEqual(hist[-1]["type"], "done")

    def test_images_similar(self):
        import io

        from PIL import Image

        def png(color):
            buf = io.BytesIO()
            Image.new("RGB", (100, 100), color).save(buf, format="PNG")
            return buf.getvalue()

        self.assertTrue(loop._images_similar(png((255, 255, 255)), png((255, 255, 255))))
        self.assertFalse(loop._images_similar(png((255, 255, 255)), png((0, 0, 0))))
        self.assertFalse(loop._images_similar(b"pas une image", b"non plus"))

    def test_no_change_event_when_screen_static(self):
        import io

        from PIL import Image

        buf = io.BytesIO()
        Image.new("RGB", (800, 600), (30, 30, 30)).save(buf, format="PNG")
        static_png = buf.getvalue()
        screen.capture_png_bytes = lambda max_width=1440: static_png
        llm = FakeLLM(['{"action":"click","x":1,"y":1}'] * 3 + ['{"action":"done","reason":"ok"}'])
        hist = self._agent(llm, max_steps=6).run("test")
        self.assertTrue(any(h["type"] == "no_change" for h in hist))
        self.assertEqual(hist[-1]["type"], "done")

    def test_screenshots_saved(self):
        llm = FakeLLM(['{"action":"screenshot"}', '{"action":"done","reason":"ok"}'])
        agent = self._agent(llm, max_steps=5)
        agent.run("test")
        files = os.listdir(agent.run_dir)
        self.assertIn("step-001.png", files)
        self.assertIn("step-002.png", files)

    def test_trim_images_keeps_only_last(self):
        msgs = [
            {"role": "user", "text": "a", "image": "AAA"},
            {"role": "assistant", "text": "b"},
            {"role": "user", "text": "c", "image": "BBB"},
        ]
        out = loop._trim_images(msgs)
        self.assertNotIn("image", out[0])
        self.assertNotIn("image", out[1])
        self.assertEqual(out[2]["image"], "BBB")

    def test_llm_retry_then_success(self):
        class FlakyLLM:
            def __init__(self):
                self.calls = 0

            def chat(self, messages):
                self.calls += 1
                if self.calls == 1:
                    raise RuntimeError("HTTP 400")
                return '{"action":"done","reason":"ok"}'

        llm = FlakyLLM()
        hist = self._agent(llm, max_steps=5).run("test")
        self.assertEqual(hist[-1]["type"], "done")
        self.assertEqual(llm.calls, 2)
        self.assertTrue(any(h["type"] == "llm_error" for h in hist))

    def test_llm_retry_exhausted_aborts(self):
        class DeadLLM:
            def chat(self, messages):
                raise RuntimeError("HTTP 400")

        hist = self._agent(DeadLLM(), max_steps=5).run("test")
        self.assertEqual(hist[-1]["type"], "abort")
        self.assertIn("appel au modèle impossible", hist[-1]["reason"])

    def test_http400_trims_history_then_recovers(self):
        class Flaky400:
            def __init__(self):
                self.calls = 0

            def chat(self, messages):
                self.calls += 1
                if self.calls == 3:
                    raise RuntimeError("HTTP 400 depuis ...: bad request body")
                if self.calls < 3:
                    return '{"action":"click","x":1,"y":1}'
                return '{"action":"done","reason":"ok"}'

        hist = self._agent(Flaky400(), max_steps=8).run("test")
        self.assertEqual(hist[-1]["type"], "done")
        self.assertTrue(any(h["type"] == "llm_trim" for h in hist))


if __name__ == "__main__":
    unittest.main()
