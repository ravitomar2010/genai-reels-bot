#!/usr/bin/env python3
"""Music and sound effects of the gift card reel, synthesized with numpy (zero cost, no licences).
120 beats a minute; every hit uses the same times as the pictures. usage: gift_sound.py plan/job.json OUT.wav"""
import json
import sys
import wave

import numpy as np

import gift_shots as S

SR = 44100
RNG = np.random.default_rng(7)


def main(jobf, out):
    j = json.load(open(jobf))
    n = int(j["total"] * SR)
    mus, fx = np.zeros(n + SR * 4), np.zeros(n + SR * 4)
    st = [a if k else 0.0 for k, (a, _) in enumerate(j["tl"])] + [j["total"]]
    act = {a: (st[k], st[k + 1]) for k, a in enumerate(j["acts"])}
    at = lambda a, w, q: S.cue(j, a, w, q)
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

    # ---- music, a small minor-key groove on a fixed grid
    chords = [(110.0, (440, 523.25, 659.25)), (87.31, (440, 523.25, 698.46)), (130.81, (392, 523.25, 659.25)), (98.0, (392, 493.88, 587.33))]
    groove = {"brute": (1, 1, 0, .8), "idea": (1, 1, 1, 1), "walk": (1, 1, 1, 1), "code": (1, 1, 1, 1), "loop": (1, 1, 1, .9)}
    who = lambda t: next((a for a, (s, e) in act.items() if s - 1e-6 <= t < e - 1e-6), "loop")
    pay, hush = shot("found", 3), shot("found", 2)
    for b in range(int(j["total"] / .25)):
        t, a = b * .25, who(b * .25)
        root, tri = chords[int(t // 2) % 4]
        k, h, p, bs = groove.get(a, (0, 0, 0, 0))
        if a == "found":
            k = h = p = bs = 1 if t >= pay - 1e-6 or t < hush - 1e-6 else 0         # the music holds its breath before the payoff
        if a == "timer":
            k, bs = (1 if b % 4 == 0 else 0), 0
        if a == "hook" and t >= shot("hook", 1):
            bs = .8
        if t >= j["total"] - .5:
            k = h = p = bs = 0
        if k and b % 2 == 0:
            put(mus, t, kick, .62 * k)
        if h:
            put(mus, t, hat, .13 if b % 2 else .07)
            if b % 4 == 2:
                put(mus, t, clap, .20)
        if bs:
            put(mus, t, bass(root / 2 if b % 8 not in (3, 6) else root / 2 * (1.5 if b % 8 == 6 else 2)), .24 * bs)
        if p:
            put(mus, t, pluck(tri[(0, 2, 1, 2, 0, 1, 2, 1)[b % 8]] * (2 if b % 16 in (5, 13) else 1)), .105)
    # ---- effects, locked to the edit
    put(fx, 0, boom(), .75)
    for c, name in [(s, S.SHOTS[k][13]) for k, s, _ in segs][1:]:
        put(fx, c - .20, whoosh(.42), .20 if name in ("snap", "land") else .12)
    put(fx, shot("hook", 1) - .9, riser(.9), .10)
    put(fx, shot("hook", 1), boom(.6), .40)
    for k in range(3):                                            # tags flick as the camera passes them
        for c, e in ((shot("timer", 0), shot("timer", 1)), (shot("timer", 1), shot("timer", 2))):
            put(fx, c + (e - c) * (.14 + .34 * k), pop(520 + 90 * k), .22)
    for k in range(6):                                            # the six prices tick in under the title
        put(fx, .25 + k * .09, pop(360 + 30 * k), .13)
    t0 = act["timer"][0] + 1.25
    for k in range(12):                                           # heartbeat under the count, never silent
        put(mus, act["timer"][0] + k * .5, kick, .34 if k % 2 == 0 else .2)
        put(mus, act["timer"][0] + k * .5, bass(55, .5), .30)
    for k in range(5):
        put(fx, t0 + k, tick(1900), .42)
        put(fx, t0 + k + .5, tick(1350), .24)
    put(fx, t0 + 2, riser(3.0, 180, 720), .10)
    put(fx, t0 + 5, bell(311, .9) + bell(329.6, .9), .16)
    a, b = shot("brute", 1) + .1, at("brute", 6, .42) + .25
    for k in range(15):                                           # one blip per pair, climbing
        x = 1 - (1 - (k + 1) / 15) ** (1 / 3)
        put(fx, a + (b - a) * x, blip(520 * 2 ** (k / 11)), .22)
    c0, c1 = shot("brute", 2), at("brute", 11, .9)
    t = c0
    while t < c1:                                                 # the number races upwards
        put(fx, t, blip(900 + 900 * (t - c0) / (c1 - c0)), .10)
        t += .055
    put(fx, c1, boom(.5), .38)
    for name, qs in (("idea", ((2, .22), (4, .34), (5, .42), (7, .58))), ("walk", ((0, .02), (1, .2))), ("found", ((0, .02), (1, .17)))):
        for k, q_ in enumerate(qs):
            put(fx, at(name, *q_), pop(380 + 70 * k), .20)
    put(fx, at("walk", 5, .5), bass(82.4, .3) + bass(87.3, .3), .22)

    def scratch(a, b, g):
        y = noise(b - a, 2400, 8000)
        q = T(b - a)[:len(y)]
        put(fx, a, y * np.clip(np.abs(np.sin(q * 16 + 2 * np.sin(q * 5.1))) ** 1.4, .04, 1) * np.minimum(1, (b - a - q) / .04), g)
    scratch(at("walk", 6, .68), at("walk", 7, .80) + .35, .20)
    for k in range(3):
        put(fx, at("walk", 7, .7) - .25 + k * .2, pop(300 + 40 * k), .24)
    scratch(at("found", 3, .40) + .25, at("found", 5, .58), .24)
    scratch(act["code"][0], act["code"][0] + (act["code"][1] - act["code"][0]) * .46, .10)
    put(fx, pay - 1.2, riser(1.2, 260, 1560), .17)
    put(fx, pay, boom(1.1), .85)
    put(fx, pay, whoosh(.9, False, 500, 9000), .22)
    for k, f in enumerate((523.25, 659.25, 783.99, 1046.5)):      # the one big moment
        put(fx, pay + k * .07, bell(f), .11)
    for k in range(7):
        put(fx, pay + .45 + k * .045, bell(2093 * 2 ** (k % 3 / 12), .5), .035)
    put(fx, at("code", 1, .14), pop(300), .26)
    put(fx, at("found", 5, .55), bell(1046.5, .5), .10)
    put(fx, shot("code", 1) + .02, whoosh(.5, True, 800, 7000), .15)
    put(fx, shot("code", 1) + .4, bell(880, .8), .10)
    put(fx, at("loop", 3, .3), pop(330), .24)
    put(fx, j["total"] - 1.0, riser(1.0, 220, 880), .13)          # pulls straight back into the first hit
    y = (mus * .30 + fx * .72)[:n]
    y = np.tanh(y * 1.15) / 1.15
    w = wave.open(out, "wb")
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(y, -1, 1) * 32767 * .9).astype("<i2").tobytes())
    w.close()


if __name__ == "__main__":
    main(*sys.argv[1:3])
