"""Pillow half of the UI art pipeline (no Blender needed): outline, trim, grade, proofs."""
import os, math, sys, numpy as np
from PIL import Image, ImageFilter, ImageChops, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROOF = os.path.expanduser("~/.t3/scratch/keepfall-art/renders/ui"); OUT = os.path.join(ROOT, "Assets/Resources/UI")
os.makedirs(PROOF, exist_ok=True); os.makedirs(OUT, exist_ok=True)
NAVY = "1B1F45"
def rgb(h): return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))

def grow(a, r):
    """Dilates an L image by a round brush of radius r, keeping soft edges."""
    if r <= 0: return a
    src = np.asarray(a); H, W = src.shape; out = src.copy(); R = int(r + 1)
    pad = np.pad(src, R)
    for rad in {r, r * 0.55}:
        for i in range(56):
            dx, dy = round(rad * math.cos(2 * math.pi * i / 56)), round(rad * math.sin(2 * math.pi * i / 56))
            out = np.maximum(out, pad[R + dy:R + dy + H, R + dx:R + dx + W])
    return Image.fromarray(out)

def layer(alpha, col, k=1.0):
    im = Image.new("RGBA", alpha.size, tuple(int(c * 255) for c in rgb(col)) + (0,)); im.putalpha(alpha.point(lambda v: int(v * k))); return im

def punch(im, sat=1.12, con=1.06):
    a = np.asarray(im).astype(float); c = a[..., :3]; g = c.mean(-1, keepdims=True); c = g + (c - g) * sat; c = (c - 128) * con + 128 + 3
    a[..., :3] = np.clip(c, 0, 255); return Image.fromarray(a.astype("uint8"), "RGBA")

def outline(im, r, drop=0, col=NAVY):
    """Navy contour of radius r; drop extends it downward into a chunky lip. The canvas grows to fit."""
    m = int(r + drop + 3); big = Image.new("RGBA", (im.width + 2 * m, im.height + 2 * m)); big.paste(im, (m, m)); o = grow(big.getchannel("A"), r); lip = o
    for i in range(1, int(drop) + 1): lip = ImageChops.lighter(lip, ImageChops.offset(o, 0, i))
    return Image.alpha_composite(layer(lip, col), big)

def trim(im): return im.crop(im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox())

def finish(im, name, size=256, line=9, drop=4, pad=3, sat=1.12):
    """Trims, outlines and centres a render on a square canvas."""
    k = 3; im = trim(punch(im, sat)); room = (size - 2 * pad - 2 * line - drop) * k; f = room / max(im.size)
    im = im.resize((max(1, round(im.width * f)), max(1, round(im.height * f))), Image.LANCZOS); im = trim(outline(im, line * k, drop * k))
    cv = Image.new("RGBA", (size * k, size * k)); cv.paste(im, ((cv.width - im.width) // 2, (cv.height - im.height) // 2))
    cv = cv.resize((size, size), Image.LANCZOS); cv.save(os.path.join(OUT, name + ".png")); print("ICON", name); return cv

if __name__ == "__main__":  # re-finish existing raw renders
    for n in sys.argv[1:]: finish(Image.open(os.path.join(PROOF, "raw", n + ".png")).convert("RGBA"), n)
