#!/usr/bin/env python3
"""Quiet background sound for the gift card reel, synthesized with numpy: shop room tone, pen on paper,
a clock tick in the pause and a soft bell when the pair is found. usage: gift_sound.py plan/job.json OUT.wav"""
import json
import sys
import wave

import numpy as np

SR = 44100


def main(jobf, out):
    j = json.load(open(jobf))
    n = int(j["total"] * SR)
    t = np.arange(n) / SR

    def band(lo, hi, seed):
        x = np.fft.rfft(np.random.default_rng(seed).standard_normal(n))
        f = np.fft.rfftfreq(n, 1 / SR)
        x *= np.exp(-.5 * (np.log2(np.maximum(f, 1) / np.sqrt(lo * hi)) / (np.log2(hi / lo) / 2)) ** 2)
        y = np.fft.irfft(x, n)
        return y / (np.abs(y).max() + 1e-9)

    y = band(90, 420, 1) * .05 + band(500, 1600, 2) * .012
    for f0, a in ((130.8, .018), (196.0, .012), (261.6, .008)):
        y += a * np.sin(2 * np.pi * f0 * t + np.sin(t * .6)) * (.75 + .25 * np.sin(t * .5 + f0))
    s0 = [a if k else 0.0 for k, (a, _) in enumerate(j["tl"])]
    act = {a: (s0[k], s0[k + 1] if k + 1 < len(s0) else j["total"]) for k, a in enumerate(j["acts"])}
    at = lambda a, p: act[a][0] + (act[a][1] - act[a][0]) * p
    pen = band(2200, 7500, 3)

    def scratch(a, b, amp=.16):
        i, k = int(a * SR), int(b * SR)
        q = np.arange(k - i) / SR
        env = np.clip(np.abs(np.sin(q * 15 + np.sin(q * 5.3) * 2)) ** 1.5, .05, 1) * np.minimum(1, np.minimum(q, q[-1] - q) / .05)
        y[i:k] += pen[i:k] * env * amp

    def hit(a, freqs, dur, amp):
        i = int(a * SR)
        L = min(int(dur * SR), n - i)
        q = np.arange(L) / SR
        y[i:i + L] += amp * sum(np.sin(2 * np.pi * f * q) * np.exp(-q * d) for f, d in freqs)
    scratch(at("walk", .70), at("walk", .86))
    scratch(at("found", .40), at("found", .54))
    scratch(at("code", .05), at("code", .80), .09)
    for k in range(4):
        hit(act["think"][1] - 1.6 + .1 + k * .38, ((1900 if k % 2 == 0 else 1500, 90), (3100, 140)), .08, .22)
    hit(at("found", .53), ((1046.5, 4), (1568, 5), (2093, 7)), 1.4, .12)
    y[:int(.3 * SR)] *= np.linspace(0, 1, int(.3 * SR))
    y[-int(.8 * SR):] *= np.linspace(1, 0, int(.8 * SR))
    w = wave.open(out, "wb")
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
    w.close()


if __name__ == "__main__":
    main(*sys.argv[1:3])
