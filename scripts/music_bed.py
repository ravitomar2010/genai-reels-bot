#!/usr/bin/env python3
"""Calm Indian devotional music bed, synthesized with numpy only (zero cost, no licences).

Usage:
    python scripts/music_bed.py OUT.wav DURATION_SECONDS [--hits t1,t2,...] [--flute t1,t2,...]

Layers: tanpura drone (Pa-Sa-Sa-Sa, C#, jawari buzz, plucked every 1.3 s, detuned stereo),
slow low pad, breathy bansuri phrases in raga Bhoopali (Sa Re Ga Pa Dha), temple ghanta hits,
light room reverb. A gentle low-pass keeps energy mostly below 1.5 kHz so the voiceover stays
clear. 44.1 kHz stereo 16-bit, exact length, fade in 0.6 s / out 1.5 s, peak -6 dBFS.
Deterministic (fixed seed).
"""
import argparse
import wave

import numpy as np

SR = 44100
SA = 138.59  # C#3 tonic
RNG = np.random.default_rng(108)


def env_adsr(n, a, r):
    e = np.ones(n)
    na, nr = max(1, int(a * SR)), max(1, int(r * SR))
    e[:na] = np.linspace(0, 1, na) ** 1.5
    e[-nr:] *= np.linspace(1, 0, nr) ** 1.5
    return e


def tanpura_pluck(f, length=5.5, detune=0.0):
    """One plucked tanpura string: rich harmonics whose upper partials bloom (jawari buzz)."""
    t = np.arange(int(length * SR)) / SR
    out = np.zeros_like(t)
    f = f + detune
    for k in range(1, 22):
        fk = f * k * (1 + 0.0004 * k)  # slight stiffness stretch
        if fk > 3000:
            break
        base = 1.0 / k ** 0.8
        tau = 4.0 / (1 + 0.12 * k)
        bloom = 1.0 if k < 4 else 0.35 + 1.4 * (1 - np.exp(-t / 0.25)) * np.exp(-t / 1.6)
        shimmer = 1 + 0.15 * np.sin(2 * np.pi * (0.7 + 0.11 * k) * t + k)
        out += base * np.exp(-t / tau) * bloom * shimmer * np.sin(2 * np.pi * fk * t + 0.3 * k)
    out *= 1 - np.exp(-t / 0.004)  # soft attack
    return out


def flute_phrase(start_idx, notes):
    """Bansuri phrase: list of (ratio, seconds). Sine + light harmonics, vibrato, meend, breath."""
    base = SA * 4  # C#5
    total = sum(d for _, d in notes)
    n = int(total * SR)
    f = np.concatenate([np.full(int(d * SR), base * r) for r, d in notes])
    f = np.pad(f, (0, n - len(f)), mode="edge")
    k = int(0.09 * SR)  # meend (glide) smoothing
    f = np.convolve(np.pad(f, (k, k), mode="edge"), np.ones(k) / k, mode="same")[k:k + n]
    t = np.arange(n) / SR
    vib = 1 + 0.006 * np.clip(t / 0.8, 0, 1) * np.sin(2 * np.pi * 5.2 * t)
    ph = 2 * np.cumsum(np.pi * f * vib / SR)
    tone = np.sin(ph) + 0.18 * np.sin(2 * ph) + 0.05 * np.sin(3 * ph)
    noise = RNG.standard_normal(n)
    spec = np.fft.rfft(noise)
    fr = np.fft.rfftfreq(n, 1 / SR)
    spec *= np.exp(-((fr - base * 1.3) / 450) ** 2)  # breath band around the tone
    breath = np.fft.irfft(spec, n)
    breath /= np.abs(breath).max() + 1e-9
    e = env_adsr(n, 0.25, 0.9)
    return start_idx, (tone * 0.8 + breath * 0.22 * (0.6 + 0.4 * np.abs(np.sin(ph / 7)))) * e


def ghanta(length=4.5):
    """Temple bell: inharmonic partials with long exponential decay and slow beating."""
    t = np.arange(int(length * SR)) / SR
    f0 = 392.0
    parts = [(0.5, 1.0, 3.2), (1.0, 0.8, 3.0), (1.183, 0.45, 2.4), (1.506, 0.35, 2.0),
             (2.0, 0.3, 1.6), (2.514, 0.16, 1.1), (2.662, 0.12, 0.9), (3.011, 0.08, 0.7)]
    out = np.zeros_like(t)
    for r, a, tau in parts:
        fr = f0 * r
        beat = 1 + 0.25 * np.sin(2 * np.pi * (0.6 + r * 0.4) * t)
        out += a * np.exp(-t / tau) * beat * np.sin(2 * np.pi * fr * t + r)
    strike = RNG.standard_normal(len(t)) * np.exp(-t / 0.006) * 0.3
    return (out + strike) * (1 - np.exp(-t / 0.002))


