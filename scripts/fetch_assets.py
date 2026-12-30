"""Download free CC0 assets for the realistic look (runs on the GitHub runner).

- Poly Haven HDRIs and PBR textures through its public API (CC0, no account).
- MakeHuman MPFB2 data files (CC0 assets) from GitHub.
Writes assets/manifest.json mapping a role to local files.
"""
import io
import json
import os
import sys
import urllib.request
import zipfile

OUT = sys.argv[1] if len(sys.argv) > 1 else "assets"
UA = {"User-Agent": "genai-reels-bot asset fetch"}
os.makedirs(OUT, exist_ok=True)


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()


def jget(url):
    return json.loads(get(url))


# role -> candidate Poly Haven ids, first that exists wins; then a category fallback
HDRI = {
    "dawn": (["spruit_sunrise", "kloofendal_misty_morning_puresky", "misty_farm_road", "sunflowers_puresky"], "sunrise-sunset"),
    "dusk": (["kiara_1_dawn", "evening_road_01_puresky", "venice_sunset"], "sunrise-sunset"),
    "forest": (["forest_slope", "kiara_5_noon", "dikhololo_night"], "nature"),
    "indoor": (["empty_warehouse_01", "old_hall", "small_cathedral_02"], "indoor"),
    "night": (["moonless_golf", "satara_night", "dikhololo_night"], "night"),
}
TEX = {
    "ground_dirt": (["dry_ground_rocks", "brown_mud_leaves_01", "aerial_ground_rock", "dirt_floor"], "terrain"),
    "forest_floor": (["forest_floor", "forest_leaves_02", "brown_mud_leaves_01"], "terrain"),
    "marble": (["marble_01", "white_marble_03", "marble_tiles"], "floor"),
    "sandstone": (["castle_brick_07", "sandstone_blocks_08", "rock_wall_08", "stone_wall"], "brick"),
    "wood": (["wood_planks", "brown_planks_03", "wood_table_001"], "wood"),
    "bark": (["bark_willow_02", "bark_brown_02", "pine_bark"], "natural"),
    "sand": (["coast_sand_01", "aerial_beach_01", "sand_01"], "terrain"),
}
MAPS = {"diff": ["Diffuse", "diff_png"], "nor": ["nor_gl"], "rough": ["Rough", "rough"], "arm": ["arm"], "disp": ["Displacement", "disp"]}


def pick(ids, cat, kind):
    for i in ids:
        try:
            return i, jget(f"https://api.polyhaven.com/files/{i}")
        except Exception:
            pass
    assets = jget(f"https://api.polyhaven.com/assets?t={kind}&c={cat}")
    i = sorted(assets, key=lambda k: -assets[k].get("download_count", 0))[0]
    return i, jget(f"https://api.polyhaven.com/files/{i}")


def save(url, name):
    path = os.path.join(OUT, name)
    if not os.path.exists(path):
        open(path, "wb").write(get(url))
    return path


man = {"hdri": {}, "tex": {}}
for role, (ids, cat) in HDRI.items():
    try:
        i, f = pick(ids, cat, "hdris")
        url = f["hdri"]["2k"]["hdr"]["url"]
        man["hdri"][role] = save(url, f"{role}_{i}.hdr")
        print("hdri", role, i)
    except Exception as e:
        print("hdri fail", role, e)
for role, (ids, cat) in TEX.items():
    try:
        i, f = pick(ids, cat, "textures")
        maps = {}
        for k, keys in MAPS.items():
            for key in keys:
                if key in f and "1k" in f[key]:
                    d = f[key]["1k"]
                    d = d.get("jpg") or d.get("png")
                    maps[k] = save(d["url"], f"{role}_{k}{os.path.splitext(d['url'])[1]}")
                    break
        man["tex"][role] = maps
        print("tex", role, i, list(maps))
    except Exception as e:
        print("tex fail", role, e)

# MakeHuman MPFB2 CC0 data (only the data folder is kept; its code is never run)
mh = os.path.join(OUT, "mpfb")
if not os.path.isdir(mh):
    z = zipfile.ZipFile(io.BytesIO(get("https://codeload.github.com/makehumancommunity/mpfb2/zip/refs/heads/master")))
    pre = "mpfb2-master/src/mpfb/data/"
    want = ("3dobjs/base.obj", "targets/macrodetails/", "rigs/standard/")
    for n in z.namelist():
        if n.startswith(pre) and n[len(pre):].startswith(want) and not n.endswith("/"):
            dst = os.path.join(mh, n[len(pre):])
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            open(dst, "wb").write(z.read(n))
man["mpfb"] = mh
json.dump(man, open(os.path.join(OUT, "manifest.json"), "w"), indent=1)
print(json.dumps(man, indent=1))
