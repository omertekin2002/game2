"""Keepfall instrument library: everything is synthesised with numpy/scipy, no samples."""
import functools, subprocess
import numpy as np
from scipy import signal, ndimage, fft

SR = 44100
NAMES = {'c': 0, 'd': 2, 'e': 4, 'f': 5, 'g': 7, 'a': 9, 'b': 11}


def midi(n):
    """'f#4' / 'bb3' -> MIDI number."""
    if not isinstance(n, str): return n
    v = NAMES[n[0].lower()]; i = 1
    while n[i] in '#b': v += 1 if n[i] == '#' else -1; i += 1
    return v + 12 * (int(n[i:]) + 1)


def hz(n): return 440 * 2 ** ((midi(n) - 69) / 12)
def tt(d): return np.arange(int(d * SR)) / SR
def norm(x): return x / (np.abs(x).max() + 1e-12)
def rng(seed): return np.random.default_rng(seed)


def bp(x, lo, hi, order=2):
    return signal.sosfilt(signal.butter(order, (lo, min(hi, 20000)), 'band', fs=SR, output='sos'), x)
def lp(x, f, order=2): return signal.sosfilt(signal.butter(order, f, fs=SR, output='sos'), x)
def hp(x, f, order=2): return signal.sosfilt(signal.butter(order, f, 'high', fs=SR, output='sos'), x)


def edges(x, a=.001, r=.01):
    """Raised-cosine fades so nothing starts or stops on a step."""
    x = x.copy(); na, nr = max(2, int(a * SR)), max(2, int(r * SR))
    x[:na] *= .5 - .5 * np.cos(np.pi * np.arange(na) / na)
    x[-nr:] *= .5 + .5 * np.cos(np.pi * np.arange(1, nr + 1) / nr)
    return x


# ---------------------------------------------------------------- plucked strings
BODY = {'lute': [(118, 1.2, .5), (225, 1.6, .7), (410, 2, .6), (820, 2.5, .35)],
        'oud': [(100, 1.2, .8), (190, 1.5, .9), (330, 2, .6), (640, 2.5, .25)],
        'dulcimer': [(260, 1.5, .4), (620, 2, .4), (1250, 2, .3)],
        'bass': [(95, 1.2, .6), (180, 1.5, .9), (360, 1.5, .6)]}


@functools.lru_cache(None)
def pluck(note, dur, bright=.5, kind='lute', seed=0):
    """Karplus-Strong: a plucked-shape excitation circulating in a tuned, damped delay line."""
    f = hz(note); r = rng(seed * 991 + int(midi(note) * 7)); P = SR / f
    a = {'lute': .16, 'oud': .22, 'dulcimer': .07, 'bass': .2}[kind] * (1.25 - bright * .6)
    a *= np.clip(f / 330, .35, 1.0) ** .5
    t60 = {'lute': 2.6, 'oud': 1.7, 'dulcimer': 3.4, 'bass': 2.4}[kind] * np.clip((220 / f) ** .45, .5, 1.6)
    out = 0
    for cents in ((-2.5, 2.5) if kind == 'dulcimer' else (0,)):
        p = P / 2 ** (cents / 1200)
        N = int(p) - 2; fr = p - 2 - N                       # symmetric LP adds 1 sample, Lagrange 1+fr
        d = 1 + fr; lag = np.array([np.prod([(d - m) / (k - m) for m in range(4) if m != k]) for k in range(4)])
        loop = np.convolve([a, 1 - 2 * a, a], lag) * 10 ** (-3 / (f * t60))
        den = np.zeros(N + len(loop)); den[0] = 1; den[N:] -= loop
        n = int(np.ceil(p)); k = np.arange(1, int(min(9000, 3200 + 5500 * bright) / f) + 1)
        pos = .17 + .03 * r.random(); u = np.arange(n) / p
        amp = np.sin(np.pi * k * pos) / k ** (1.15 - .35 * bright) * np.exp(-k * f / (2200 + 4500 * bright))
        ex = (amp[:, None] * np.sin(2 * np.pi * k[:, None] * u + r.normal(0, .35, len(k))[:, None])).sum(0)
        ex = ex + r.normal(0, .05 * np.abs(ex).max(), n); ex -= ex.mean()
        x = np.zeros(int(dur * SR)); m = min(n, len(x)); x[:m] = ex[:m]
        out = out + signal.lfilter([1], den, x)
    y = out * .75
    for fc, q, g in BODY[kind]:
        b, c = signal.iirpeak(fc, q, fs=SR); y = y + g * signal.lfilter(b, c, out)
    nail = bp(r.normal(0, 1, len(y)), 900, 3200) * np.exp(-tt(dur)[:len(y)] * 260)
    y = norm(hp(y, 45)) + .035 * nail * (.5 + bright)
    return edges(norm(y), .0012, min(.09, dur * .3))


