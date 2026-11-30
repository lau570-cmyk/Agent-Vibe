import sys
import time


def _pyautogui():
    if sys.platform != "darwin":
        raise RuntimeError("le pilotage du Mac nécessite macOS (permission Accessibilité requise)")
    import pyautogui

    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.1
    return pyautogui


def screen_size():
    pg = _pyautogui()
    w, h = pg.size()
    return (w, h)


def execute(action):
    pg = _pyautogui()
    kind = action["action"]
    if kind == "click":
        pg.click(action["x"], action["y"], button=action["button"])
        return f"clic {action['button']} en ({action['x']}, {action['y']})"
    if kind == "double_click":
        pg.doubleClick(action["x"], action["y"], button=action["button"])
        return f"double clic en ({action['x']}, {action['y']})"
    if kind == "move":
        pg.moveTo(action["x"], action["y"])
        return f"curseur déplacé en ({action['x']}, {action['y']})"
    if kind == "type":
        pg.write(action["text"], interval=0.02)
        return f"{len(action['text'])} caractères saisis"
    if kind == "key":
        pg.hotkey(*action["keys"])
        return f"raccourci {'+'.join(action['keys'])}"
    if kind == "scroll":
        x, y = action.get("x"), action.get("y")
        if x is not None and y is not None:
            pg.moveTo(x, y)
        pg.scroll(action["clicks"], x=x, y=y)
        return f"défilement de {action['clicks']} clics"
    if kind == "drag":
        fx, fy = action["from"]
        tx, ty = action["to"]
        pg.moveTo(fx, fy)
        pg.dragTo(tx, ty, duration=0.5, button="left")
        return f"glisser-déposer de ({fx}, {fy}) vers ({tx}, {ty})"
    if kind == "wait":
        time.sleep(action["seconds"])
        return f"attente de {action['seconds']} s"
    raise ValueError(f"action non exécutable ici: {kind}")
