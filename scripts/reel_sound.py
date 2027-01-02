#!/usr/bin/env python3
"""Music and effects of a reel: runs the sound() function of its module. usage: reel_sound.py plan/job.json OUT.wav"""
import json
import sys

import reel_core
import synth


def main(jobf, out):
    j = json.load(open(jobf))
    m = reel_core.load(j["world"])
    x = synth.kit(j)
    m.sound(j, x)
    synth.save(x, out, *getattr(m, "LEVELS", (.30, .72)))


if __name__ == "__main__":
    main(*sys.argv[1:3])
