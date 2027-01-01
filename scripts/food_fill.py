#!/usr/bin/env python3
"""Fill the in-between frames of the slow shots (rendered at half rate) with optical flow.
usage: food_fill.py plan/job.json frames/"""
import json
import os
import sys

import cv2
import numpy as np


def half(a, b):
    g = [cv2.cvtColor(x, cv2.COLOR_BGR2GRAY) for x in (a, b)]
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    h, w = g[0].shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    out = []
    for p, q, im in ((g[0], g[1], a), (g[1], g[0], b)):
        fl = cv2.GaussianBlur(dis.calc(p, q, None), (0, 0), 3) * .5
        out.append(cv2.remap(im, xx - fl[..., 0], yy - fl[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32))
    return np.clip((out[0] + out[1]) / 2, 0, 255).astype(np.uint8)


def main(job, d):
    j = json.load(open(job))
    n = int(j["total"] * j["fps"])
    p = lambda f: os.path.join(d, f"{f:05d}.png")
    have = [os.path.exists(p(f)) for f in range(n)]
    made, bad = 0, []
    for f in range(n):
        if have[f]:
            continue
        if 0 < f < n - 1 and have[f - 1] and have[f + 1]:
            cv2.imwrite(p(f), half(cv2.imread(p(f - 1)), cv2.imread(p(f + 1))))
            made += 1
        else:
            bad.append(f)
    print(f"{n} frames, {sum(have)} rendered, {made} filled, missing {bad}")
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main(*sys.argv[1:3])
