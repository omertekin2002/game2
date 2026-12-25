"""Tuning, decay and brightness of every instrument, one note at a time."""
from synth import *
def f0(x, f):
    x = x[int(.12*SR):]; n = 1 << 19; X = np.abs(np.fft.rfft(x*np.hanning(len(x)), n)); q = np.fft.rfftfreq(n, 1/SR)
    m = (q > f*.94) & (q < f*1.06); return q[m][X[m].argmax()]
for name, fn, notes in (('lute', lambda n: pluck(n, 1.5), 'd3 a3 d4 a4 d5 a5'), ('oud', lambda n: pluck(n, 1.5, .5, 'oud'), 'd3 d4 a4 d5'),
    ('dulcimer', lambda n: pluck(n, 1.5, .5, 'dulcimer'), 'd4 a4 d5 a5'), ('bass', lambda n: pluck(n, 1.5, .5, 'bass'), 'd2 a2 d3'),
    ('flute', lambda n: flute(n, 1.5), 'd4 a4 d5 a5'), ('ney', lambda n: flute(n, 1.5, .5, 'ney'), 'd4 a4 d5'), ('horn', lambda n: horn(n, 1.5), 'd3 a3 d4 a4'),
    ('brass', lambda n: horn(n, 1.5, .6, 'brass'), 'd3 d4 d5'), ('strings', lambda n: strings(n, 1.5), 'd3 d4 a4')):
    o = []
    for n in notes.split():
        x = fn(n); X = np.abs(np.fft.rfft(x))**2; q = np.fft.rfftfreq(len(x), 1/SR)
        e = lambda a: 10*np.log10((x[int(a*SR):int((a+.1)*SR)]**2).mean()+1e-12)
        o.append(f"{n}: {1200*np.log2(f0(x, hz(n))/hz(n)):+.1f}c cent={int((X*q).sum()/X.sum())} dec1s={e(1.1)-e(.1):.0f}dB")
    print(f'{name:9}', ' | '.join(o))
for k in 'dum tek ka taiko tom side'.split():
    x = drum(k); X = np.abs(np.fft.rfft(x))**2; q = np.fft.rfftfreq(len(x), 1/SR); print(k, 'peak', int(q[X.argmax()]), 'share<150', round(X[q<150].sum()/X.sum(),2))
