"""Keepfall short effects. Run: python sfx.py [Name ...]"""
import os, sys
from synth import *
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../Assets/Resources/Audio')


def mix(dur, *parts):
    """parts: (start seconds, signal, gain)"""
    y = np.zeros(int(dur * SR))
    for s, x, g in parts: i = int(s * SR); m = min(len(x), len(y) - i); y[i:i + m] += x[:m] * g
    return y


def room(x, wet=.18, rt=.7, seed=3):
    """Short mono room, ducked under the dry sound."""
    ir = reverb_ir(rt, .008, 3000, seed).mean(1); w = signal.fftconvolve(hp(x, 200), ir)[:len(x)]
    return x + w * wet * 1.4


def swept_noise(dur, f0, f1, q, env, seed=0):
    """Noise through a state-variable band-pass whose centre glides f0 -> f1."""
    r = rng(seed); n = int(dur * SR); w = r.normal(0, 1, n); y = np.zeros(n); lo = b = 0.
    f = f0 * (f1 / f0) ** (np.arange(n) / n); g = 2 * np.sin(np.pi * f / SR)
    for i in range(n): lo += g[i] * b; h = w[i] - lo - b / q; b += g[i] * h; y[i] = b
    return norm(y * env(np.arange(n) / n))


def metal(f, dur, seed, bright=1.):
    r = rng(seed); t = tt(dur); y = 0
    for m, a, d in ((1, 1, 1), (1.47, .7, .8), (2.09, .6, .6), (2.76, .35 * bright, .45), (3.6, .2 * bright, .3)):
        y = y + a * np.sin(2 * np.pi * f * m * (1 + r.normal(0, .012)) * t + r.random() * 6) * np.exp(-t * 6.9 / (dur * d))
    return norm(y)


def chordal(fn, notes, dur, **k): return sum(fn(n, dur, **k) for n in notes.split())
def roll(dur, rate0, rate1, v0, v1, kind='tom', seed=0):
    """Accelerating, crescendo drum roll."""
    t, parts, i, r = 0, [], 0, rng(seed)
    while t < dur: u = t / dur; parts.append((t, drum(kind, i % 5), (v0 + (v1 - v0) * u) * r.normal(1, .08))); t += 1 / (rate0 + (rate1 - rate0) * u) * r.normal(1, .04); i += 1
    return mix(dur + .5, *parts)


def Pop():                       # D pentatonic: 0.8 x 367.1 Hz = D4 at the bottom of the engine's climb
    f = 293.665 / .8; t = tt(.17); ph = 2 * np.pi * np.cumsum(f * (1 - .22 * np.exp(-t / .006))) / SR
    y = np.sin(ph) * np.exp(-t * 26) + .55 * np.sin(2 * ph) * np.exp(-t * 34) + .16 * np.sin(4 * ph) * np.exp(-t * 60)
    return edges(y + .05 * bp(rng(1).normal(0, 1, len(t)), 700, 2500) * np.exp(-t * 300), .002, .05)

def clash(i):
    f, d, g = ((1120, .19, .012), (1430, .15, .019), (930, .22, .008))[i]; t = tt(.24); n = bp(rng(i).normal(0, 1, len(t)), 1000, 3800) * np.exp(-t * 120)
    y = mix(.24, (0, metal(f, d, i, .8), .8), (g, metal(f * (1.19, 1.26, 1.33)[i], d * .8, i + 9, .6), .5), (0, norm(n), .5), (0, drum('ka', i), .22))
    return edges(room(lp(y, 5500), .1, .3), .001, .06)
def Clash1(): return clash(0)
def Clash2(): return clash(1)
def Clash3(): return clash(2)

def Capture():
    y = mix(1.15, (0, chordal(horn, 'd4 a4', .13, bright=.6, kind='brass'), .4), (.15, chordal(horn, 'd4 f#4 a4', .13, bright=.65, kind='brass'), .34),
            (.30, chordal(horn, 'd4 a4 d5 f#5', .56, bright=.75, kind='brass'), .36), (.30, horn('d3', .56, .6, 'brass'), .3),
            (0, drum('tom', 1), .7), (.15, drum('tom', 2), .75), (.30, drum('taiko', 1), 1.15), (.30, shaker('tamb', 1), .18))
    return edges(room(y, .2, .8), .002, .2)

def Lost():
    y = mix(1.05, (0, chordal(horn, 'd4 a3', .2, bright=.4), .5), (.22, chordal(horn, 'c4 f3', .2, bright=.35), .5), (.44, chordal(horn, 'bb3 f3 d3', .42, bright=.3), .48),
            (0, drum('dum', 1), .5), (.44, drum('taiko', 2), .8))
    return edges(room(y, .2, .8), .003, .25)

