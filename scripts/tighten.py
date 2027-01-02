#!/usr/bin/env python3
"""Takes the dead air out of the voice before anything is rendered: long pauses between words become short,
in steps of an eighth of a second so cuts stay on the beat. usage: tighten.py story.json PLANDIR
Story key "keep_gap": {"line:word": seconds} keeps a longer pause after that word."""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

SR, STEP, SHORT = 44100, .125, .20


def main(story, plan):
    spec, plan = json.loads(Path(story).read_text(encoding="utf-8")), Path(plan)
    job, words = json.loads((plan / "job.json").read_text()), json.loads((plan / "words.json").read_text())
    keep, cuts = spec.get("keep_gap", {}), []
    for i, l in enumerate(words):
        for k, (a, b) in enumerate(zip(l, l[1:])):
            end, gap = a[0] + a[1], b[0] - a[0] - a[1]
            n = int((gap - keep.get(f"{i}:{k}", SHORT)) / STEP)
            if n > 0:
                mid = (end + b[0]) / 2 + .02
                cuts.append([round(mid - n * STEP / 2, 4), round(mid + n * STEP / 2, 4)])
    T = lambda t: round(t - sum(min(b, t) - a for a, b in cuts if t > a), 4)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(plan / "voice.m4a"), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    v = np.frombuffer(raw, "<f4").copy()
    v = np.pad(v, (0, max(0, int(job["total"] * SR) - len(v))))
    for a, b in cuts:
        pk = abs(v[int(a * SR):int(b * SR)]).max()
        print(f"pause {a:.3f}-{b:.3f} out, loudest sample {pk:.4f}")
        assert pk < .03, "a pause holds sound"
    keepm = np.ones(len(v), bool)
    for a, b in cuts:
        keepm[int(round(a * SR)):int(round(b * SR))] = False
    total = T(job["total"])
    v = v[keepm][:int(round(total * SR))]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "aac", "-b:a", "192k", str(plan / "voice.m4a")], input=v.astype("<f4").tobytes(), check=True)
    for l in words:
        for w in l:
            w[0] = T(w[0])
    job["tl"] = [[T(a), T(b)] for a, b in job["tl"]]
    job["total"] = total
    job["cue"] = {a: [T(t) for t in c] for a, c in (job.get("cue") or {}).items()}
    (plan / "words.json").write_text(json.dumps(words, ensure_ascii=False))
    (plan / "job.json").write_text(json.dumps(job))
    gap = float(os.environ.get("STORY_GAP", "0.25"))
    st = [0.0] + [a for a, _ in job["tl"][1:]] + [total]
    (plan / "durations.json").write_text(json.dumps([round(b - a - gap, 4) for a, b in zip(st, st[1:])]))
    print(f"{total:.2f} s")


if __name__ == "__main__":
    main(*sys.argv[1:3])
