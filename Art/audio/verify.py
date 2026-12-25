"""Checks the delivered files: loudness, edges, balance, seam, onsets, tuning, harmony. Spectrograms go to qa/."""
import glob, os, sys
from PIL import Image, ImageDraw
from synth import *
HERE = os.path.dirname(os.path.abspath(__file__)); A = HERE + '/../../Assets/Resources/Audio'; os.makedirs(HERE + '/qa', exist_ok=True)
N = 'C C# D Eb E F F# G G# A Bb B'.split()

def load(f):
    ch = 2 if f.endswith('ogg') else 1
    return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-f', 'f32le', '-'], capture_output=True).stdout, '<f4').reshape(-1, ch).astype(float)

def bands(x):
    X = (np.abs(np.fft.rfft(x, axis=0)) ** 2).sum(1); f = np.fft.rfftfreq(len(x), 1 / SR); T = X.sum()
    return ' '.join(f'{10*np.log10(X[(f>=a)&(f<b)].sum()/T+1e-9):6.1f}' for a, b in ((0, 150), (150, 500), (500, 2000), (2000, 5000), (5000, 20000)))

def spec(x, w=900, h=360, marks=()):
    m = x.mean(1); hop = max(1, len(m) // w); L = 4096 if len(m) > SR * 5 else 1024; p = np.pad(m, L // 2)
    S = np.stack([np.abs(np.fft.rfft(p[i * hop:i * hop + L] * np.hanning(L), 8192)) for i in range(min(w, (len(p) - L) // hop))], 1)
    f = np.geomspace(60, 16000, h)[::-1]; D = 20 * np.log10(S[(f / SR * 8192).astype(int)] + 1e-9); D = np.clip((D - D.max() + 75) / 75, 0, 1)
    im = Image.fromarray(np.uint8(np.stack([D ** .8, D ** 1.8, .35 * D + .2 * (D > 0)], 2) * 255)); d = ImageDraw.Draw(im)
    for q in (150, 500, 2000, 5000): y = int(np.abs(f - q).argmin()); d.line([(0, y), (12, y)], fill='white'); d.text((15, y - 5), str(q), fill='white')
    for t in marks: d.line([(t / hop, 0), (t / hop, 10)], fill='white')
    return im

def flux(m, hop=256):
    S = np.log1p(200 * np.abs(signal.stft(m, SR, nperseg=1024, noverlap=1024 - hop, boundary=None, padded=False)[2])); return np.maximum(np.diff(S, axis=1), 0).sum(0)

def sfx():
    print(f"{'file':9} dur   Mmax   TP   first/last  peak@ms rise   bands <150 150-500 .5-2k 2-5k >5k   phoneloss")
    ims = []
    for f in sorted(glob.glob(A + '/*.wav')):
        x = load(f); n = os.path.basename(f)[:-4]; pad = lambda y: np.concatenate([np.zeros((SR // 2, 1)), y, np.zeros((SR, 1))])
        _, M, tp = ebur(pad(x), 1); ph = ebur(pad(hp(x[:, 0], 300, 4)[:, None]), 1)[1]; e = np.abs(x[:, 0]); k = e.argmax(); a = np.argmax(e > e.max() * .1)
        print(f"{n:9} {len(x)/SR:.2f} {M:6.1f} {tp:5.1f} {e[0]:.5f}/{e[-1]:.5f} {k/SR*1000:6.0f} {a/SR*1000:5.1f}  {bands(x)}  {ph-M:5.1f}")
        im = spec(x, 300, 200); c = Image.new('RGB', (310, 218)); c.paste(im, (0, 16)); ImageDraw.Draw(c).text((4, 2), f'{n} {len(x)/SR:.2f}s', fill='white'); ims.append(c)
    W = Image.new('RGB', (310 * 6, 218 * 3))
    for i, c in enumerate(ims): W.paste(c, (310 * (i % 6), 218 * (i // 6)))
    W.save(HERE + '/qa/sfx.png')

def music(names):
    ims = []
    for n in names:
        x = load(f'{A}/{n}.ogg'); z = np.load(f'{HERE}/qa/{n}.npz', allow_pickle=True); ref = z['out']; spb, beats = float(z['spb']), int(z['beats']); m = x.mean(1); L = len(x)
        I, M, tp = ebur(np.concatenate([x, x]), 2); ph = ebur(hp(np.concatenate([x, x]).T, 300, 4).T, 2)[0]
        print(f"\n== {n}: {L/SR:.2f}s len ok={L == len(ref)} LUFS {I} Mmax {M} TP {tp} | bands {bands(x)} | phone loss {ph-I:.1f} | L/R corr {np.corrcoef(x.T)[0,1]:.2f}")
        tw = np.concatenate([x[-SR:], x[:SR]]); d2 = np.abs(np.diff(tw, 2, axis=0)).max(1); al = np.abs(np.diff(x, 2, axis=0)).max(1)
        fl = flux(np.concatenate([m[-SR * 4:], m[:SR * 4]])); fa = flux(m); s = SR * 4 // 256
        err = x - ref; er = lambda a: 10 * np.log10((ref[a] ** 2).sum() / (err[a] ** 2).sum())
        print(f"  seam: step {np.abs(x[0]-x[-1]).max():.4f} (p99 of all steps {np.percentile(np.abs(np.diff(x,axis=0)),99):.4f}); curvature {d2[SR-40:SR+40].max():.4f} vs p99.9 {np.percentile(al,99.9):.4f}; flux at seam {fl[s-6:s+6].max():.0f} vs p99 {np.percentile(fa,99):.0f}; codec SNR first/last 50ms {er(slice(0,2205)):.0f}/{er(slice(-2205,None)):.0f} dB, all {er(slice(None)):.0f}")
        eb = [10 * np.log10((x[int(i * 4 * beats * spb):int((i + 1) * 4 * beats * spb)] ** 2).mean()) for i in range(int(round(L / spb / beats / 4)))]
        print('  4-bar RMS dB:', ' '.join(f'{v:.1f}' for v in eb))
        k = fa > np.percentile(fa, 90); pk = [i for i in range(2, len(fa) - 2) if k[i] and fa[i] == fa[i - 2:i + 3].max()]
        g = (np.array(pk) * 256 + 768) / spb * 2; dv = (g - np.round(g)) * spb / 2 / SR * 1000; print(f'  onsets {len(pk)/(L/SR):.1f}/s, offset from 8th grid median {np.median(dv):+.0f} ms, IQR {np.percentile(dv,75)-np.percentile(dv,25):.0f} ms, within 40 ms {np.mean(np.abs(dv)<40):.0%}')
        X = np.abs(np.fft.rfft(m * np.hanning(L))); f = np.fft.rfftfreq(L, 1 / SR); c = 12 * np.log2(np.maximum(f, 1) / 440); w = (f > 200) & (f < 1500); W = X[w] ** 2; r = c[w] % 1
        print(f'  global tuning {100*np.angle((W*np.exp(2j*np.pi*r)).sum())/(2*np.pi):+.1f} cents, concentration {np.abs((W*np.exp(2j*np.pi*r)).sum())/W.sum():.2f}')
        score = z['score'].item(); ch = z['chords']; Q = {'': (0, 4, 7), 'm': (0, 3, 7), '5': (0, 7)}
        def tones(t):
            c = next(c for a, d, c in ch if a <= t < a + d); i = 2 if len(c) > 1 and c[1] in '#b' else 1; return c, {(midi(c[:i].lower() + '0') + q) % 12 for q in Q[c[i:]]}
        mel = [b for b in score if b in ('lead', 'flute', 'horn', 'ney', 'dulc', 'str')]; bad = []
        for b in mel:
            for t, p, d in score[b]:
                if d >= 1 and p % 12 not in tones(t)[1]: bad.append(f'{b} bar{int(t//beats)+1}.{t%beats+1:g} {N[p%12]}/{tones(t)[0]} d{d:g}')
        clash = []
        for i, b in enumerate(mel):
            for b2 in mel[i + 1:]:
                for t, p, d in score[b]:
                    for t2, p2, d2_ in score[b2]:
                        o = min(t + d, t2 + d2_) - max(t, t2)
                        if o >= .75 and abs(p - p2) % 12 in (1, 11): clash.append(f'{b}/{b2} bar{int(max(t,t2)//beats)+1} {N[p%12]}-{N[p2%12]} {o:g}b')
        print('  long non-chord tones:', '; '.join(bad) or 'none'); print('  semitone rubs >= .75 beat:', '; '.join(clash) or 'none')
        sung = []                                             # is the written melody the pitch actually audible?
        for b in mel:
            hit = 0; tot = 0
            for t, p, d in score[b]:
                if d < 1: continue
                a = int((t + .15) * spb); seg = m[a:a + int(d * .75 * spb)]; S = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), 1 << 17)); q = np.fft.rfftfreq(1 << 17, 1 / SR); f0 = hz(p)
                pk_ = lambda c0: S[(q > c0 * .985) & (q < c0 * 1.015)].max(); tot += 1; hit += pk_(f0) > 1.6 * max(pk_(f0 * 2 ** (1 / 12)), pk_(f0 / 2 ** (1 / 12))) and pk_(f0) > .12 * S[q > 150].max()
            sung.append(f'{b} {hit}/{tot}')
        print('  written notes audible in the mix:', ', '.join(sung))
        spec(x, 1500, 360, [i * 4 * beats * spb for i in range(20)]).save(f'{HERE}/qa/{n}.png')
        j = np.concatenate([x[-SR * 3 // 2:], x[:SR * 3 // 2]]); im = spec(j, 500, 250, [SR * 1.5]); ims.append(im)
    W = Image.new('RGB', (510 * len(ims), 250))
    for i, c in enumerate(ims): W.paste(c, (510 * i, 0))
    W.save(HERE + '/qa/seams.png')

if __name__ == '__main__':
    a = sys.argv[1:]
    if not a or a == ['sfx']: sfx()
    if a != ['sfx']: music(a or ['Menu', 'Battle1', 'Battle2', 'Battle3', 'Boss'])
