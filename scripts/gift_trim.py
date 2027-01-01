#!/usr/bin/env python3
"""Second editing pass on rendered footage: trims the tail of shots where nobody speaks, and moves a spoken
phrase, without new 3D frames. usage: gift_trim.py stories/x.json plan frames OUTPLAN OUTFRAMES
Story key "trim": [[from, to], ...] in seconds of the rendered footage; "move": [[line, first spoken word, seconds]]."""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

import gift_shots as S

SR = 44100


def source(t, cuts):
    """Time in the rendered footage for time t of the trimmed reel."""
    for a, b in cuts:
        if t >= a - 1e-6:
            t += b - a
    return t


def target(t, cuts):
    return t - sum(min(b, t) - a for a, b in cuts if t > a)


def retime(job, spec):
    """The same job on the trimmed clock; keeps the original for camera positions."""
    cuts = sorted(map(list, spec.get("trim", [])))
    src = json.loads(json.dumps(job))
    src.pop("_segs", None)
    T = lambda t: round(target(t, cuts), 4)
    out = dict(src, total=T(src["total"]), tl=[[T(a), T(b)] for a, b in src["tl"]], cuts=cuts, src=src)
    out["_segs"] = [[k, T(a), T(b)] for k, a, b in S.segments(dict(src))]
    cue = json.loads(json.dumps(src.get("cue") or {}))
    for line, word, d in spec.get("move", []):
        act, n, q = src["acts"][line], 0, 0
        for q, (_, k) in enumerate(spec["lines"][line]["words"]):
            if n >= word:
                cue[act][q] += d
            n += k
    out["cue"] = {a: [T(t) for t in v] for a, v in cue.items()}
    return out


def main(story, plan, frames, oplan, oframes):
    spec = json.loads(Path(story).read_text(encoding="utf-8"))
    plan, oplan = Path(plan), Path(oplan)
    oplan.mkdir(parents=True, exist_ok=True)
    job = json.loads((plan / "job.json").read_text())
    new = retime(job, spec)
    cuts, fps = new["cuts"], job["fps"]
    words = json.loads((plan / "words.json").read_text())
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(plan / "voice.m4a"), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    v = np.frombuffer(raw, "<f4").copy()
    v = np.pad(v, (0, max(0, int(job["total"] * SR) - len(v))))
    for line, word, d in spec.get("move", []):
        a, b = words[line][word][0] - .04, words[line][-1][0] + words[line][-1][1] + .12
        i, k, m = int(a * SR), int(b * SR), int(d * SR)
        seg = v[i:k].copy()
        v[i:k] = 0
        v[i + m:k + m] += seg
        for w in words[line][word:]:
            w[0] += d
    for a, b in cuts:
        print(f"trim {a:.3f}-{b:.3f}: loudest sample {abs(v[int(a * SR):int(b * SR)]).max():.4f}")
    keep = np.ones(len(v), bool)
    for a, b in cuts:
        keep[int(round(a * SR)):int(round(b * SR))] = False
    v = v[keep][:int(round(new["total"] * SR))]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "aac", "-b:a", "192k", str(oplan / "voice.m4a")], input=v.astype("<f4").tobytes(), check=True)
    for l in words:
        for w in l:
            w[0] = target(w[0], cuts)
    (oplan / "words.json").write_text(json.dumps(words, ensure_ascii=False))
    (oplan / "job.json").write_text(json.dumps(new))
    gap = float(os.environ.get("STORY_GAP", "0.25"))
    st = [0.0] + [a for a, _ in new["tl"][1:]] + [new["total"]]
    (oplan / "durations.json").write_text(json.dumps([round(b - a - gap, 4) for a, b in zip(st, st[1:])]))
    if frames != "-":
        frames, of = Path(frames).resolve(), Path(oframes)
        of.mkdir(parents=True, exist_ok=True)
        n = int(round(new["total"] * fps))
        for f in range(n):
            p = of / f"{f:05d}.png"
            if p.is_symlink() or p.exists():
                p.unlink()
            p.symlink_to(frames / f"{int(round(source(f / fps, cuts) * fps)):05d}.png")
        (of / "meta_0.json").write_text("{}")
        print(f"{new['total']:.2f} s, {n} frames")


if __name__ == "__main__":
    main(*sys.argv[1:6])
