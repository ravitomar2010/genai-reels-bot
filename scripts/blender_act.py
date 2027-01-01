"""Which line of the script is on at time t (no Blender needed)."""


def act_at(t, acts, tl, total):
    for i in range(len(acts)):
        s = tl[i][0] if i else 0.0
        e = tl[i + 1][0] if i + 1 < len(acts) else total
        if t < e or i == len(acts) - 1:
            return acts[i], max(0.0, min(.99999, (t - s) / max(e - s, .01))), i, s, e
    raise ValueError(t)