# ---------------------------------------------------------------- winds
def adsr(n, a, d, s, r):
    t = np.arange(n) / SR; L = n / SR
    e = np.minimum(1, t / a); e = np.sin(e * np.pi / 2) ** 2
    e *= s + (1 - s) * np.exp(-np.maximum(0, t - a) / d)
    return e * np.sin(np.clip((L - t) / r, 0, 1) * np.pi / 2) ** 2


@functools.lru_cache(None)
def flute(note, dur, bright=.5, kind='flute', seed=0):
    f = hz(note); r = rng(seed * 77 + int(midi(note))); n = int((dur + .09) * SR); t = np.arange(n) / SR
    ney = kind == 'ney'
    vib = np.clip((t - .22) / .35, 0, 1) * (.0038 if not ney else .0055)
    rate = 4.9 + .3 * r.random()
    scoop = -(.012 if ney else .006) * np.exp(-t / .035)
    drift = ndimage.gaussian_filter1d(r.normal(0, 1, n // 64 + 2), 40); drift = np.interp(np.arange(n) / 64, np.arange(len(drift)), drift) * .004
    ph = 2 * np.pi * np.cumsum(f * (1 + vib * np.sin(2 * np.pi * rate * t) + scoop + drift)) / SR
    e = adsr(n, .055 if not ney else .08, .3, .82, .1) * (1 + 9 * vib * np.sin(2 * np.pi * rate * t + .6))
    h = [1, .34, .13, .05, .02] if not ney else [1, .5, .30, .10, .06, .02]
    y = sum(a * (.75 + .5 * bright) ** i * np.sin((i + 1) * ph + i) * e ** (1 + .35 * i) for i, a in enumerate(h))
    w = r.normal(0, 1, n)
    breath = bp(w, f * .9, min(f * 2.6, 5000), 1) * (.05 if not ney else .11)
    chiff = bp(w, f * 1.5, min(f * 4, 6000), 1) * np.exp(-t / .03) * .12
    return edges(norm(y + (breath + chiff) * e), .004, .02)


@functools.lru_cache(None)
def horn(note, dur, bright=.5, kind='horn', seed=0):
    """Additive brass: upper partials open with loudness, two slightly detuned players."""
    f0 = hz(note); n = int((dur + .1) * SR); t = np.arange(n) / SR; out = np.zeros(n)
    att = .035 if kind == 'brass' else .075
    for pl in range(3 if kind == 'brass' else 2):
        r = rng(seed * 31 + pl * 7 + int(midi(note))); f = f0 * 2 ** (r.normal(0, 3) / 1200)
        blip = -.018 * np.exp(-t / .022) + np.clip((t - .3) / .4, 0, 1) * .0025 * np.sin(2 * np.pi * (4.6 + .4 * r.random()) * t + pl)
        ph = 2 * np.pi * np.cumsum(f * (1 + blip)) / SR
        e = adsr(n, att * (1 + .25 * pl), .35, .74, .12)
        cut = (350 + (2600 if kind == 'brass' else 1300) * bright) * (.35 + .65 * e)   # spectral slope follows the envelope
        for k in range(1, int(min(18, 6000 / f)) + 1):
            fk = k * f; form = .55 + .9 * np.exp(-((fk - 480) / 330) ** 2) + .25 * np.exp(-((fk - 1250) / 400) ** 2)
            out += form * k ** -.35 * np.exp(-(fk - f) / cut) * e * np.sin(k * ph + r.random() * 6.28)
    return edges(norm(out), .004, .02)


@functools.lru_cache(None)
def strings(note, dur, bright=.4, kind='strings', seed=0):
    """Soft bowed section / hurdy-gurdy style drone."""
    f0 = hz(note); n = int((dur + .25) * SR); t = np.arange(n) / SR; out = np.zeros(n); r = rng(seed + 5 * int(midi(note)))
    for c in (-7, -2, 3, 8):
        ph = 2 * np.pi * np.cumsum(f0 * 2 ** (c / 1200) * (1 + .002 * np.sin(2 * np.pi * (4.5 + r.random()) * t + r.random() * 6))) / SR
        for k in range(1, int(min(20, 5000 / f0)) + 1):
            out += np.sin(k * ph + r.random() * 6.28) / k * np.exp(-k * f0 / (700 + 1800 * bright))
    a = .16 if kind == 'strings' else .03
    return edges(norm(out) * adsr(n, a, .6, .85, .28), .004, .02)


@functools.lru_cache(None)
def bell(note, dur, bright=.5, kind='bell', seed=0):
    f = hz(note); t = tt(dur); y = 0
    for m, a, d in ((1, 1, 1), (2.0, .35, .7), (2.76, .28 * bright * 2, .45), (5.4, .10 * bright * 2, .2)):
        if m * f < 9000: y = y + a * np.sin(2 * np.pi * f * m * t) * np.exp(-t * 6.9 / (dur * d))
    return edges(norm(y), .0015, .03)


# ---------------------------------------------------------------- percussion
@functools.lru_cache(None)
def drum(kind, seed=0):
    r = rng(seed + sum(map(ord, kind)))
    f, d, drop, noise, nlo, nhi, dur = {
        'dum': (122, .13, .35, .14, 300, 1600, .5), 'tek': (330, .045, .12, .5, 900, 3600, .2),
        'ka': (260, .035, .1, .35, 800, 3000, .15), 'taiko': (94, .2, .5, .2, 200, 1300, .8),
        'tom': (150, .17, .3, .12, 250, 1500, .6), 'side': (190, .06, .15, .7, 1100, 4200, .24)}[kind]
    f *= 1 + r.normal(0, .008); t = tt(dur); y = 0
    ph = 2 * np.pi * np.cumsum(f * (1 + drop * np.exp(-t / .028))) / SR
    for m, a, q in ((1, .8, 1), (1.59, .7, .7), (2.14, .55, .55), (2.65, .35, .45), (3.6, .2, .3)):   # circular membrane modes
        y = y + a * (1 + r.normal(0, .12)) * np.sin(m * ph + r.random() * .4) * np.exp(-t / (d * q))
    y = np.tanh(2.2 * y) / 1.2                                # adds harmonics that phones can reproduce
    y = y + noise * 3 * bp(r.normal(0, 1, len(t)), nlo, nhi) * np.exp(-t / (.012 if kind in ('dum', 'taiko', 'tom') else .03))
    return edges(norm(y), .0012, .05)


@functools.lru_cache(None)
def shaker(kind='shaker', seed=0):
    r = rng(seed + 900); t = tt(.16 if kind == 'shaker' else .3)
    n = r.normal(0, 1, len(t))
    if kind == 'shaker':
        y = bp(n, 3800, 8500) * np.sin(np.clip(t / .035, 0, 1) * np.pi / 2) ** 2 * np.exp(-np.maximum(0, t - .03) / .022)
    else:                                                    # tambourine: noise plus tiny jingle modes
        y = .5 * bp(n, 4500, 9000) * np.exp(-t / .035)
        for f in (4100, 5230, 6370, 7450): y = y + .12 * np.sin(2 * np.pi * f * (1 + r.normal(0, .01)) * t + r.random() * 6) * np.exp(-t / .06)
    return edges(norm(y), .002, .03)


# ---------------------------------------------------------------- space and mastering
def reverb_ir(rt=1.4, pre=.018, damp=3200, seed=3):
    """Stereo room: sparse early reflections, then a diffuse tail whose highs die first."""
    n = int((rt * 1.25 + pre) * SR); r = rng(seed); t = np.arange(n) / SR; ir = np.zeros((n, 2))
    for ch in range(2):
        w = r.normal(0, 1, n); tail = 0
        for lo, hi, k in ((160, 600, 1.0), (600, 1800, .85), (1800, damp * 1.6, .5)):
            tail = tail + bp(w, lo, hi, 1) * np.exp(-6.9 * t / (rt * k))
        tail *= np.clip(t / .03, 0, 1); ir[:, ch] = tail / np.sqrt((tail ** 2).sum())
        for _ in range(9):
            i = int(r.uniform(.004, .05) * SR); ir[i, ch] += r.choice([-1, 1]) * .16 * np.exp(-i / SR / .03)
        ir[:, ch] = lp(ir[:, ch], 5500, 1)
    p = int(pre * SR); return np.concatenate([np.zeros((p, 2)), ir])[:n]


def circ_conv(x, ir):
    """Circular convolution: the tail of the last bar lands on the first bar, as on the second pass."""
    n = len(x); k = np.zeros((n, 2))
    for i in range(0, len(ir), n): k[:len(ir[i:i + n])] += ir[i:i + n]
    return fft.irfft(fft.rfft(x, axis=0) * fft.rfft(k, axis=0), n, axis=0)


def eq_curve(f, bands, lowcut=70, highcut=11000):
    """bands: (centre Hz, dB, width in octaves)."""
    f = np.maximum(f, 1); db = sum(g * np.exp(-.5 * (np.log2(f / c) / w) ** 2) for c, g, w in bands) if bands else 0 * f
    return 10 ** (db / 20) / np.sqrt(1 + (lowcut / f) ** 6) / np.sqrt(1 + (f / highcut) ** 6)


def circ_eq(x, bands, **k):
    n = len(x); return fft.irfft(fft.rfft(x, axis=0) * eq_curve(fft.rfftfreq(n, 1 / SR), bands, **k)[:, None], n, axis=0)


def limit(x, ceil_db=-1.6, wrap=True, look=.004):
    """True-peak limiter (4x oversampled detector); wraps around the seam for loops."""
    c = 10 ** (ceil_db / 20); mode = 'wrap' if wrap else 'nearest'; y = x if x.ndim == 2 else x[:, None]
    pad = 256; e = np.concatenate([y[-pad:], y, y[:pad]]) if wrap else np.pad(y, ((pad, pad), (0, 0)))
    up = np.abs(signal.resample_poly(e, 4, 1, axis=0)).max(1).reshape(-1, 4).max(1)[pad:-pad]
    w = int(look * SR) | 1; g = np.minimum(1, c / np.maximum(up, 1e-9))
    g = ndimage.minimum_filter1d(g, 2 * w + 1, mode=mode)
    g = ndimage.uniform_filter1d(ndimage.uniform_filter1d(g, w, mode=mode), w, mode=mode)
    return x * (g[:, None] if x.ndim == 2 else g)


def glue(x, ratio=1.8, win=.12):
    """Gentle circular bus compression above the median level."""
    p = ndimage.gaussian_filter1d((x ** 2).mean(1), win * SR, mode='wrap', truncate=3) ** .5
    th = np.median(p); return x * (np.maximum(p / th, 1) ** (1 / ratio - 1))[:, None]


def ebur(x, ch):
    """(integrated LUFS, momentary max, true peak dBTP), measured by ffmpeg."""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-f', 'f32le', '-ar', str(SR), '-ac', str(ch), '-i', '-', '-af',
                        'ebur128=peak=true:framelog=verbose', '-v', 'verbose', '-f', 'null', '-'], input=x.astype('<f4').tobytes(), capture_output=True).stderr.decode()
    import re
    ms = [float(v) for v in re.findall(r'M:\s*(-?[\d.]+)', r)]; s = r[r.rfind('Summary'):]
    g = lambda p: float((re.search(p, s) or [0, 'nan'])[1])
    return g(r'I:\s*(-?[\d.]+)'), max(ms or [-99]), g(r'Peak:\s*(-?[\d.]+)')
