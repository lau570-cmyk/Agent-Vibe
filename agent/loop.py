import json
import os
import time

from . import actions, control, screen
from .policy import Policy

SYSTEM_PROMPT = (
    "Tu es un agent autonome qui pilote un ordinateur Mac en regardant son écran. "
    "À chaque étape, tu reçois la capture d'écran courante et l'historique récent. "
    "Tu réponds UNIQUEMENT par un seul objet JSON (éventuellement dans un bloc ```json) décrivant UNE action. "
    "Actions disponibles:\n"
    '{"action":"click","x":100,"y":200,"button":"left"} (button: left|right|middle, facultatif)\n'
    '{"action":"double_click","x":100,"y":200}\n'
    '{"action":"move","x":100,"y":200}\n'
    '{"action":"type","text":"bonjour"}\n'
    '{"action":"key","keys":["command","s"]}\n'
    '{"action":"scroll","clicks":-3,"x":400,"y":300} (x/y facultatifs)\n'
    '{"action":"drag","from":[100,100],"to":[300,300]}\n'
    '{"action":"wait","seconds":2}\n'
    '{"action":"screenshot"}\n'
    '{"action":"done","reason":"objectif atteint"}\n'
    "Règles: les coordonnées sont en pixels, origine en haut à gauche de l'écran. "
    "Agis étape par étape, ne clique que sur des éléments clairement identifiés. "
    "Pour ouvrir une application, la méthode la plus fiable est Spotlight : "
    '{"action":"key","keys":["command","space"]}, puis {"action":"type","text":"calculatrice"}, '
    'puis {"action":"key","keys":["enter"]}. '
    "Si une action ne change rien à l'écran, essaie autre chose. "
    "Quand l'objectif est atteint, réponds avec l'action done."
)

MAX_CONSECUTIVE_ERRORS = 5
MAX_LLM_RETRIES = 3


def _images_similar(a, b, size=(160, 90), threshold=1.5):
    if a == b:
        return True
    try:
        import io as _io

        from PIL import Image, ImageChops

        ia = Image.open(_io.BytesIO(a)).convert("L").resize(size)
        ib = Image.open(_io.BytesIO(b)).convert("L").resize(size)
        diff = ImageChops.difference(ia, ib)
        hist = diff.histogram()
        mean = sum(i * c for i, c in enumerate(hist)) / (size[0] * size[1])
        return mean < threshold
    except Exception:
        return False


def _trim_images(messages):
    last_image_idx = max((i for i, m in enumerate(messages) if m.get("image")), default=-1)
    trimmed = []
    for i, m in enumerate(messages):
        m = dict(m)
        if i != last_image_idx:
            m.pop("image", None)
        trimmed.append(m)
    return trimmed


class Agent:
    def __init__(self, llm, max_steps=30, policy=None, run_dir=None, event_callback=None, log=print):
        self.llm = llm
        self.max_steps = max_steps
        self.policy = policy or Policy()
        self.run_dir = run_dir or os.path.join("runs", time.strftime("%Y%m%d-%H%M%S"))
        self.event_callback = event_callback
        self.log = log
        self.history = []
        self.errors = 0
        self._last_action_key = None
        self._repeat = 0
        self._prev_png = None

    def _emit(self, event):
        self.history.append(event)
        if self.event_callback:
            self.event_callback(event)

    def _chat_with_retry(self, messages):
        last_err = None
        for attempt in range(MAX_LLM_RETRIES):
            try:
                return self.llm.chat(_trim_images(messages))
            except Exception as e:
                last_err = e
                self._emit({"type": "llm_error", "error": str(e)})
                if "HTTP 400" in str(e) and attempt == 0 and len(messages) > 6:
                    messages = messages[:1] + messages[-4:]
                    self._emit({"type": "llm_trim", "note": "historique raccourci après HTTP 400"})
                    continue
                messages.append(
                    {"role": "user", "text": f"Erreur lors de l'appel au modèle: {e}. Réessaie."}
                )
        raise last_err

    def run(self, goal):
        os.makedirs(self.run_dir, exist_ok=True)
        w, h = control.screen_size()
        messages = [
            {"role": "system", "text": SYSTEM_PROMPT},
            {"role": "user", "text": f"Objectif: {goal}\nTaille de l'écran: {w}x{h} pixels, origine en haut à gauche."},
        ]
        self._emit({"type": "start", "goal": goal})
        for step in range(1, self.max_steps + 1):
            png = screen.capture_png_bytes()
            if self._prev_png is not None and _images_similar(self._prev_png, png):
                self._emit({"type": "no_change", "step": step})
                messages.append(
                    {
                        "role": "user",
                        "text": "L'écran n'a PAS changé depuis la dernière action. Ne répète pas la même action : "
                        "essaie une autre approche (ex. Spotlight : key command+space, tape le nom de l'app, puis Entrée).",
                    }
                )
            self._prev_png = png
            shot_path = os.path.join(self.run_dir, f"step-{step:03d}.png")
            with open(shot_path, "wb") as f:
                f.write(png)
            jpg = screen.png_to_jpeg(png)
            messages.append(
                {"role": "user", "text": "Capture d'écran actuelle:", "image": screen.encode_b64(jpg)}
            )
            try:
                raw = self._chat_with_retry(messages)
            except Exception as e:
                self._emit({"type": "abort", "reason": f"appel au modèle impossible: {e}"})
                return self.history
            messages.append({"role": "assistant", "text": raw})
            try:
                action = actions.validate(actions.parse_llm_output(raw), control.screen_size())
            except actions.ActionError as e:
                self.errors += 1
                self._emit({"type": "error", "step": step, "error": str(e)})
                messages.append(
                    {"role": "user", "text": f"Action invalide: {e}. Réponds uniquement avec un JSON valide."}
                )
                if self.errors >= MAX_CONSECUTIVE_ERRORS:
                    self._emit({"type": "abort", "reason": "trop d'erreurs consécutives"})
                    return self.history
                continue
            self.errors = 0
            self._emit({"type": "action", "step": step, "action": action, "screenshot": shot_path})
            self.log(f"[étape {step}] {action}")
            if action["action"] == "done":
                self._emit({"type": "done", "step": step, "reason": action["reason"]})
                return self.history
            if action["action"] == "screenshot":
                continue
            key = json.dumps(action, sort_keys=True)
            if key == self._last_action_key:
                self._repeat += 1
            else:
                self._repeat = 1
                self._last_action_key = key
            if self._repeat >= 3:
                self._emit({"type": "stuck", "step": step, "action": action})
                messages.append(
                    {
                        "role": "user",
                        "text": "La même action a été proposée 3 fois de suite sans que l'écran change. "
                        "Change de stratégie : par exemple Spotlight (key command+space), tape le nom de l'app, puis Entrée.",
                    }
                )
                self._repeat = 0
                self._last_action_key = None
            try:
                self.policy.check(action)
            except actions.ActionDenied as e:
                self._emit({"type": "denied", "step": step, "action": action, "reason": str(e)})
                messages.append(
                    {"role": "user", "text": "Action refusée par l'utilisateur. Propose une autre action."}
                )
                continue
            result = control.execute(action)
            messages.append({"role": "user", "text": f"Résultat: {result}"})
        self._emit({"type": "max_steps", "max_steps": self.max_steps})
        return self.history
