"""Sound kit of the reels, synthesized with numpy (zero cost, no licences). One Synth holds the music bus and the
effects bus of a reel; every reel module fills them in its sound(j, x) function."""
import wave
from types import SimpleNamespace

import numpy as np

import gift_shots as S

SR = 44100
RNG = np.random.default_rng(7)


def kit(j):
    n = int(j["total"] * SR)
    mus, fx = np.zeros(n + SR * 4), np.zeros(n + SR * 4)
    st = [a if k else 0.0 for k, (a, _) in enumerate(j["tl"])] + [j["total"]]
    act = {a: (st[k], st[k + 1]) for k, a in enumerate(j["acts"])}
    at = lambda a, w, q=.5: S.cue(j, a, w, q)
    segs = S.segments(j)
    shot = lambda a, k: next(s for m, s, _ in segs if S.SHOTS[m][0] == a and S.nth(m) == k)

    def put(buf, t, y, g=1.0):
        i = int(t * SR)
        if i < 0:
            y, i = y[-i:], 0
        buf[i:i + len(y)] += y[:max(0, len(buf) - i)] * g
    T = lambda d: np.arange(int(d * SR)) / SR

    def filt(y, lo, hi):
        X, f = np.fft.rfft(y), np.fft.rfftfreq(len(y), 1 / SR)
        return np.fft.irfft(X * (1 / (1 + (lo / np.maximum(f, 1)) ** 4)) * (1 / (1 + (f / hi) ** 4)), len(y))
    noise = lambda d, lo, hi: (lambda y: y / (np.abs(y).max() + 1e-9))(filt(RNG.standard_normal(int(d * SR)), lo, hi))

    q = T(.28)
    kick = np.sin(2 * np.pi * (48 * q + 9.0 * (1 - np.exp(-q * 32)))) * np.exp(-q * 13)
    hat = noise(.05, 7000, 15000) * np.exp(-T(.05) * 90)
    clap = noise(.16, 900, 5200) * (np.exp(-T(.16) * 34) + .5 * np.exp(-np.abs(T(.16) - .012) * 300))

    def pluck(f, d=.42):
        q = T(d)
        return (np.sin(2 * np.pi * f * q + 1.7 * np.exp(-q * 22) * np.sin(2 * np.pi * f * 2 * q)) + .35 * np.sin(2 * np.pi * f * 3.01 * q) * np.exp(-q * 18)) * np.exp(-q * 8.5) * np.minimum(1, q / .003)

    def bass(f, d=.22):
        q = T(d)
        y = sum(np.sin(2 * np.pi * f * h * q) / h * np.exp(-q * 3 * h) for h in (1, 2, 3, 4))
        return y * np.minimum(1, q / .004) * np.minimum(1, (d - q) / .03)

    def whoosh(d=.45, up=True, lo=300, hi=5200):
        m = int(d * SR)
        y, w = np.zeros(m), int(.05 * SR)
        src = RNG.standard_normal(m + w)
        for k in range(0, m, w // 2):
            x = k / m
            c = lo * (hi / lo) ** (x if up else 1 - x)
            seg = filt(src[k:k + w], c * .7, c * 1.5) * np.hanning(w)
            y[k:k + w] += seg[:max(0, min(w, m - k))]
        q = np.linspace(0, 1, m)
        env = np.sin(np.pi * q ** (1.9 if up else .55)) ** 1.5
        return y / (np.abs(y).max() + 1e-9) * env

    def riser(d, f0=220, f1=880):
        q = T(d)
        x = q / d
        ph = 2 * np.pi * np.cumsum(f0 * (f1 / f0) ** (x ** 1.5)) / SR
        return (.5 * np.sin(ph) + .25 * np.sin(2.01 * ph) + .6 * noise(d, 1500, 9000)) * x ** 2.2

    def bell(f, d=1.8):
        q = T(d)
        return sum(a * np.sin(2 * np.pi * f * r * q) * np.exp(-q * k) for r, a, k in ((1, 1, 2.6), (2.0, .6, 3.8), (2.76, .4, 6), (5.4, .2, 11))) * np.minimum(1, q / .002)

    def boom(d=.9):
        q = T(d)
        return np.sin(2 * np.pi * (38 * q + 7 * (1 - np.exp(-q * 14)))) * np.exp(-q * 4.6) + .25 * noise(d, 60, 900) * np.exp(-q * 16)
    tick = lambda f: sum(a * np.sin(2 * np.pi * r * f * T(.06)) * np.exp(-T(.06) * k) for r, a, k in ((1, 1, 85), (1.63, .6, 130)))
    blip = lambda f: np.sin(2 * np.pi * f * T(.07)) * np.exp(-T(.07) * 45)
    pop = lambda f=420: np.sin(2 * np.pi * np.cumsum(f * (1 + 1.1 * np.exp(-T(.09) * 60))) / SR) * np.exp(-T(.09) * 38)

    def paper(d=.16, lo=1800):                                    # a print sliding or landing
        q = T(d)
        return noise(d, lo, 9000)[:len(q)] * np.exp(-q * 22) * np.minimum(1, q / .006) + .5 * np.sin(2 * np.pi * 130 * q) * np.exp(-q * 45)

    def thud(d=.16):                                              # leather ball landing in a metal pan
        q = T(d)
        return np.sin(2 * np.pi * 150 * q) * np.exp(-q * 30) + .5 * noise(d, 300, 2500)[:len(q)] * np.exp(-q * 45)

    def pad(fs, d):
        q = T(d)
        return sum(np.sin(2 * np.pi * f * q + .6 * np.sin(2 * np.pi * .21 * q + f)) + .4 * np.sin(2 * np.pi * f * 1.004 * q) for f in fs) * np.minimum(1, q / .5) * np.minimum(1, (d - q) / .5) / len(fs)

    who = lambda t: next((a for a, (s, e) in act.items() if s - 1e-6 <= t < e - 1e-6), j["acts"][-1])

    def groove(levels, chords=((87.31, (349.23, 440, 523.25)), (130.81, (329.63, 392, 523.25)), (146.83, (349.23, 440, 587.33)), (116.54, (349.23, 466.16, 587.33))), mute=()):
        """Warm beat on the fixed 120 BPM grid. levels: act -> (kick, hat, pluck, bass); mute: (from, to) spans."""
        for b in range(int(j["total"] / .25)):
            t = b * .25
            root, tri = chords[int(t // 2) % 4]
            k, h, p, bs = levels(t, who(t)) if callable(levels) else levels.get(who(t), (0, 0, 0, 0))
            if t >= j["total"] - .5 or any(a <= t < z for a, z in mute):
                continue
            if k and b % 2 == 0:
                put(mus, t, kick, .58 * k)
            if h:
                put(mus, t, hat, .12 if b % 2 else .06)
                if k and b % 4 == 2:
                    put(mus, t, clap, .18)
            if bs:
                put(mus, t, bass(root / 2 if b % 8 not in (3, 6) else root / 2 * (1.5 if b % 8 == 6 else 2)), .22 * bs)
            if p:
                put(mus, t, pluck(tri[(0, 2, 1, 2, 0, 1, 2, 1)[b % 8]] * (2 if b % 16 in (5, 13) else 1)), .10 * p)

    def cuts():
        for c, name in [(s, S.SHOTS[k][13]) for k, s, _ in segs][1:]:
            put(fx, c - .20, whoosh(.42), .18 if name in ("snap", "land") else .11)

    def countdown(a, zero, secs):
        """Heartbeat from a to zero, ticks for the last secs seconds, a soft buzz at zero."""
        b = a
        while b < zero - .01:
            put(mus, b, kick, .34 if b < zero - secs else .5)
            put(mus, b, bass(55, .4), .26)
            b += .5
        for k in range(secs):
            put(fx, zero - secs + k, tick(1900), .42)
            put(fx, zero - secs + .5 + k, tick(1350), .24)
        put(fx, zero - 2, riser(2.0, 180, 720), .10)
        put(fx, zero, bell(311, .7) + bell(329.6, .7), .13)

    def payoff(t, g=1.0):
        put(fx, t - .9, riser(.9, 260, 1560), .15 * g)
        put(fx, t, boom(1.0), .80 * g)
        for k, f in enumerate((523.25, 659.25, 783.99, 1046.5)):
            put(fx, t + k * .07, bell(f), .10 * g)
    return SimpleNamespace(**{k: v for k, v in locals().items() if k not in ("st",)})


def save(x, out, mus=.30, fx=.72):
    y = (x.mus * mus + x.fx * fx)[:x.n]
    y = np.tanh(y * 1.15) / 1.15
    w = wave.open(out, "wb")
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(y, -1, 1) * 32767 * .9).astype("<i2").tobytes())
    w.close()
