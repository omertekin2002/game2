"""Keepfall loops. Run: python music.py [Menu Battle1 ...]. Scores are 'note:beats' strings, one bar per '|'."""
import os, sys
from synth import *

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../Assets/Resources/Audio')
Q = {'': (0, 4, 7), 'm': (0, 3, 7), '5': (0, 7)}
AIR = [(2700, 6, .9), (6500, 3, .7)]     # presence so plucks and breath read on a phone


def chord(name):
    i = 2 if len(name) > 1 and name[1] in '#b' else 1
    root = midi(name[:i].lower() + '0') % 12
    return root, [(root + q) % 12 for q in Q[name[i:]]]


def parse(s, beats):
    """-> [(beat, midi or None, length)], checking that every bar adds up."""
    out = []
    for b, bar in enumerate(s.split('|')):
        p = 0
        for tok in bar.split():
            n, d = tok.split(':'); d = float(d)
            if n != 'r': out.append((b * beats + p, midi(n), d))
            p += d
        assert abs(p - beats) < 1e-6, f'bar {b + 1} has {p} beats: {bar}'
    return out


class Piece:
    def __init__(s, name, bpm, beats, chords, seed):
        s.name, s.beats, s.bars = name, beats, len(chords.split('|'))
        total = s.bars * beats
        s.n = round(total * 60 / bpm * SR / 64) * 64          # block-aligned so Vorbis decodes to the exact length
        s.spb = s.n / total; s.r = rng(seed); s.dry = {}; s.score = {}; s.ch = []
        for b, bar in enumerate(chords.split('|')):
            c = bar.split()
            for i, x in enumerate(c): s.ch.append((b * beats + i * beats / len(c), beats / len(c), x))

    def at(s, beat):
        return next(c for t, d, c in s.ch if t <= beat % (s.bars * s.beats) < t + d)

    def put(s, bus, beat, x, vel, pan=0., loose=.007):
        """Add a sound; anything running past the end wraps to the start."""
        if bus not in s.dry: s.dry[bus] = np.zeros((s.n, 2))
        i = int(beat * s.spb + s.r.normal(0, loose) * SR) % s.n; k = np.arange(len(x))
        a = (pan + 1) * np.pi / 4; idx = (i + k) % s.n; vel = vel * np.clip(s.r.normal(1, .07), .8, 1.2)
        s.dry[bus][idx, 0] += x * vel * np.cos(a); s.dry[bus][idx, 1] += x * vel * np.sin(a)

    def line(s, bus, bar, text, inst, vel=1., pan=0., oct=0, legato=.96, loose=.008, bright=.5):
        """Melodic line with bar and phrase accents; shorter notes sit a little lower."""
        for t, m, d in parse(text, s.beats):
            T = bar * s.beats + t; m += 12 * oct
            v = vel * (1.06 if t % s.beats == 0 else .97 if t % 1 == 0 else .86) * (.92 + .1 * np.sin(np.pi * (t % (4 * s.beats)) / (4 * s.beats)))
            sec = d * s.spb / SR; br = round(float(np.clip(bright * v / vel, 0, 1)), 1); sd = int(s.r.integers(3))
            if inst in BODY: x = pluck(m, round(max(1.1, sec * 1.5), 1), br, inst, sd)
            elif inst in ('flute', 'ney'): x = flute(m, round(sec * legato, 3), br, inst, sd)
            elif inst in ('horn', 'brass'): x = horn(m, round(sec * legato, 3), br, inst, sd)
            elif inst == 'bell': x = bell(m, 1.8, br)
            else: x = strings(m, round(sec * legato, 3), br, inst, sd)
            s.put(bus, T, x, v, pan, loose); s.score.setdefault(bus, []).append((T, m, d))

    def voicing(s, c, lo, hi):
        pcs = chord(c)[1]; return [m for m in range(lo, hi + 1) if m % 12 in pcs]

    def arp(s, bus, bars, pattern, step, lo, hi, inst='lute', vel=1., pan=0., bright=.4):
        """Broken chords; the pattern indexes the chord tones inside [lo, hi], '.' rests."""
        for b in bars:
            for i, p in enumerate(pattern):
                if p == '.': continue
                T = b * s.beats + i * step; v = s.voicing(s.at(T), midi(lo), midi(hi)); m = v[int(p) % len(v)]
                s.put(bus, T, pluck(m, 1.6, bright, inst, int(s.r.integers(3))), vel * (1.1 if i == 0 else .9 if i % 2 == 0 else .75), pan, .006)
                s.score.setdefault(bus, []).append((T, m, step))

    def strum(s, bus, bars, hits, lo, hi, inst='lute', vel=1., pan=0.):
        for b in bars:
            for h in hits:
                T = b * s.beats + h; v = s.voicing(s.at(T), midi(lo), midi(hi)); up = h % 1 != 0
                for i, m in enumerate(v[::-1] if up else v):
                    s.put(bus, T + i * .013 * SR / s.spb, pluck(m, 1.2, .4, inst, i % 3), vel * (.65 if up else 1) * .7, pan, .003)

    def bass(s, bars, rhythm, vel=1., lo=38, inst='bass'):
        """rhythm: [(beat, degree 0 root / 1 fifth / 2 octave, length)]"""
        for b in bars:
            for h, deg, d in rhythm:
                T = b * s.beats + h; root = chord(s.at(T))[0]; m = lo + (root - lo) % 12
                if deg == 1: m += 7 if m + 7 <= lo + 14 else -5
                if deg == 2: m += 12
                s.put('bass', T, pluck(m, round(max(.8, d * s.spb / SR * 1.4), 1), .45, inst, 0), vel * (1 if h == 0 else .82), 0, .005)
                s.score.setdefault('bass', []).append((T, m, d))

    def pad(s, bus, bars, lo, hi, vel=1., pan=0., bright=.3, inst='strings'):
        """Sustained harmony with nearest-note voice leading."""
        prev = None
        for t, d, c in s.ch:
            if int(t // s.beats) not in bars: continue
            v = s.voicing(c, midi(lo), midi(hi)); pcs = chord(c)[1]
            pick = v[:3] if prev is None else [min(v, key=lambda m: abs(m - p) + .1 * (m < p)) for p in prev]
            if len({m % 12 for m in pick}) < min(2, len(pcs)): pick = v[:3]
            for i, m in enumerate(sorted(set(pick))):
                s.put(bus, t, strings(m, round(d * s.spb / SR, 3), bright, inst, i), vel * .6, pan + (i - 1) * .3, .012)
            prev = pick

    def perc(s, bars, pats, step, vel=1.):
        """pats: {instrument: (pattern of 0-9 velocities, pan)}"""
        for b in bars:
            for k, (p, pan) in pats.items():
                for i, ch in enumerate(p.replace(' ', '')):
                    if ch in '.0': continue
                    sd = int(s.r.integers(5)); x = shaker(k, sd) if k in ('shaker', 'tamb') else drum(k, sd)
                    s.put('shk' if k in ('shaker', 'tamb') else 'drm', b * s.beats + i * step, x, int(ch) / 9 * vel, pan, .005)

    def render(s, levels, sends, bands, rt=1.5, damp=3000, lufs=-16.):
        """levels: per-bus RMS targets in dB, measured while the bus is sounding."""
        n = s.n; mix = np.zeros((n, 2)); wet = np.zeros((n, 2)); s.stems = {}
        for b, x in s.dry.items():
            p = ndimage.uniform_filter1d((x ** 2).mean(1), int(.4 * SR), mode='wrap'); act = p[p > p.max() * .01].mean() ** .5
            x = x / act * 10 ** (levels[b] / 20); s.stems[b] = x; mix += x; wet += x * sends.get(b, .2)
        y = mix + circ_conv(circ_eq(wet, [], lowcut=180, highcut=7000), reverb_ir(rt, damp=damp)) * .9
        y = glue(circ_eq(y, bands)); y -= y.mean(0)
        for _ in range(3):                                    # loudness of the *looping* signal
            y *= 10 ** ((lufs - ebur(np.concatenate([y, y]), 2)[0]) / 20); y = limit(y, -2.0)
        s.out = y; return s


# ================================================================ scores
def Menu():
    p = Piece('Menu', 92, 3, 'G|D|Em|C|G|Am|D|D|G|D|Em|C|G|C|D|G|Em|Bm|C|G|Am|Em|C|D|G|D|Em|C|G|C|D|G', 1)
    a1 = 'b4:2 d5:1|a4:2 f#4:1|g4:1.5 a4:.5 b4:1|e4:2 g4:1|d4:1 g4:1 b4:1|c5:1.5 b4:.5 a4:1|a4:2 f#4:1|a4:2 r:1'
    a2 = 'b4:2 d5:1|a4:2 f#4:1|g4:1.5 a4:.5 b4:1|c5:2 g4:1|b4:1 d5:1 g5:1|e5:1.5 d5:.5 c5:1|a4:1.5 b4:.5 c5:1|b4:2 r:1'
    b = 'e5:2 g5:1|f#5:1.5 e5:.5 d5:1|c5:1 e5:1 g5:1|d5:2 r:1|c5:2 e5:1|b4:1.5 a4:.5 g4:1|g4:1.5 a4:.5 c5:1|d5:2 r:1'
    a3 = 'b4:1.5 c5:.5 d5:1|a4:1.5 g4:.5 f#4:1|g4:1.5 a4:.5 b4:1|c5:1.5 b4:.5 g4:1|b4:1 d5:1 g5:1|e5:1.5 d5:.5 c5:1|a4:1 c5:1 f#4:1|g4:2 r:1'
    h2 = 'd4:3|d4:2 a3:1|b3:3|c4:2 e4:1|d4:3|g4:2 e4:1|f#4:2 d4:1|d4:2 r:1'
    hb = 'g3:3|b3:2 d4:1|e4:3|b3:2 d4:1|e4:2 c4:1|g3:3|e4:2 c4:1|a3:2 d4:1'
    p.line('lead', 0, a1, 'lute', 1, -.1, bright=.6)
    p.line('flute', 8, a2, 'flute', .9, .15); p.line('horn', 8, h2, 'horn', .7, -.3, bright=.3)
    p.line('flute', 16, b, 'flute', 1, .15); p.line('horn', 16, hb, 'horn', .8, -.3, bright=.35)
    p.line('lead', 24, a3, 'lute', 1, -.1, bright=.6); p.line('flute', 24, a2, 'flute', .6, .15); p.line('horn', 24, h2, 'horn', .75, -.3, bright=.35)
    p.arp('arp', range(0, 16), '024310', .5, 'g3', 'd5', vel=.8, pan=.35, bright=.3)
    p.arp('arp', range(16, 24), '0.2.4.', .5, 'g3', 'd5', 'dulcimer', vel=.7, pan=.35, bright=.3)
    p.arp('arp', range(24, 32), '024342', .5, 'g3', 'd5', vel=.8, pan=.35, bright=.35)
    p.bass(range(0, 8), [(0, 0, 3)]); p.bass(range(8, 32), [(0, 0, 2), (2, 1, 1)])
    p.pad('pad', range(8, 32), 'g3', 'd4', .8)
    p.perc(range(8, 16), {'dum': ('4.....', 0), 'shaker': ('..3.42', .4)}, .5)
    p.perc(range(16, 32), {'dum': ('5....2', 0), 'tek': ('..2.3.', -.2), 'shaker': ('3.4.42', .4)}, .5)
    return p.render(dict(lead=-17, flute=-19, horn=-23, arp=-23, bass=-21, pad=-29, drm=-28, shk=-39),
                    dict(lead=.22, flute=.35, horn=.4, arp=.25, bass=.04, pad=.3, drm=.2, shk=.15), [(105, -3, .5), (250, -1, .8)] + AIR, 1.8)


def Battle1():
    p = Piece('Battle1', 110, 4, 'D|D|G|A|D|Bm|G A|D|D|D|G|A|D|Bm|G A|D|Bm|G|D|A|Bm|G|Em A|A|G|D|A|Bm|G|D|Em|A', 2)
    a = 'd5:1 f#5:.5 e5:.5 d5:1 a4:1|f#5:1 g5:.5 f#5:.5 e5:.5 d5:.5 a4:1|b4:1 d5:.5 e5:.5 d5:1 b4:1|c#5:1 e5:1 a4:2|d5:1 f#5:.5 e5:.5 d5:1 a4:1|f#5:1 a5:.5 f#5:.5 d5:1 b4:1|g5:.5 f#5:.5 e5:.5 d5:.5 c#5:1 e5:1|d5:3 r:1'
    a2 = 'd5:1.5 e5:.5 f#5:1 a4:1|f#5:1.5 e5:.5 d5:1 a4:1|b4:1.5 c#5:.5 d5:1 g5:1|e5:1 c#5:1 a4:2|d5:1.5 e5:.5 f#5:1 a5:1|f#5:1 e5:.5 d5:.5 b4:2|b4:.5 d5:.5 g5:1 e5:1 c#5:1|d5:3 r:1'
    hc = 'f#4:4|a4:2 f#4:2|g4:4|e4:2 c#4:2|f#4:4|d4:2 f#4:2|d4:2 e4:2|f#4:3 r:1'
    b = 'b4:1.5 c#5:.5 d5:1 f#5:1|g5:1.5 f#5:.5 d5:2|f#5:1.5 e5:.5 d5:1 a4:1|e5:3 r:1|d5:1.5 c#5:.5 b4:1 f#5:1|g5:1 d5:1 b4:1 d5:1|e5:1 g5:1 e5:1 c#5:1|a4:2 c#5:1 e5:1'
    hb = 'f#4:2 d4:2|b3:2 d4:2|a3:2 d4:2|c#4:3 r:1|f#4:2 d4:2|d4:2 g4:2|g4:2 e4:2|c#4:3 r:1'
    c = 'b3:2 d4:2|a3:3 r:1|c#4:2 e4:2|d4:3 r:1|g4:2 d4:2|f#4:2 a4:1 f#4:1|g4:2 e4:2|e4:2 c#4:2'
    lc = 'r:4|r:2 f#4:.5 a4:.5 d5:1|r:4|r:2 f#4:.5 b4:.5 d5:1|r:4|r:2 d5:1 a4:1|b4:1 g4:1 b4:1 e5:1|c#5:2 e5:2'
    p.line('lead', 0, a, 'lute', 1, -.12, bright=.6)
    p.line('flute', 8, a2, 'flute', .9, .15); p.line('horn', 8, hc, 'horn', .75, -.35, bright=.35)
    p.line('flute', 16, b, 'flute', .95, .15); p.line('lead', 16, b, 'lute', .8, -.12, bright=.5); p.line('horn', 16, hb, 'horn', .75, -.35, bright=.35)
    p.line('horn', 24, c, 'horn', 1.05, -.2, bright=.5); p.line('lead', 24, lc, 'dulcimer', .8, .25, bright=.4)
    p.strum('arp', range(0, 24), (1, 2.5, 3), 'a3', 'f#4', vel=.8, pan=.4)
    p.arp('arp', range(24, 32), '02143243', .5, 'd3', 'a4', vel=.7, pan=.4)
    p.bass(range(0, 24), [(0, 0, 1.5), (2, 1, 1.5)]); p.bass(range(24, 32), [(0, 0, 3)])
    p.pad('pad', range(16, 32), 'a3', 'e4', .8)
    g = {'dum': ('7.....4.', 0), 'tek': ('..4..35.', -.2), 'shaker': ('42534253', .45)}
    p.perc(range(0, 8), {k: g[k] for k in ('dum', 'shaker')}, .5); p.perc(range(8, 24), g, .5)
    p.perc(range(16, 24), {'tamb': ('....3...', -.45)}, .5)
    p.perc(range(24, 31), {'dum': ('6.......', 0), 'shaker': ('..3...3.', .45)}, .5)
    p.perc([7, 15, 23], {'ka': ('....3456', -.25)}, .5); p.perc([31], {'dum': ('5...4.6.', 0), 'ka': ('....2345', -.25)}, .5)
    return p.render(dict(lead=-17.5, flute=-19, horn=-22, arp=-24, bass=-21, pad=-30, drm=-24, shk=-37),
                    dict(lead=.18, flute=.3, horn=.38, arp=.2, bass=.04, pad=.3, drm=.18, shk=.12), [(105, -3, .5), (250, -1.5, .8)] + AIR, 1.4)


def Battle2():
    p = Piece('Battle2', 98, 4, 'D|D|Eb|D|Gm|Cm|Eb|D|Gm|Gm|D|D|Cm|Eb|D|D|D|Eb|D|Eb|D|D|Eb|D|Gm|Cm|Eb|D', 3)
    a = 'd4:1 eb4:.5 f#4:.5 g4:1 f#4:1|a4:1.5 g4:.5 f#4:2|g4:1 bb4:.5 a4:.5 g4:1 eb4:1|f#4:1 eb4:.5 d4:.5 d4:2|g4:1 a4:.5 bb4:.5 d5:1 bb4:1|c5:1.5 bb4:.5 g4:2|bb4:1 a4:.5 g4:.5 eb4:1 g4:1|f#4:.5 eb4:.5 d4:2 r:1'
    a2 = 'd5:1 c5:.5 bb4:.5 a4:1 f#4:1|a4:1.5 g4:.5 f#4:2|g4:1 bb4:.5 a4:.5 g4:1 eb4:1|f#4:1 eb4:.5 d4:.5 d4:2|g4:1 a4:.5 bb4:.5 d5:1 g4:1|c5:1 d5:.5 c5:.5 g4:2|bb4:1 a4:.5 g4:.5 eb4:1 g4:1|f#4:.5 eb4:.5 d4:2 r:1'
    b = 'd5:3 c5:.5 bb4:.5|g4:2 bb4:1 c5:1|a4:3 r:1|f#4:1 g4:1 a4:2|c5:2 eb5:1 d5:1|bb4:2 g4:1 bb4:1|a4:1.5 bb4:.5 a4:1 f#4:1|d4:3 r:1'
    hb = 'g3:4|bb3:2 d4:2|d4:4|a3:3 r:1|g3:2 c4:2|bb3:4|a3:4|f#3:3 r:1'
    c = 'd4:.5 a4:.5 d5:.5 a4:.5 f#4:1 a4:1|eb4:.5 bb4:.5 eb5:.5 bb4:.5 g4:1 bb4:1|d4:.5 a4:.5 d5:.5 a4:.5 f#4:1 a4:1|g4:1 bb4:1 g4:.5 eb4:.5 r:1'
    p.line('lead', 0, a, 'oud', 1, -.12, bright=.6)
    p.line('ney', 8, b, 'ney', 1, .18); p.line('horn', 8, hb, 'horn', .8, -.35, bright=.3)
    p.line('dulc', 16, c, 'dulcimer', .9, .25, bright=.45)
    p.line('lead', 20, a2, 'oud', 1, -.12, bright=.6); p.line('ney', 20, a2, 'ney', .7, .18)
    p.line('horn', 20, 'd4:4|a3:4|bb3:4|a3:3 r:1|d4:4|eb4:2 c4:2|bb3:4|a3:3 r:1', 'horn', .7, -.35, bright=.3)
    p.arp('arp', range(8, 16), '0.213.2.', .5, 'd3', 'bb4', 'dulcimer', vel=.6, pan=.35, bright=.3)
    p.arp('arp', list(range(0, 8)) + list(range(20, 28)), '..1..2..', .5, 'g3', 'a4', 'oud', vel=.6, pan=.35)
    p.bass(range(0, 28), [(0, 0, 1.5), (1.5, 1, .5), (2.5, 0, 1)])
    p.pad('pad', range(0, 28), 'd3', 'bb3', .7, bright=.2)
    m = {'dum': ('7..5....', 0), 'tek': ('.4..5.4.', -.2), 'ka': ('.....2.2', .2), 'shaker': ('32423242', .45)}      # maqsum-like groove
    p.perc(range(0, 4), {'dum': m['dum'], 'shaker': m['shaker']}, .5); p.perc(range(4, 28), m, .5)
    p.perc(range(16, 20), {'tamb': ('..3...3.', -.45), 'tom': ('....4...', 0)}, .5)
    p.perc([15, 19, 27], {'ka': ('....3435', -.25)}, .5)
    return p.render(dict(lead=-17, ney=-20, horn=-24.5, dulc=-19.5, arp=-25, bass=-21, pad=-30, drm=-23.5, shk=-38),
                    dict(lead=.2, ney=.42, horn=.4, dulc=.3, arp=.25, bass=.04, pad=.3, drm=.2, shk=.12), [(105, -3, .5), (260, -1.5, .8)] + AIR, 1.7)


def Battle3():
    p = Piece('Battle3', 114, 4, 'Dm|Dm|Bb|Bb|Gm|Gm|A|A|Dm|C|Bb|A|Dm|C|Gm|A|F|C|Gm|Dm|Bb|F|Gm|A|Dm|Dm|Bb|Bb|Gm|Gm|A|A', 4)
    a = 'd4:2 f4:1 e4:1|d4:3 r:1|d4:2 f4:1 g4:1|f4:3 r:1|g4:2 bb4:1 a4:1|g4:3 r:1|a4:2 g4:1 e4:1|c#4:3 r:1'
    b = 'a4:2 d5:1 e5:1|e5:1.5 d5:.5 c5:2|d5:2 bb4:2|a4:3 r:1|f5:2 e5:1 d5:1|e5:2 c5:2|d5:1.5 c5:.5 bb4:2|a4:2 c#5:1 e5:1'
    hb = 'f4:2 d4:2|g4:2 e4:2|f4:2 d4:2|e4:2 c#4:2|d4:4|g4:4|bb3:2 d4:2|c#4:3 r:1'
    c = 'c5:2 a4:1 f4:1|g4:3 r:1|bb4:2 g4:1 d4:1|a4:3 r:1|d5:2 bb4:1 f4:1|a4:2 c5:2|bb4:2 g4:2|a4:2 e4:1 c#4:1'
    fa = 'r:4|a4:2 d5:2|bb4:4|r:2 d5:1 bb4:1|d5:4|r:2 bb4:1 d5:1|c#5:4|e5:2 a4:1 r:1'
    p.line('horn', 0, a, 'horn', 1, -.15, bright=.5)
    p.line('flute', 8, b, 'flute', .95, .15, bright=.4); p.line('horn', 8, hb, 'horn', .7, -.25, bright=.35)
    p.line('lead', 16, c, 'lute', 1, -.1, bright=.5); p.line('flute', 20, 'f4:4|c5:2 a4:2|d5:2 bb4:2|c#5:3 r:1', 'flute', .6, .2, bright=.3)
    p.line('horn', 24, a, 'horn', 1.05, -.15, bright=.6); p.line('flute', 24, fa, 'flute', .75, .2, bright=.4)
    ost = list(range(0, 16)) + list(range(24, 32))
    p.arp('arp', ost, '0.10.12.', .5, 'd3', 'a3', 'oud', vel=.9, pan=.3, bright=.4)
    p.arp('arp', range(16, 24), '0214321.', .5, 'd3', 'c5', 'dulcimer', vel=.6, pan=.35, bright=.3)
    p.bass(ost, [(0, 0, 1.5), (1.5, 0, 1), (3, 1, 1)]); p.bass(range(16, 24), [(0, 0, 3)])
    p.pad('pad', range(0, 32), 'd3', 'd4', .8, bright=.35)
    g = {'taiko': ('8..5..5.', 0), 'ka': ('..2.3..2', -.25), 'shaker': ('3.4.3.4.', .45)}
    p.perc(range(0, 4), {'taiko': ('8.....4.', 0)}, .5); p.perc(range(4, 8), {'taiko': g['taiko'], 'shaker': g['shaker']}, .5)
    p.perc(range(8, 16), g, .5); p.perc(range(16, 23), {'dum': ('4.....3.', 0), 'shaker': ('..3...3.', .45)}, .5)
    p.perc([23], {'tom': ('4.4.5567', .1)}, .5); p.perc(range(24, 32), dict(g, tom=('....5...', .15)), .5); p.perc([7, 15, 31], {'tom': ('....3456', .15)}, .5)
    return p.render(dict(horn=-18.5, flute=-20, lead=-18, arp=-22.5, bass=-21, pad=-26.5, drm=-21.5, shk=-39),
                    dict(horn=.32, flute=.38, lead=.25, arp=.16, bass=.04, pad=.3, drm=.25, shk=.12), [(105, -3, .5), (240, -1.5, .8)] + AIR, 1.9, 2600)


def Boss():
    p = Piece('Boss', 124, 4, 'Bm|Bm|G|A|Bm|Bm|G|F#|Em|Bm|G|D|Em|Bm|G|F#|Bm|C|Bm|C|Em|Em|F#|F#|Bm|Bm|G|A|Bm|Bm|G|F#', 5)
    a = 'b3:1.5 c#4:.5 d4:1 f#4:1|f#4:2 e4:1 d4:1|g4:1.5 f#4:.5 d4:2|e4:3 r:1|b3:1.5 c#4:.5 d4:1 f#4:1|b4:2 a4:1 f#4:1|g4:2 d4:1 b3:1|c#4:2 a#3:2'
    b = 'g4:1 b4:1 e5:2|d5:1.5 c#5:.5 b4:2|d5:1 b4:1 g4:2|a4:3 r:1|e5:1.5 f#5:.5 g5:2|f#5:2 d5:1 b4:1|d5:2 b4:2|c#5:2 a#4:2'
    hb = 'g3:2 b3:2|f#4:2 d4:2|b3:2 d4:2|f#4:2 d4:2|e4:2 b3:2|d4:4|g4:2 d4:2|c#4:3 r:1'
    c = 'f#4:3 r:1|g4:3 r:1|f#4:2 d4:2|e4:3 r:1|g4:2 b4:2|b4:2 g4:2|a#4:3 r:1|c#4:2 f#4:2'
    fa = 'r:4|b4:2 f#4:2|b4:2 d5:2|c#5:3 r:1|r:4|d5:2 f#5:2|d5:2 b4:2|a#4:2 c#5:2'
    p.line('horn', 0, a, 'horn', 1, -.12, bright=.65)
    p.line('flute', 8, b, 'flute', .95, .15, bright=.5); p.line('str', 8, b, 'strings', .7, .25, bright=.5); p.line('horn', 8, hb, 'horn', .75, -.3, bright=.4)
    p.line('horn', 16, c, 'horn', .95, -.12, bright=.5)
    p.line('horn', 24, a, 'horn', 1.08, -.12, bright=.7); p.line('flute', 24, fa, 'flute', .75, .2, bright=.4); p.line('str', 24, fa, 'strings', .7, .25, bright=.5)
    p.arp('arp', list(range(0, 16)) + list(range(24, 32)), '0.10.1.2', .5, 'b2', 'f#4', 'lute', vel=.9, pan=.3, bright=.4)      # 3-3-2 drive
    p.arp('arp', range(16, 24), '0...1.2.', .5, 'b2', 'f#4', 'oud', vel=.8, pan=.3, bright=.35)
    p.bass(list(range(0, 16)) + list(range(24, 32)), [(0, 0, 1.5), (1.5, 0, 1.5), (3, 2, 1)], lo=40); p.bass(range(16, 24), [(0, 0, 3.5)], lo=40)
    p.pad('pad', range(0, 32), 'b2', 'd4', .8, bright=.4)
    g = {'taiko': ('9..6..5.', 0), 'side': ('....5...', -.1), 'ka': ('..2..2.3', -.3), 'shaker': ('42434243', .45)}
    p.perc(range(0, 4), {'taiko': g['taiko']}, .5); p.perc(range(4, 16), g, .5); p.perc(range(16, 23), {'taiko': ('8.......', 0), 'tom': ('......43', .2)}, .5)
    p.perc([23], {'tom': ('3.4.5678', .1), 'taiko': ('6...7...', 0)}, .5); p.perc(range(24, 32), g, .5); p.perc([7, 15, 31], {'tom': ('....4567', .2)}, .5)
    return p.render(dict(horn=-17.5, flute=-21, str=-24, arp=-22, bass=-20.5, pad=-26, drm=-20, shk=-37),
                    dict(horn=.3, flute=.35, str=.35, arp=.14, bass=.04, pad=.28, drm=.22, shk=.12), [(105, -3, .5), (240, -2, .8)] + AIR, 1.7, 2800)


ALL = dict(Menu=Menu, Battle1=Battle1, Battle2=Battle2, Battle3=Battle3, Boss=Boss)


def write_ogg(x, path, q=5):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-map_metadata', '-1',
                    '-c:a', 'vorbis', '-strict', '-2', '-q:a', str(q), path], input=x.astype('<f4').tobytes(), check=True)


def job(name):
    p = ALL[name](); os.makedirs(OUT, exist_ok=True); write_ogg(p.out, f'{OUT}/{name}.ogg')
    here = os.path.dirname(os.path.abspath(__file__)); os.makedirs(here + '/qa', exist_ok=True)
    np.savez(f'{here}/qa/{name}.npz', out=p.out.astype('f4'), spb=p.spb, beats=p.beats, chords=np.array(p.ch, dtype=object), score=np.array(p.score, dtype=object),
             stems=np.array({k: 10 * np.log10((v ** 2).mean()) for k, v in p.stems.items()}, dtype=object))
    return name, p.n / SR, ebur(np.concatenate([p.out, p.out]), 2)


if __name__ == '__main__':
    from multiprocessing import Pool
    with Pool(5) as pool:
        for r in pool.imap(job, sys.argv[1:] or list(ALL)): print(r, flush=True)
