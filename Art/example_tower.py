"""Reference build: shows the toolkit. The shipped towers must look clearly better than this."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kf import *
reset()
p = [plinth(3), lathe([(0.50, 0.13), (0.46, 0.2), (0.41, 0.6), (0.40, 1.15), (0.50, 1.3), (0.52, 1.42), (0.44, 1.42)], col=STONE, sides=18)]
gradient(p[-1], 0.78, 1.05); p += [crenels(10, 0.47, 1.40), cone_roof(0.40, 0.75, (0, 0, 1.42)), door((0, -0.46, 0.13)), window((0, -0.40, 0.75)), window((-0.3, -0.27, 0.95), -138), window((0.3, -0.27, 0.95), -42)]
p += [flag((0.44, 0.1, 1.42), 0.6)]
t = join(p, "Example"); ao(t); preview([(t, "blue", (-0.95, 0)), (t, "red", (0.95, 0))], "example", span=3.6)
if "--axis" in sys.argv:
    export(t, "Env/_Example")
    export(join([box((0.2, 0.2, 0.2), (1, 0, 0.1), "FF0000", bevel=0), box((0.2, 0.2, 0.2), (0, 2, 0.1), "00FF00", bevel=0), box((0.2, 0.2, 0.2), (0, 0, 3), ("808080", 0.5), glow=0.75, sway=0.25, bevel=0)], "Axis"), "Env/_Axis")
