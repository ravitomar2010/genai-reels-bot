"""Shot list timing for the food reel without needing Blender: (act, set, start, end)."""
SPLIT = {"sum": ((0, .34, "kitchen"), (.34, 1, "table"))}
SETS = {"table": "table", "think": "table", "kitchen": "kitchen", "answer": "table", "ride": "ride", "traffic": "ride", "busy": "kitchen", "cta": "table"}


def spans(job):
    acts, tl, out = job["acts"], job["tl"], []
    for i, a in enumerate(acts):
        s = tl[i][0] if i else 0.0
        e = tl[i + 1][0] if i + 1 < len(acts) else job["total"]
        for p, q, st in SPLIT.get(a, ((0, 1, SETS.get(a)),)):
            out.append((a, st, s + (e - s) * p, s + (e - s) * q))
    return out
