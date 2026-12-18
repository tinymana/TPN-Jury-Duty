"""Makes the channel's own sounds and the music beds under the show, from nothing but arithmetic. The opening theme too, until there's a recorded one: put that in studio/assets/sfx/theme.mp3, with its big moment 5.4 seconds in.
   python tools/sound.py jury            needs numpy, scipy and ffmpeg"""
import os, subprocess, sys, tempfile, wave
import numpy as np
from scipy.signal import butter, lfilter, fftconvolve
SR = 44100; OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'studio', 'assets', 'sfx'); R = np.random.default_rng(1974); T = lambda d: np.arange(int(d * SR)) / SR; N = lambda d: R.standard_normal(int(d * SR))
def flt(x, f, k='low', o=2): b, a = butter(o, np.array(f) / (SR / 2), k); return lfilter(b, a, x)
def add(b, at, s, g=1.):
    i = int(at * SR); n = min(len(s), len(b) - i)
    if n > 0: b[i:i + n] += s[:n] * g
def fade(x, a=.004, r=.03): n, m = int(a * SR), int(r * SR); x = x.copy(); x[:n] *= np.linspace(0, 1, n); x[-m:] *= np.linspace(1, 0, m); return x
IR = [flt(R.standard_normal(int(2.4 * SR)) * np.exp(-T(2.4) * 2.6), [180, 5200], 'band') for _ in 'LR']; IR = [i / np.sqrt(np.sum(i ** 2)) for i in IR]
def room(x, wet=.35): return np.stack([x * (1 - wet * .5) + wet * fftconvolve(x, i)[:len(x)] for i in IR], 1)
def save(n, x, peak=.8, q='112k'):
    x = x if x.ndim == 2 else np.stack([x, x], 1); x = x / np.abs(x).max() * peak
    with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as t: p = t.name
    with wave.open(p, 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype('<i2').tobytes())
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', p, '-b:a', q, os.path.join(OUT, n + '.mp3')], check=True); os.remove(p)
hz = lambda m: 440 * 2 ** ((m - 69) / 12)
def brass(f, d, v=1.):
    """A short brass stab: a bright wave that opens and closes."""
    t = T(d); vib = 1 + .0015 * np.sin(2 * np.pi * 5.2 * t); e = np.minimum(1, t / .025) * np.exp(-t * 1.6); return sum(np.sin(2 * np.pi * f * k * t * vib + k) / k * np.exp(-k * (.12 + .5 * np.exp(-t * 22) + t * .25)) for k in range(1, 12)) * e * v
def kick(d=.4): t = T(d); return np.sin(2 * np.pi * (46 * t + 9 * (1 - np.exp(-t * 34)))) * np.exp(-t * 9) + flt(N(d), 3000) * np.exp(-t * 200) * .5
def snare(d=.3): t = T(d); return np.sin(2 * np.pi * 190 * t) * np.exp(-t * 26) * .6 + flt(N(d), [900, 9000], 'band') * np.exp(-t * 17)
def hat(d=.06): return flt(N(d), 7000, 'high') * np.exp(-T(d) * 80)
def sweep(d, lo, hi, p=1.):
    t = T(d); w = np.zeros(len(t)); n = N(d)
    for a in range(0, len(t), 1024): k = a / len(t); q = np.sin(np.pi * k) ** p; seg = flt(n[max(0, a - 2048):a + 1024], [lo * (1 + 6 * q), hi * (1 + 5 * q)], 'band')[-min(1024, len(t) - a):]; w[a:a + len(seg)] = seg
    return w * np.sin(np.pi * t / d) ** 2
