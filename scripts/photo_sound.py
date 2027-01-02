#!/usr/bin/env python3
"""Music and sound effects of the photo grouping reel, synthesized with numpy (zero cost, no licences).
120 beats a minute; every hit uses the same times as the pictures. usage: photo_sound.py plan/job.json OUT.wav"""
import json
import sys
import wave

import numpy as np

import photo_shots as S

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

    def scratch(a, b, g):
        y = noise(b - a, 2400, 8000)
        q = T(b - a)[:len(y)]
        put(fx, a, y * np.clip(np.abs(np.sin(q * 16 + 2 * np.sin(q * 5.1))) ** 1.4, .04, 1) * np.minimum(1, (b - a - q) / .04), g)

    def paper(d=.16, lo=1800):                                    # a print sliding or landing
        q = T(d)
        return noise(d, lo, 9000)[:len(q)] * np.exp(-q * 22) * np.minimum(1, q / .006) + .5 * np.sin(2 * np.pi * 130 * q) * np.exp(-q * 45)

    def pad(fs, d):
        q = T(d)
        return sum(np.sin(2 * np.pi * f * q + .6 * np.sin(2 * np.pi * .21 * q + f)) + .4 * np.sin(2 * np.pi * f * 1.004 * q) for f in fs) * np.minimum(1, q / .5) * np.minimum(1, (d - q) / .5) / len(fs)

    # ---- music, a warm groove on a fixed grid
    chords = [(87.31, (349.23, 440, 523.25)), (130.81, (329.63, 392, 523.25)), (146.83, (349.23, 440, 587.33)), (116.54, (349.23, 466.16, 587.33))]
    groove = {"flip": (1, 1, 1, .9), "map": (1, 1, 1, 1), "pile": (1, 1, 1, 1), "night": (0, 0, .8, .5), "loop": (0, 1, 1, .8)}
    who = lambda t: next((a for a, (s, e) in act.items() if s - 1e-6 <= t < e - 1e-6), "loop")
    pay = S.cue(j, "flip", 18, .9) - .05
    for b in range(int(j["total"] / .25)):
        t, a = b * .25, who(b * .25)
        root, tri = chords[int(t // 2) % 4]
        k, h, p, bs = groove.get(a, (0, 0, 0, 0))
        if a == "flip" and t < shot("flip", 1):
            k = h = p = 0
        if a == "flip" and shot("flip", 3) - .5 <= t < pay:
            k = h = p = bs = 0                                    # a breath before the payoff
        if a == "hook" and t >= shot("hook", 2):
            k, h, p, bs = 1, 1, 1, .8
        if t >= j["total"] - .5:
            k = h = p = bs = 0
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
    s, e = act["night"]
    put(mus, s, pad((174.61, 220, 261.63), e - s + .5), .16)
    put(mus, 0, pad((174.61, 261.63, 349.23), shot("hook", 2) + .2), .14)
    # ---- effects, locked to the edit
    put(fx, 0, boom(), .70)
    for c, name in [(s, S.SHOTS[k][13]) for k, s, _ in segs][1:]:
        put(fx, c - .20, whoosh(.42), .18 if name in ("snap", "land") else .11)
    lock = at("hook", 8, .5)
    for k in range(4):                                            # focus hunting, then locked
        put(fx, lock - .36 + k * .09, tick(1500 + 120 * k), .20)
    put(fx, lock, blip(1318.5), .22)
    put(fx, lock + .08, blip(1760), .22)
    put(fx, shot("hook", 2) - .8, riser(.8), .09)
    put(fx, shot("hook", 2), boom(.6), .40)
    for k in range(6):                                            # one blip for every photo found
        put(fx, shot("hook", 2) + .30 + k * .16, blip(740 * 2 ** (k * 2 / 12)), .22)
    put(fx, at("hook", 13, .9) - .05, boom(.5), .42)
    s, e = act["test"]
    put(mus, s, pad((174.61, 220, 261.63), e - s + .4), .15)          # never quite silent under the question
    put(fx, 0, noise(.05, 1500, 9000) * np.hanning(int(.05 * SR)), .5)   # shutter on the first frame
    for k in range(4):
        put(fx, act["test"][0] + .15 + k * .12, pop(420 + 70 * k), .24)
    zero = act["test"][1]
    b = act["test"][0]
    while b < zero - .01:                                         # heartbeat under the question
        put(mus, b, kick, .34 if b < zero - 3 else .5)
        put(mus, b, bass(55, .4), .26)
        b += .5
    for k in range(3):
        put(fx, zero - 3 + k, tick(1900), .42)
        put(fx, zero - 2.5 + k, tick(1350), .24)
    put(fx, zero - 2, riser(2.0, 180, 720), .10)
    put(fx, zero, bell(311, .7) + bell(329.6, .7), .13)
    for k in range(25):                                           # measuring points
        put(fx, shot("flip", 0) + .45 + k * .03, tick(1100 + 45 * k), .09)
    f0 = at("flip", 4, .2) + .08
    for k in range(4):                                            # four prints turn over
        put(fx, f0 + k * .16, whoosh(.5, True, 600, 4200), .15)
        put(fx, f0 + k * .16 + .5, paper(), .30)
    put(fx, at("flip", 11, .6) - .05, pop(420), .28)
    put(fx, at("flip", 13, .68) - .05, pop(560), .28)
    put(fx, at("flip", 15, .75) - .05, bell(880, .9), .10)
    for k in (0, 1):
        put(fx, at("flip", 16, .8) + k * .12, whoosh(.5, True, 600, 4200), .15)
    put(fx, pay - .9, riser(.9, 260, 1560), .15)
    put(fx, pay, boom(1.0), .80)
    for k, f in enumerate((523.25, 659.25, 783.99, 1046.5)):      # the one big moment
        put(fx, pay + k * .07, bell(f), .10)
    m0 = at("map", 1, .1)
    for k in range(9):
        put(fx, m0 + k * .07 + .70, paper(.13, 2400), .22)
    put(fx, at("map", 4, .45) - .05, pop(420), .24)
    for k in range(3):
        put(fx, at("map", 7, .6) + k * .13, pop(300 - 30 * k), .24)
    put(fx, at("map", 10, .9) - .1, bass(82.4, .3) + bass(87.3, .3), .18)
    p0 = at("pile", 2, .2)
    for k in range(9):
        put(fx, p0 + k * .06 + .58, paper(.12, 2000), .28)
    put(fx, at("pile", 8, .75), bell(783.99, .9), .09)
    put(fx, at("night", 4, .3), pop(330), .22)
    for k in range(6):                                            # faces arrive on the phone
        put(fx, shot("night", 0) + .5 + k * .42, blip(880 * 2 ** (k * 2 / 12)), .08)
    put(fx, at("night", 13, .85), blip(988), .16)
    put(fx, at("night", 13, .85) + .09, blip(1318.5), .16)
    a, b = at("loop", 1, .05) + .1, at("loop", 7, .6) + .1
    for k in range(5):                                            # five letters typed
        put(fx, a + (b - a) * (k + 1) / 5.999, tick(2300), .30)
        put(fx, a + (b - a) * (k + 1) / 5.999, paper(.05, 3000), .12)
    put(fx, j["total"] - 1.0, riser(1.0, 220, 880), .13)          # pulls straight back into the first hit
    y = (mus * .30 + fx * .72)[:n]
    y = np.tanh(y * 1.15) / 1.15
    w = wave.open(out, "wb")
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(y, -1, 1) * 32767 * .9).astype("<i2").tobytes())
    w.close()


if __name__ == "__main__":
    main(*sys.argv[1:3])
