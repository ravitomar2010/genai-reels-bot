"""Finds the module of a reel (reel_<world>.py) and makes its shot list the active one.
A module holds, in plain Python: SHOTS, graphics(g), sound(j, x), LABEL. Its sets and moving objects are in the module named by SCENES."""
import importlib

import gift_shots as S

CUR = [None]


def load(world):
    m = importlib.import_module("reel_" + world)
    if CUR[0] is not m:
        S.SHOTS[:] = m.SHOTS
        CUR[0] = m
    return m
