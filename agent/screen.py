import base64
import io
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image


def capture_png_bytes(max_width=1440):
    if sys.platform == "darwin" and shutil.which("screencapture"):
        fd, path = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        try:
            subprocess.run(["screencapture", "-x", "-t", "png", path], check=True, timeout=20)
            with open(path, "rb") as f:
                data = f.read()
        except subprocess.CalledProcessError:
            raise RuntimeError(
                "capture d'écran refusée par macOS : vérifie Réglages Système → Confidentialité et sécurité → "
                "« Enregistrement de l'écran et des sons du système » → Terminal doit être coché, "
                "puis quitte complètement Terminal (Cmd+Q) et relance-le"
            )
        finally:
            os.unlink(path)
    else:
        data = _capture_mss()
    return _scale(data, max_width)


def _capture_mss():
    import mss

    with mss.mss() as sct:
        shot = sct.grab(sct.monitors[1])
        img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()


def _scale(data, max_width):
    img = Image.open(io.BytesIO(data))
    if img.width > max_width:
        ratio = max_width / img.width
        img = img.resize((max_width, int(img.height * ratio)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def png_to_jpeg(png_bytes, max_width=1280, quality=80):
    img = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    if img.width > max_width:
        ratio = max_width / img.width
        img = img.resize((max_width, int(img.height * ratio)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def encode_b64(data):
    return base64.b64encode(data).decode("ascii")
