import unittest

from agent import actions


class ParseTest(unittest.TestCase):
    def test_fenced_json(self):
        out = actions.parse_llm_output('Voici: ```json\n{"action":"click","x":1,"y":2}\n``` fin')
        self.assertEqual(out, {"action": "click", "x": 1, "y": 2})

    def test_plain_json(self):
        out = actions.parse_llm_output('{"action":"done","reason":"ok"}')
        self.assertEqual(out["action"], "done")

    def test_no_json(self):
        with self.assertRaises(actions.ActionError):
            actions.parse_llm_output("je ne sais pas quoi faire")

    def test_bad_json(self):
        with self.assertRaises(actions.ActionError):
            actions.parse_llm_output("{action: cassé}")


class ValidateTest(unittest.TestCase):
    def test_click_ok(self):
        a = actions.validate({"action": "click", "x": 10, "y": 20}, (1920, 1080))
        self.assertEqual(a["button"], "left")

    def test_click_out_of_bounds(self):
        with self.assertRaises(actions.ActionError):
            actions.validate({"action": "click", "x": 5000, "y": 20}, (1920, 1080))

    def test_unknown_action(self):
        with self.assertRaises(actions.ActionError):
            actions.validate({"action": "rm_rf"}, (1920, 1080))

    def test_bad_button(self):
        with self.assertRaises(actions.ActionError):
            actions.validate({"action": "click", "x": 1, "y": 1, "button": "weird"})

    def test_type_too_long(self):
        with self.assertRaises(actions.ActionError):
            actions.validate({"action": "type", "text": "x" * 5000})

    def test_key(self):
        a = actions.validate({"action": "key", "keys": ["command", "s"]})
        self.assertEqual(a["keys"], ["command", "s"])
        with self.assertRaises(actions.ActionError):
            actions.validate({"action": "key", "keys": []})

    def test_scroll_partial_coords(self):
        with self.assertRaises(actions.ActionError):
            actions.validate({"action": "scroll", "clicks": 3, "x": 10})

    def test_wait_bounds(self):
        with self.assertRaises(actions.ActionError):
            actions.validate({"action": "wait", "seconds": 999})
        a = actions.validate({"action": "wait", "seconds": 2})
        self.assertEqual(a["seconds"], 2.0)

    def test_drag(self):
        a = actions.validate({"action": "drag", "from": [0, 0], "to": [100, 100]}, (1920, 1080))
        self.assertEqual(a["to"], [100, 100])

    def test_done(self):
        a = actions.validate({"action": "done", "reason": "fini"})
        self.assertEqual(a["reason"], "fini")

    def test_not_dict(self):
        with self.assertRaises(actions.ActionError):
            actions.validate(["click"])


if __name__ == "__main__":
    unittest.main()