def loop(M, n): M = M.copy(); k = len(M) - n; M[:k] += M[n:]; return M[:n]
def tone(f, d, ks=(1,), dec=0., a=.004, r=.04): t = T(d); return fade(sum(np.sin(2 * np.pi * f * k * t) / k ** 1.2 * np.exp(-t * dec * (1 + .35 * k)) for k in ks), a, r)
def bells(f, d, g=1., parts=((1, 1, 1.6), (2.76, .5, 2.6), (5.4, .25, 4.5), (8.9, .12, 7.))): t = T(d); return fade(sum(np.sin(2 * np.pi * f * r * t) * a * np.exp(-t * k) for r, a, k in parts), .001, .05) * g
def pluck(f, d=.9, b=1.): t = T(d); return fade(sum(np.sin(2 * np.pi * f * k * t * (1 + .0002 * k * k)) / k ** (1.1 / b) * np.exp(-t * (3 + 2.2 * k)) for k in range(1, 10)), .002, .05)
def vibes(f, d=1.6): t = T(d); return fade((np.sin(2 * np.pi * f * t) + .22 * np.sin(8 * np.pi * f * t) * np.exp(-t * 7)) * np.exp(-t * 1.9) * (1 + .28 * np.sin(2 * np.pi * 5.4 * t)), .002, .1)
def organ(f, d): t = T(d); v = t + .00035 * np.sin(2 * np.pi * 6.1 * t) / 1; return fade(sum(np.sin(2 * np.pi * f * k * v) * g for k, g in ((.5, .5), (1, 1), (1.5, .35), (2, .5), (3, .22), (4, .16))), .02, .06)
def piano(f, d=1.2): t = T(d); return fade(sum(np.sin(2 * np.pi * f * k * t * (1 + .00035 * k * k)) * .8 ** k * np.exp(-t * (1.6 + .7 * k)) for k in range(1, 9)) + flt(N(d), 2400) * np.exp(-t * 120) * .06, .002, .08)
def upright(f, d): t = T(d); return fade((np.sin(2 * np.pi * f * t) + .55 * np.sin(4 * np.pi * f * t) * np.exp(-t * 4) + .25 * np.sin(6 * np.pi * f * t) * np.exp(-t * 8)) * np.exp(-t * 2.1) + flt(N(d), 900) * np.exp(-t * 90) * .12, .004, .05)
def strings(f, d, a=.8): t = T(d); e = np.clip(np.minimum(t / a, (d - t) / a), 0, 1) ** .8; return sum(flt(2 * ((f * (1 + x) * t + p) % 1) - 1, min(2600, f * 5)) for x, p in ((-.0022, .1), (.0005, .43), (.0026, .77))) / 3 * e
def snap(): return flt(N(.09), [1500, 5200], 'band') * np.exp(-T(.09) * 70)
def brush(d=.22): return flt(N(d), [2200, 9000], 'band') * np.sin(np.pi * np.clip(T(d) / d, 0, 1)) ** .6
def ride(d=.5): t = T(d); return flt(N(d), 5500, 'high') * np.exp(-t * 14) * .6 + sum(np.sin(2 * np.pi * f * t) for f in (3170, 4210, 5430)) * np.exp(-t * 9) * .05
class Mix:
    def __init__(s, L, tail=2.): s.L = L; s.M = np.zeros((int((L + tail) * SR), 2))
    def lay(s, at, x, g=1., pan=0.):
        i = max(0, int(at * SR)); n = min(len(x), len(s.M) - i)
        if n > 0: s.M[i:i + n, 0] += x[:n] * g * (1 - pan) / 1.4; s.M[i:i + n, 1] += x[:n] * g * (1 + pan) / 1.4
    def out(s, name, wet=.2, peak=.6, q='128k'): m = s.M.mean(1); w = np.stack([fftconvolve(m, i)[:len(s.M)] for i in IR], 1); save(name, loop(s.M + w * wet, int(s.L * SR)), peak, q)
def common(tail=170):
    save('whoosh', room(sweep(.8, 180, 900), .25), .6); t = T(.12); save('tick', room(fade(np.sin(2 * np.pi * 1900 * t) * np.exp(-t * 60) + .5 * np.sin(2 * np.pi * 2850 * t) * np.exp(-t * 80), .001, .03), .2), .5)
    d = 20; b = np.stack([flt(N(d), tail) * .5 + flt(N(d), [200, 1200], 'band') * .03 for _ in 'LR'], 1); x = int(1.5 * SR); r = np.linspace(0, 1, x)[:, None]; b[:x] = b[:x] * r + b[-x:] * (1 - r); save('room', b[:-x], .5, '96k')
def boom(): t = T(2.6); return fade(np.sin(2 * np.pi * (38 * t + 5 * (1 - np.exp(-t * 14)))) * np.exp(-t * 1.9) + flt(N(2.6), 240) * np.exp(-t * 6) * 1.6, .002, .5)

def horns(ns, d, v=1.): return sum(brass(hz(n), d, v) for n in ns)
def crash(d=2.2): return flt(N(d), 4200, 'high') * np.exp(-T(d) * 2.1) + flt(N(d), [2200, 5200], 'band') * np.exp(-T(d) * 5) * .4
def roll(d, a=.25, b=1.):
    x = np.zeros(int((d + .2) * SR)); at = 0.
    while at < d: add(x, at, snare(.12), (a + (b - a) * (at / d) ** 1.6) * R.uniform(.85, 1.1)); at += .042
    return x
