#!/usr/bin/env python3
"""Quiet background sound for the food reel, synthesized with numpy (zero cost, no licences):
room tone at home, a sizzling pan in the kitchen, rain and a small motor on the scooter,
a clock tick during the thinking pause and a soft bell on the answer.
usage: food_sound.py plan/job.json OUT.wav"""
import json
import sys
import wave

import numpy as np

SR = 44100


def main(jobf, out):
    from blender_shots import spans
    j = json.load(open(jobf))
    rng = np.random.default_rng(5)
    n = int(j["total"] * SR)
    t = np.arange(n) / SR

    def band(lo, hi, seed):
        r = np.random.default_rng(seed)
        x = np.fft.rfft(r.standard_normal(n))
        f = np.fft.rfftfreq(n, 1 / SR)
        x *= np.exp(-.5 * (np.log2(np.maximum(f, 1) / np.sqrt(lo * hi)) / (np.log2(hi / lo) / 2)) ** 2)
        y = np.fft.irfft(x, n)
        return y / (np.abs(y).max() + 1e-9)

    def gate(setname):
        g = np.zeros(n)
        for act, s, a, b in spans(j):
            if s == setname:
                g[int(a * SR):int(b * SR)] = 1
        k = int(.12 * SR)
        return np.convolve(g, np.ones(k) / k, "same")

    room = band(90, 400, 1) * .05
    siz = band(3000, 9000, 2) * .10 * (.7 + .3 * np.sin(t * 2.1) * np.sin(t * .7))
    pops = np.zeros(n)
    for x in rng.uniform(0, j["total"] - .1, int(j["total"] * 16)):
        i, L = int(x * SR), int(.006 * SR)
        pops[i:i + L] += rng.uniform(.03, .12) * rng.standard_normal(L) * np.exp(-np.linspace(0, 6, L))
    rain = band(900, 7000, 3) * .085 + band(200, 900, 4) * .035
    ph = 2 * np.pi * np.cumsum(62 + 3 * np.sin(t * .8)) / SR
    motor = (np.sin(ph) + .5 * np.sin(2 * ph) + .25 * np.sin(3.02 * ph)) * .024
    y = room * gate("table") + (siz + pops + room) * gate("kitchen") + (rain + motor) * gate("ride")
    # soft low chord under everything, very quiet
    for f0, a in ((110, .018), (164.8, .012), (220, .008)):
        y += a * np.sin(2 * np.pi * f0 * t + np.sin(t * .6)) * (.75 + .25 * np.sin(t * .5 + f0))

    def hit(at, freqs, dur, amp):
        i, L = int(at * SR), int(dur * SR)
        L = min(L, n - i)
        if L <= 0:
            return
        q = np.arange(L) / SR
        y[i:i + L] += amp * sum(np.sin(2 * np.pi * f * q) * np.exp(-q * d) for f, d in freqs)
    acts = {a: (s, e) for a, (s, e) in zip(j["acts"], j["tl"])}
    s, e = acts["think"]
    pause = j.get("pauses", {}).get("think", 1.6)
    for k in range(4):
        hit(e - pause + .1 + k * .45, ((1900 if k % 2 == 0 else 1500, 90), (3100, 140)), .08, .22)
    a0, a1 = acts["answer"]
    hit(a0 + (a1 - a0) * .80, ((1046.5, 4), (1568, 5), (2093, 7)), 1.4, .12)
    c0, c1 = acts["cta"]
    hit(c0 + (c1 - c0) * .36, ((880, 9), (1318, 11)), .6, .08)
    y[:int(.3 * SR)] *= np.linspace(0, 1, int(.3 * SR))
    y[-int(.8 * SR):] *= np.linspace(1, 0, int(.8 * SR))
    y = np.clip(y, -1, 1)
    w = wave.open(out, "wb")
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((y * 32767).astype("<i2").tobytes())
    w.close()


if __name__ == "__main__":
    main(*sys.argv[1:3])
