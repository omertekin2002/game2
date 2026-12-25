"""Contact sheets: big icons, plus 48 px icons on light and navy."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from finish import *
N = "Coin Star StarEmpty Rush Garrison Training Treasury Gift SoundOn SoundOff Pause Retry Home Lock Crown Skull".split()
ic = [Image.open(os.path.join(OUT, n + ".png")).convert("RGBA") for n in N if os.path.exists(os.path.join(OUT, n + ".png"))]
s = Image.new("RGB", (8 * 210, 4 * 210), "#FFF6E4"); s.paste("#22264D", (0, 420, 1680, 840))
for k in (0, 1):
    for i, m in enumerate(ic): m2 = m.resize((190, 190), Image.LANCZOS); s.paste(m2, (i % 8 * 210 + 10, i // 8 * 210 + 10 + 420 * k), m2)
s.save(os.path.join(PROOF, "icons_large.png"))
s = Image.new("RGB", (16 * 60, 4 * 60), "#FFF6E4")
for r, c in enumerate(("#FFF6E4", "#22264D", "#2185FF", "#8C94B3")):
    s.paste(c, (0, r * 60, 960, r * 60 + 60))
    for i, m in enumerate(ic): m2 = m.resize((48, 48), Image.LANCZOS); s.paste(m2, (i * 60 + 6, r * 60 + 6), m2)
s.save(os.path.join(PROOF, "icons_48.png")); s.resize((1920, 480), Image.NEAREST).save(os.path.join(PROOF, "icons_48_x2.png"))
