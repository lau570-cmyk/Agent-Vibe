import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "assets"))

SIZES = [16, 32, 64, 128, 256, 512, 1024]

BG = (13, 17, 23, 255)
BORDER = (48, 54, 61, 255)
EYE = (240, 246, 252, 255)
PUPIL = (13, 17, 23, 255)
ACCENT = (34, 211, 238, 255)
WHITE = (255, 255, 255, 255)


def draw(size):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = size * 0.06
    d.rounded_rectangle(
        [m, m, size - m, size - m],
        radius=size * 0.22,
        fill=BG,
        outline=BORDER,
        width=max(1, size // 64),
    )
    cx, cy = size * 0.5, size * 0.40
    ew, eh = size * 0.56, size * 0.28
    d.ellipse([cx - ew / 2, cy - eh / 2, cx + ew / 2, cy + eh / 2], fill=EYE)
    pr = size * 0.085
    d.ellipse([cx - pr, cy - pr, cx + pr, cy + pr], fill=PUPIL)
    hl = size * 0.026
    hx, hy = cx - pr * 0.45, cy - pr * 0.45
    d.ellipse([hx - hl, hy - hl, hx + hl, hy + hl], fill=WHITE)
    s = size * 0.36
    ox, oy = size * 0.50, size * 0.50
    arrow = [(0, 0), (0, 0.72), (0.20, 0.56), (0.32, 0.86), (0.42, 0.81), (0.30, 0.52), (0.55, 0.52)]
    pts = [(ox + px * s, oy + py * s) for px, py in arrow]
    d.polygon(pts, fill=ACCENT, outline=WHITE)
    return img


def main():
    os.makedirs(OUT, exist_ok=True)
    for size in SIZES:
        img = draw(size)
        img.save(os.path.join(OUT, f"icon_{size}x{size}.png"))
    draw(1024).save(os.path.join(OUT, "logo.png"))
    print(f"logos générés dans {OUT} : {len(SIZES) + 1} fichiers")


if __name__ == "__main__":
    main()
