#!/usr/bin/env python3
"""Cuts frames out of a text-free master for a new finish, with no 3D: recut.py STORY OLDPLAN MASTER.mp4 OUTDIR
Each shot takes its pictures from the old cut (story key "recut": {"act:n": {"from": [a, b] seconds in the master, "zoom": z or [z0, z1], "dy": pixels of 1920 the picture moves down}}),
anything not listed stays as it was."""
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image


def reel_zoom(r, i, t):
    z = r.get("zoom", 1)
    return z[0] + (z[1] - z[0]) * (t - i["start"]) / (i["end"] - i["start"]) if isinstance(z, list) else z


def source(r, i, t):
    """Second of the master that shows at second t of the cut. "from": [a, b] over the shot; "steps": [[start, a, b], ..] hard cuts inside it."""
    if "steps" in r:
        k = max((q for q, s in enumerate(r["steps"]) if t >= s[0] - 1e-6), default=0)
        s0, a, b = r["steps"][k]
        e0 = r["steps"][k + 1][0] if k + 1 < len(r["steps"]) else i["end"]
        return a + (b - a) * max(0, t - s0) / max(.01, e0 - s0)
    if "from" in r:
        a, b = r["from"]
        return a + (b - a) * (t - i["start"]) / (i["end"] - i["start"])
    return t


def main(story, plan, master, out):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    spec, job = json.load(open(story)), json.load(open(os.path.join(plan, "job.json")))
    if spec["scene"]["world"] == "photo":
        import photo_shots  # noqa: F401
    else:
        import reel_core
        reel_core.load(spec["scene"]["world"])
    import gift_shots as S
    fps, n = job["fps"], int(job["total"] * job["fps"])
    W, H = job["size"]
    rc = spec.get("recut", {})
    need, last = {}, n - 1                                  # master frame -> pictures made from it and the next one
    for f in range(n):
        t = f / fps
        i = S.shot_of(t, job)
        r = rc.get(f"{i['act']}:{S.nth(i['k'])}", {})
        x = source(r, i, t) * fps if "from" in r or "steps" in r else f
        x = min(max(x, 0), last)
        lo = int(x)
        need.setdefault(lo, []).append((f, x - lo, (reel_zoom(r, i, t), r.get("dy", 0) * H / 1920)))
    os.makedirs(out, exist_ok=True)

    def save(f, im, z):
        im = Image.fromarray(im)
        z, dy = z
        if z != 1:
            w, h = W / z, H / z
            im = im.resize((W, H), Image.LANCZOS, box=((W - w) / 2, (H - h) / 2 - dy / z, (W + w) / 2, (H + h) / 2 - dy / z))
        im.save(os.path.join(out, f"{f:05d}.png"), compress_level=1)
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", master, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    prev = None
    with ThreadPoolExecutor(3) as ex:
        jobs = []
        for q in range(n + 1):
            b = p.stdout.read(W * H * 3) if q < n else b""
            cur = np.frombuffer(b, np.uint8).reshape(H, W, 3) if len(b) == W * H * 3 else None
            for f, k, z in need.get(q - 1, []) if prev is not None else []:
                jobs.append(ex.submit(save, f, prev if k < .05 or cur is None else (prev * (1 - k) + cur * k).astype(np.uint8), z))
            while len(jobs) > 12:
                jobs.pop(0).result()
            if cur is None:
                break
            prev = cur
        [j.result() for j in jobs]
    have = len([1 for f in range(n) if os.path.exists(os.path.join(out, f"{f:05d}.png"))])
    print("pictures", have, "of", n)
    assert have == n
    json.dump({str(f): {} for f in range(n)}, open(os.path.join(out, "meta_0.json"), "w"))


if __name__ == "__main__":
    main(*sys.argv[1:5])