def crowd(d, up=.25, down=1.4, claps=26., whoop=5):
    """A studio audience: lots of hands, and some people who can't help themselves."""
    t = T(d); e = np.clip(np.minimum(t / up, (d - t) / down), 0, 1); x = np.zeros(len(t))
    for _ in range(int(claps * d * 6)): at = R.uniform(0, d - .06); f = R.uniform(900, 2100); add(x, at, flt(N(.03), [f * .7, f * 1.6], 'band') * np.exp(-T(.03) * 190), R.uniform(.3, 1.) ** 2 * e[int(at * SR)])
    r = np.zeros(len(t))
    for _ in range(26):                                                              # the roar: voices on ah, each a little different
        f = R.uniform(170, 420); ph = 2 * np.pi * np.cumsum(f * (1 + .05 * np.sin(2 * np.pi * R.uniform(.3, 1.2) * t + R.uniform(0, 6)) + .012 * np.sin(2 * np.pi * R.uniform(5, 7) * t))) / SR; r += sum(np.sin(ph * k) / k for k in range(1, 9)) * np.clip(np.sin(np.pi * np.clip((t / d - R.uniform(-.1, .25)) * R.uniform(1., 1.6), 0, 1)), 0, 1)
    x = x * 1.1 + (flt(r, [600, 1300], 'band') * .030 + flt(N(d), [500, 2400], 'band') * .16) * e
    for _ in range(whoop): at = R.uniform(.1, max(.2, d - 1.2)); q = T(.55); f0 = R.uniform(520, 820); add(x, at, flt(sum(np.sin(2 * np.pi * np.cumsum(f0 * k * (1 + .7 * np.sin(np.pi * q / .62))) / SR) / k for k in range(1, 5)), [500, 3200], 'band') * np.sin(np.pi * q / .55) ** .7, .10)
    return x

def timp(m, d=1.6): t = T(d); f = hz(m); return fade(np.sin(2 * np.pi * (f * t + 1.2 * (1 - np.exp(-t * 22)))) * np.exp(-t * 3.2) + .4 * np.sin(2 * np.pi * f * 1.5 * t) * np.exp(-t * 6) + flt(N(d), 700) * np.exp(-t * 60) * .5, .001, .1)
def harpsi(f, d=.7): t = T(d); return fade(sum(np.sin(2 * np.pi * f * k * t) * (.9 ** k) * (1 if k % 5 else .4) * np.exp(-t * (3.2 + .5 * k)) for k in range(1, 15)) + flt(N(d), [2500, 8000], 'band') * np.exp(-t * 300) * .2, .001, .06)
def bassoon(f, d): t = T(d); e = np.clip(np.minimum(t / .03, (d - t) / .06), 0, 1); v = t + .0004 * np.sin(2 * np.pi * 5.5 * t); return sum(np.sin(2 * np.pi * f * k * v) * g for k, g in ((1, .5), (2, 1), (3, .8), (4, .45), (5, .3), (6, .15), (8, .08))) * e
def knock(g=1.):
    """A gavel on its block: hardwood, a little ring, and the room it's in."""
    t = T(.5); return sum(np.sin(2 * np.pi * f * t + k) * a * np.exp(-t * r) for k, (f, a, r) in enumerate(((212, 1., 26), (431, .9, 38), (818, .75, 55), (1460, .5, 80), (2390, .3, 120)))) * g + flt(N(.5), [300, 5200], 'band') * np.exp(-t * 150) * 1.6 + np.sin(2 * np.pi * 88 * t) * np.exp(-t * 20) * .7
def voices(d, pitch, shape, n=24, band=(500, 1600)):
    """A room full of people. shape: how loud they are over time"""
    t = T(d); r = np.zeros(len(t))
    for _ in range(n):
        f = R.uniform(*pitch); at = R.uniform(0, .12); ph = 2 * np.pi * np.cumsum(f * (1 + .06 * np.sin(2 * np.pi * R.uniform(.5, 2.5) * t + R.uniform(0, 6)))) / SR; syl = np.clip(.55 + .45 * np.sin(2 * np.pi * R.uniform(2.4, 4.6) * t + R.uniform(0, 6)), 0, 1); r += sum(np.sin(ph * k) / k for k in range(1, 8)) * syl * R.uniform(.4, 1)
    return flt(r, band, 'band') * shape


