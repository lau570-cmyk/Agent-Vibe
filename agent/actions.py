import json
import re


class ActionError(Exception):
    pass


class ActionDenied(ActionError):
    pass


_BUTTONS = {"left", "right", "middle"}
MAX_TEXT_LEN = 2000
MAX_WAIT = 30.0


def _int(action, key):
    v = action.get(key)
    if isinstance(v, bool) or not isinstance(v, int):
        raise ActionError(f"'{key}' doit être un entier")
    return v


def _point(action, key):
    p = action.get(key)
    if not isinstance(p, list) or len(p) != 2:
        raise ActionError(f"'{key}' doit être [x, y]")
    return _int({"x": p[0]}, "x"), _int({"x": p[1]}, "x")


def _check_bounds(x, y, screen_size):
    if screen_size is not None:
        w, h = screen_size
        if not (0 <= x < w and 0 <= y < h):
            raise ActionError(f"coordonnées ({x}, {y}) hors écran {w}x{h}")


def validate(action, screen_size=None):
    if not isinstance(action, dict):
        raise ActionError("l'action doit être un objet JSON")
    kind = action.get("action")
    if kind in ("click", "double_click"):
        x, y = _int(action, "x"), _int(action, "y")
        button = action.get("button", "left")
        if button not in _BUTTONS:
            raise ActionError(f"bouton invalide: {button}")
        _check_bounds(x, y, screen_size)
        return {"action": kind, "x": x, "y": y, "button": button}
    if kind == "move":
        x, y = _int(action, "x"), _int(action, "y")
        _check_bounds(x, y, screen_size)
        return {"action": "move", "x": x, "y": y}
    if kind == "type":
        text = action.get("text")
        if not isinstance(text, str):
            raise ActionError("'text' doit être une chaîne")
        if len(text) > MAX_TEXT_LEN:
            raise ActionError(f"texte trop long ({len(text)} > {MAX_TEXT_LEN} caractères)")
        return {"action": "type", "text": text}
    if kind == "key":
        keys = action.get("keys")
        if not isinstance(keys, list) or not keys or not all(isinstance(k, str) and k for k in keys):
            raise ActionError("'keys' doit être une liste non vide de chaînes")
        return {"action": "key", "keys": list(keys)}
    if kind == "scroll":
        clicks = _int(action, "clicks") if "clicks" in action else 0
        x = action.get("x")
        y = action.get("y")
        if (x is None) != (y is None):
            raise ActionError("'x' et 'y' doivent être fournis ensemble pour scroll")
        if x is not None:
            x, y = _int(action, "x"), _int(action, "y")
            _check_bounds(x, y, screen_size)
        return {"action": "scroll", "clicks": clicks, "x": x, "y": y}
    if kind == "drag":
        fx, fy = _point(action, "from")
        tx, ty = _point(action, "to")
        _check_bounds(fx, fy, screen_size)
        _check_bounds(tx, ty, screen_size)
        return {"action": "drag", "from": [fx, fy], "to": [tx, ty]}
    if kind == "wait":
        seconds = action.get("seconds")
        if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
            raise ActionError("'seconds' doit être un nombre")
        if not (0 <= seconds <= MAX_WAIT):
            raise ActionError(f"'seconds' doit être entre 0 et {MAX_WAIT}")
        return {"action": "wait", "seconds": float(seconds)}
    if kind == "screenshot":
        return {"action": "screenshot"}
    if kind == "done":
        reason = action.get("reason", "")
        if not isinstance(reason, str):
            raise ActionError("'reason' doit être une chaîne")
        return {"action": "done", "reason": reason}
    raise ActionError(f"action inconnue: {kind!r}")


def parse_llm_output(text):
    if not isinstance(text, str) or not text.strip():
        raise ActionError("réponse du modèle vide")
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    if not m:
        m = re.search(r"(\{.*\})", text, re.S)
    if not m:
        raise ActionError("aucun objet JSON trouvé dans la réponse du modèle")
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError as e:
        raise ActionError(f"JSON invalide: {e}")