def LevelUp():
    y = mix(.95, *[(i * .06, pluck(n, .8, .6, 'dulcimer'), .5 + .06 * i) for i, n in enumerate('d4 f#4 a4 d5'.split())], (.24, bell('d5', .7, .4), .4), (.24, bell('a5', .6, .3), .22), (.24, horn('d4', .3, .4), .25))
    return edges(room(y, .22, .7), .002, .25)

def Link():
    w = swept_noise(.42, 450, 1900, 1.6, lambda u: np.sin(np.pi * u ** .7) ** 2, 1)
    y = mix(.55, (0, w, .5), (.12, chordal(horn, 'a3 d4', .2, bright=.45), .32), (.22, horn('a4', .14, .4), .2))
    return edges(room(y, .15, .5), .004, .12)

def Cut():
    w = swept_noise(.24, 3000, 700, 2.2, lambda u: np.minimum(1, u / .18) ** 2 * np.exp(-u * 3.2), 2)
    return edges(room(mix(.32, (0, w, .8), (.045, metal(1560, .24, 4, .4), .14), (.05, drum('ka', 2), .3)), .1, .3), .003, .08)

def Click():
    t = tt(.09); y = np.sin(2 * np.pi * 620 * t) * np.exp(-t * 75) + .5 * np.sin(2 * np.pi * 1390 * t) * np.exp(-t * 130)
    return edges(y + .12 * bp(rng(5).normal(0, 1, len(t)), 900, 3000) * np.exp(-t * 400), .0012, .03)

def Rush():
    n = int(.86 * SR); t = np.arange(n) / SR; h = 0                      # war horn: low fifth that leans up into pitch
    for k0, a in ((146.83, 1), (220.2, .75), (293.66, .5)):
        ph = 2 * np.pi * np.cumsum(k0 * (1 - .11 * np.exp(-t / .07))) / SR; e = adsr(n, .06, .5, .9, .22)
        for k in range(1, 13): h = h + a * k ** -.3 * np.exp(-k * k0 / (500 + 900 * e)) * np.sin(k * ph + k) * e
    y = mix(1.1, (0, norm(h), .75), (0, roll(.6, 13, 20, .25, .7), .7), (.62, drum('taiko', 3), .9), (0, drum('taiko', 1), .5))
    return edges(room(y, .2, .8), .003, .2)

def Cannon():
    t = tt(.85); ph = 2 * np.pi * np.cumsum(82 + 190 * np.exp(-t / .05)) / SR; r = rng(8)
    d = np.sin(ph) * np.exp(-t * 7); boom = np.tanh(4 * d + .8 * np.exp(-t * 7)) - np.tanh(.8 * np.exp(-t * 7))      # asymmetric drive: even + odd harmonics carry the pitch on phones
    blast = norm(bp(r.normal(0, 1, len(t)), 220, 1300, 1)) * np.exp(-t * 13); rumble = norm(bp(r.normal(0, 1, len(t)), 160, 600, 1)) * np.exp(-t * 5.5)
    y = mix(.85, (0, hp(norm(boom), 110, 1), .55), (0, blast, 1.0), (0, drum('tom', 2), .5), (0, rumble, .5))
    return edges(room(y, .2, .8), .0015, .3)

def Magic():
    r = rng(12); ns = 'd5 e5 f#5 a5 b5 d6'.split(); parts = [(.02 + .055 * i + r.uniform(0, .015), bell(ns[[0, 2, 1, 3, 2, 4, 3, 5, 4, 3][i]], .55, .25), .42 * (1 - .05 * i)) for i in range(10)]
    air = swept_noise(.9, 900, 2600, 2, lambda u: np.sin(np.pi * u) ** 2, 3)
    return edges(room(mix(1.15, *parts, (0, air, .1), (0, flute('d5', .5, .2), .16), (0, strings('d4', .6, .3), .15)), .35, 1.0), .004, .3)

def Gallop():
    parts = []
    for g in range(2):
        for i, (o, v) in enumerate(((0, .6), (.085, .7), (.175, 1))):
            t = tt(.09); r = rng(g * 3 + i); f = (430, 510, 360)[i] * r.normal(1, .02)
            hoof = np.sin(2 * np.pi * f * t * (1 + .1 * np.exp(-t / .01))) * np.exp(-t * 70) + .4 * np.sin(2 * np.pi * f * 2.3 * t) * np.exp(-t * 110)
            hoof += .5 * norm(bp(r.normal(0, 1, len(t)), 250, 1600)) * np.exp(-t * 90)
            parts += [(g * .31 + o + r.uniform(0, .006), edges(hoof, .001, .02), v * (1 - .15 * g)), (g * .31 + o, drum('tom', i), .35 * v)]
    return edges(room(mix(.68, *parts), .08, .3), .001, .1)