def add(buf, start, sig, gain=1.0):
    if start >= len(buf):
        return
    m = min(len(sig), len(buf) - start)
    buf[start:start + m] += gain * sig[:m]


def render(dur, hits, flutes):
    n = int(round(dur * SR))
    L, R = np.zeros(n), np.zeros(n)
    t = np.arange(n) / SR
    # --- tanpura: Pa(low) Sa Sa Sa(low), one pluck every 1.3 s, detuned L/R
    pattern = [SA * 0.75, SA, SA, SA * 0.5]
    cache = {}
    i, pos = 0, 0.0
    while pos < dur:
        fq = pattern[i % 4]
        if fq not in cache:
            cache[fq] = (tanpura_pluck(fq, detune=-0.12), tanpura_pluck(fq, detune=0.12))
        pl, pr = cache[fq]
        g = 0.55 * (0.92 + 0.08 * RNG.random())
        pan = 0.35 if i % 2 else -0.35
        s = int(pos * SR)
        add(L, s, pl, g * (1 - pan) / 1.35)
        add(R, s, pr, g * (1 + pan) / 1.35)
        i += 1
        pos += 1.3 + 0.03 * RNG.standard_normal()
    # --- low pad: Sa-Pa-Sa, slow swell
    swell = 0.55 + 0.45 * np.sin(2 * np.pi * t / 16.0 - np.pi / 2)
    for fq, a in [(SA * 0.5, 1.0), (SA * 0.75, 0.6), (SA, 0.5)]:
        for h, ha in [(1, 1.0), (2, 0.3), (3, 0.12)]:
            L += 0.10 * a * ha * swell * np.sin(2 * np.pi * fq * h * 0.9995 * t)
            R += 0.10 * a * ha * swell * np.sin(2 * np.pi * fq * h * 1.0005 * t + 0.7)
    # --- bansuri phrases (Bhoopali: Sa Re Ga Pa Dha)
    S, Re, Ga, Pa, Dha = 1.0, 9 / 8, 5 / 4, 3 / 2, 5 / 3
    phrases = [[(Ga, 0.5), (Pa, 0.6), (Dha, 0.7), (Pa, 0.5), (Ga, 0.9)],
               [(Pa, 0.5), (Ga, 0.5), (Re, 0.6), (S, 1.4)],
               [(Dha, 0.6), (Pa, 0.5), (Ga, 0.6), (Re, 0.4), (Ga, 0.9)]]
    for j, ft in enumerate(flutes):
        if 0 <= ft < dur:
            s, sig = flute_phrase(int(ft * SR), phrases[j % len(phrases)])
            add(L, s, sig, 0.30)
            add(R, s, sig, 0.24)
    # --- ghanta hits
    bell = ghanta()
    for ht in hits:
        if 0 <= ht < dur:
            add(L, int(ht * SR), bell, 0.42)
            add(R, int(ht * SR), bell, 0.38)
    # --- room reverb + low-pass in one FFT pass
    N = 1 << int(np.ceil(np.log2(n + 2 * SR)))
    ir_t = np.arange(int(1.8 * SR)) / SR
    fr = np.fft.rfftfreq(N, 1 / SR)
    lp = 1.0 / (1.0 + (fr / 1500.0) ** 4)
    out = []
    for ch in (L, R):
        ir = RNG.standard_normal(len(ir_t)) * np.exp(-ir_t / 0.45)
        ir /= np.sqrt(np.sum(ir ** 2))
        Y = np.fft.rfft(ch, N) * (1 + 0.35 * np.fft.rfft(ir, N)) * lp
        out.append(np.fft.irfft(Y, N)[:n])
    st = np.stack(out, axis=1)
    st -= st.mean(axis=0)
    fade = np.ones(n)
    fi, fo = int(0.6 * SR), int(1.5 * SR)
    fade[:fi] = np.linspace(0, 1, fi)
    fade[-fo:] = np.minimum(fade[-fo:], np.linspace(1, 0, fo))
    st *= fade[:, None]
    st *= 10 ** (-6 / 20) / (np.abs(st).max() + 1e-9)  # peak -6 dBFS
    return st


def parse_times(s):
    return [float(x) for x in s.split(",") if x.strip()] if s else []


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("duration", type=float)
    ap.add_argument("--hits", default=None, help="bell times, e.g. 0.1,56")
    ap.add_argument("--flute", default=None, help="flute phrase start times, e.g. 7.5,57.5")
    a = ap.parse_args()
    d = a.duration
    hits = parse_times(a.hits) if a.hits is not None else [0.1, d - 6]
    flutes = parse_times(a.flute) if a.flute is not None else [7.5, d - 4.5]
    st = render(d, hits, flutes)
    pcm = (np.clip(st, -1, 1) * 32767).astype("<i2")
    with wave.open(a.out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(f"wrote {a.out}: {len(pcm) / SR:.3f}s, hits={hits}, flute={flutes}")


if __name__ == "__main__":
    main()