def jury():
    common(150); q = .6                                                               # a hundred beats a minute, so the tenth beat lands at 5.4 seconds
    X = Mix(13.4, 1.4); B = lambda k: k * q
    for k in range(9): X.lay(B(k), timp(38 if k % 2 == 0 else 33), .16 + .015 * k)                                   # the quiet walk in, under his voice
    for k, n in ((0, (50, 57, 62, 65)), (3, (48, 55, 64, 67)), (6, (45, 57, 61, 67))): [X.lay(B(k), strings(hz(m), 3 * q + .5, .5), .035 + .006 * k / 3, (-.4, -.1, .2, .4)[i]) for i, m in enumerate(n)]
    for k, m in enumerate((62, 65, 69, 74, 72, 70, 69, 67, 69)): X.lay(B(k), harpsi(hz(m), .5), .055, .3); X.lay(B(k + .5), harpsi(hz(m - 5), .4), .032, .3)
    X.lay(B(7), roll(2 * q, .1, 1.), .16)
    H = ((0, (50, 57, 62, 66, 69, 74), .7), (1, (50, 57, 62, 66, 69, 74), .3), (1.5, (52, 59, 62, 67, 71, 76), .3), (2, (54, 57, 62, 69, 74, 78), .95), (3.5, (52, 57, 61, 67, 69, 76), .3), (4, (50, 55, 59, 62, 67, 74), .7), (5, (47, 54, 59, 62, 66, 74), .6), (6, (52, 55, 59, 64, 67, 71), .6), (7, (45, 57, 61, 64, 67, 73), .62), (8, (38, 50, 57, 62, 66, 69, 74), 2.6))
    for k, n, d in H: X.lay(B(9 + k), fade(horns(n, d), .004, .05 if d < 2 else .9), .115 if k < 8 else .14, -.1); k % 1 == 0 and X.lay(B(9 + k), timp(n[0] - 12 if n[0] > 44 else n[0]), .42)
    for k, m in ((0, 86), (1, 86), (1.5, 88), (2, 90), (3, 88), (3.5, 85), (4, 86), (4.5, 83), (5, 81), (5.5, 83), (6, 79), (6.5, 78), (7, 76), (7.5, 85), (8, 86)): X.lay(B(9 + k), strings(hz(m), .5 if k < 8 else 2.4, .05), .05, .3); X.lay(B(9 + k), bells(hz(m), .8), .02, .4)
    for k in range(8): X.lay(B(9 + k), snare(.2), .16 if k % 2 else .08); X.lay(B(9 + k), roll(.12, .6, 1.), .05)
    X.lay(B(9), crash(), .30, .2); X.lay(B(17), crash(), .32, -.2); X.lay(B(16), roll(q), .2)
    for i, at in enumerate((8, 8.5, 9)): X.lay(B(at), knock(), .34)
    X.lay(B(17), knock(), .4); M = X.M.copy(); m = M.mean(1); M += np.stack([fftconvolve(m, i)[:len(M)] for i in IR], 1) * .24; M[-int(.9 * SR):] *= np.linspace(1, 0, int(.9 * SR))[:, None]; save('theme', M, .85, '160k')

    save('gavel', room(np.pad(knock(), (0, int(.7 * SR))), .22), .85); s = np.zeros(int(1.2 * SR)); add(s, 0, flt(N(.09), 900) * np.exp(-T(.09) * 50), 2.); add(s, 0, knock(.4), .5); add(s, .02, flt(N(.14), [1200, 5000], 'band') * np.exp(-T(.14) * 45), .35); save('stamp', room(s, .16), .75)
    w = np.zeros(int(2.6 * SR))
    for at, n, d in ((0, (50, 57, 62), .16), (.2, (50, 57, 62), .16), (.4, (50, 57, 62, 66, 69, 74), 1.2)): add(w, at, fade(horns(n, d), .003, .05 if d < .5 else .5), .3); add(w, at, timp(38), .8)
    save('sting', room(w, .28), .7); o = np.zeros(int(2.6 * SR)); add(o, 0, fade(horns((38, 44, 50, 56, 62), 1.5), .003, .6), .3); add(o, 0, timp(33, 2.), 1.2); add(o, 0, crash(1.8), .5); add(o, 0, boom()[:int(2.4 * SR)], .5); save('over', room(o, .3), .85)
    d = 1.7; t = T(d); save('gasp', room(flt(N(d), [900, 3600], 'band') * (np.exp(-((t - .28) / .13) ** 2)) * .9 + voices(d, (150, 330), np.clip((t - .42) * 4, 0, 1) * np.exp(-np.clip(t - .55, 0, 9) * 3.2)) * .05, .35), .6)
    d = 4.2; t = T(d); save('murmur', room(voices(d, (95, 250), np.clip(np.minimum(t / .5, (d - t) / 2.2), 0, 1), 30, (260, 1500)) * .06, .4), .55)
    b = np.zeros(int(2. * SR)); add(b, 0, bells(1244, 1.9), 1.); add(b, 0, bells(1661, 1.2), .35); save('bell', room(b, .3), .55)
    p = np.zeros(int(.8 * SR))
    for at, d, g in ((0, .16, .7), (.11, .22, 1.), (.31, .12, .45)): add(p, at, flt(N(d), [1800, 8500], 'band') * np.sin(np.pi * T(d) / d) ** 1.5 * (1 + .6 * np.sin(2 * np.pi * 47 * T(d))), g)
    save('paper', room(p, .12), .5); d = np.zeros(int(2.6 * SR)); add(d, 0, flt(roll(1.6, .3, 1.), [120, 5200], 'band'), .8); [add(d, .1 * i, timp(38, .5), .10 + .03 * i) for i in range(16)]; add(d, 1.62, timp(38, .9), 1.1); save('drum', room(d, .25), .65)

    J = [(38, (62, 65, 69)), (36, (60, 64, 67)), (34, (62, 65, 70)), (33, (61, 64, 69)), (38, (62, 65, 69)), (43, (62, 67, 70)), (33, (61, 64, 67)), (38, (62, 65, 69))]
    def court(name, bpm, peak, lead=True):                                             # a pompous little walk for bassoon and harpsichord
        q = 60 / bpm; X = Mix(len(J) * 4 * q)
        for i, (r, n) in enumerate(J):
            o = i * 4 * q
            for at, m in ((0, r), (1, r + 7), (2, r + 12), (3, r + 7)): X.lay(o + at * q, bassoon(hz(m), q * .55), .16 if at == 0 else .11, -.2)
            for at in (1, 3): [X.lay(o + at * q, harpsi(hz(m), .35), .045, .25) for m in n]
            if lead:
                for at, m in (((0, 74), (.5, 73), (1, 74), (2, 77)), ((0, 76), (1.5, 72), (2, 74)), ((0, 74), (.5, 72), (1, 70), (2.5, 69)), ((0, 69), (1, 73), (2, 76)))[i % 4]: X.lay(o + at * q, pluck(hz(m), .5), .12, .3)
            X.lay(o, timp(r if r > 35 else r + 12, .8), .10)
        X.out(name, .22, peak)
    court('court', 104, .55); court('bed', 104, .55)
    q = 60 / 66; L = [(38, (60, 65, 69, 76)), (43, (59, 65, 69, 74)), (36, (59, 64, 67, 74)), (33, (61, 67, 70, 76))] * 2; X = Mix(len(L) * 4 * q)          # the lounge: a slow piano and a fire that isn't there
    for i, (r, n) in enumerate(L):
        o = i * 4 * q; X.lay(o, upright(hz(r), 2 * q), .30); X.lay(o + 2 * q, upright(hz(r + 7), 1.6 * q), .20)
        for at, g in ((0, .11), (1.66, .07), (2.66, .08)): [X.lay(o + at * q + k * .012, piano(hz(m), 1.8), g, -.2 + .13 * k) for k, m in enumerate(n)]
        for at in (0, 1, 2, 3): X.lay(o + at * q, brush(), .05 if at % 2 else .028, .2)
        for at, k in (((1, 3), (1.66, 2), (3, 1)), ((.66, 2), (2, 3)), ((1, 1), (1.66, 2), (2.66, 3)), ((2, 2),))[i % 4]: X.lay(o + at * q, vibes(hz(n[k] + 12)), .05, .35)
    X.out('lounge', .28, .5); X = Mix(8.)                                               # the clock while the jury votes. One beat is half a second
    for b, (r, n) in enumerate(((38, (62, 65, 69)), (38, (62, 65, 70)), (36, (60, 64, 67)), (33, (61, 64, 67)))):
        o = b * 2.; [X.lay(o + e * .5, bassoon(hz(r + (0, 7, 12, 7)[e]), .22), .13, -.2) for e in range(4)]
        for e in range(8): X.lay(o + e * .25, harpsi(hz(n[(0, 1, 2, 1)[e % 4]] + (12 if e % 4 == 2 else 0)), .3), .06, .25)
        for e in range(4): t_ = T(.05); X.lay(o + e * .5, fade(np.sin(2 * np.pi * (1500 if e % 2 else 1900) * t_) * np.exp(-t_ * 90), .001, .01), .16)
        X.lay(o, timp(r if r > 35 else r + 12, .9), .14)
    X.out('think', .18, .55)
if __name__ == '__main__': os.makedirs(OUT, exist_ok=True); globals()[sys.argv[1]](); print(sorted(os.listdir(OUT)))