def Win():
    b = dict(kind='brass'); hits = [(0, 'd4 f#4 a4', .13), (.17, 'd4 f#4 a4', .13), (.34, 'd4 f#4 a4', .13), (.51, 'd4 a4 d5', .4), (.99, 'g4 b4 d5', .28), (1.31, 'a4 c#5 e5', .28)]
    parts = [(s, chordal(horn, n, d, bright=.65, **b), .34) for s, n, d in hits] + [(1.65, chordal(horn, 'd4 a4 d5 f#5', .95, bright=.75, **b), .36), (1.65, horn('d3', .95, .6, 'brass'), .32)]
    parts += [(s, drum('tom', i), .6) for i, s in enumerate((0, .17, .34))] + [(.51, drum('taiko', 1), 1), (.99, drum('tom', 3), .7), (1.31, drum('tom', 4), .7), (1.65, drum('taiko', 2), 1.2), (1.65, shaker('tamb', 2), .2)]
    parts += [(1.37, roll(.26, 16, 20, .3, .6, 'side'), .4)] + [(1.72 + .07 * i, bell(n, .8, .3), .13) for i, n in enumerate('d5 f#5 a5 d6'.split())]
    return edges(room(mix(3.0, *parts), .24, 1.2), .002, .45)

def Lose():
    parts = [(s, chordal(horn, n, d, bright=.35), .45) for s, n, d in ((0, 'd4 a3 f4', .42), (.5, 'c4 g3 e4', .42), (1.0, 'bb3 f3 d4', .42), (1.5, 'a3 d3 f3', .72))]
    parts += [(0, drum('dum', 1), .6), (1.0, drum('dum', 2), .6), (1.5, drum('taiko', 1), .9), (0, strings('d3', 1.9, .25), .22)]
    return edges(room(mix(2.5, *parts), .25, 1.2), .004, .45)

def Star():
    y = mix(.8, (0, bell('a5', .6, .35), .5), (.07, bell('d6', .7, .25), .5), (0, pluck('d5', .7, .5, 'dulcimer'), .45), (0, drum('ka', 1), .2))
    return edges(room(y, .25, .7), .0015, .22)

def Coin():
    y = mix(.4, (0, bell('b5', .13, .35), .5), (.065, bell('e6', .33, .25), .6), (0, metal(1900, .05, 3, .3), .12), (.065, bell('e5', .3, .2), .3))
    return edges(room(y, .1, .3), .0015, .12)


# target = loudest 400 ms (momentary LUFS): stings lead, frequent ticks sit under them
TARGET = dict(Pop=-20, Clash1=-20, Clash2=-20, Clash3=-20, Click=-22, Cut=-18, Link=-18, Gallop=-18, Coin=-19, Star=-17, Magic=-18, LevelUp=-17,
              Cannon=-15, Lost=-16, Rush=-14.5, Capture=-14.5, Win=-14.5, Lose=-16)

PRES = {k: [(120, -3, .5), (1100, 3, .7), (2600, 7, .8)] for k in ('Lost', 'Lose', 'Rush')}
PRES.update({k: [(120, -3, .5), (2600, 3, .8)] for k in ('Win', 'Capture')}, Cannon=[(600, 3, .8), (1800, 4, .8)], Gallop=[(180, -4, .5), (1800, 5, .8)],
            Cut=[(3600, -4, .7)], Magic=[(2600, 4, .8)])

def master(name, x):
    n = int(len(x)); f = fft.rfftfreq(n * 2, 1 / SR)
    low = 80 if name == 'Cannon' else 100
    y = fft.irfft(fft.rfft(x, n * 2) * eq_curve(f, PRES.get(name, [(3300, -1.5, .7)]), lowcut=low, highcut=8500), n * 2)[:n]   # zero-phase; re-faded below
    y = edges(y, .001, min(.05, n / SR * .3))
    for _ in range(4):
        m = ebur(np.concatenate([np.zeros(SR // 2), y, np.zeros(SR)]), 1)[1]; y = limit(y * 10 ** ((TARGET[name] - m) / 20), -2, wrap=False)
    return y

def write_wav(x, path):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-map_metadata', '-1', '-fflags', '+bitexact', '-c:a', 'pcm_s16le', path], input=x.astype('<f4').tobytes(), check=True)

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for name in sys.argv[1:] or TARGET: write_wav(master(name, globals()[name]()), f'{OUT}/{name}.wav')
