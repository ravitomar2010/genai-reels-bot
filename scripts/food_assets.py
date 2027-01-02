"""Fetch the free CC0 Poly Haven assets for the food delivery reel (runs on the GitHub runner).
usage: food_assets.py OUTDIR  -> OUTDIR/manifest.json"""
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

OUT = os.path.abspath(sys.argv[1])
UA = {"User-Agent": "genai-reels-bot asset fetch"}
HDRI = {"home": "warm_restaurant_night", "kitchen": "warm_restaurant", "street": "evening_road_01_puresky",
        **({k: k for k in os.environ["TRY_HDRI"].split()} if os.environ.get("TRY_HDRI") else {})}
HDRI_RES = "2k" if os.environ.get("TRY_HDRI") else "4k"
TEX = {"table": "wood_table_worn", "tiles": "long_white_tiles", "asphalt": "asphalt_02", "shutter": "painted_metal_shutter",
       "plaster": "worn_plaster_wall", "leather": "fabric_leather_02", "linen": "rough_linen", "steel": "metal_plate_02",
       "pavement": "concrete_pavers_03"}
MODELS = ["brass_pan_01", "wooden_cutting_board", "yellow_onion", "food_lime_01", "food_ginger_01", "fish_knife",
          "pot_enamel_01", "steel_frame_shelves_01", "potted_plant_04", "dining_chair_02", "brass_diya_lantern",
          "street_lamp_01", "modular_electricity_poles", "covered_car", "wall_clock", "wooden_bowl_02",
          "electric_stove", "brass_pot_02", "hanging_industrial_lamp",
          "exterior_aircon_unit", "plastic_monobloc_chair_01", "plastic_crate_02", "tree_small_02"]
if os.environ.get("TRY_HDRI"):
    MODELS = ["brass_diya_lantern", "potted_plant_04", "brass_pot_02"]
if os.environ.get("ASSET_STORY"):           # another reel: its story file lists its own assets
    _a = json.load(open(os.environ["ASSET_STORY"], encoding="utf-8"))["assets"]
    HDRI, TEX, MODELS = _a["hdri"], _a["tex"], _a["models"]
MAPS = {"diff": ["Diffuse", "diff_png"], "nor": ["nor_gl"], "rough": ["Rough"], "disp": ["Displacement"], "metal": ["Metal"]}


def get(url):
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except Exception as e:
            err = e
    raise err


def save(url, rel):
    p = os.path.join(OUT, rel)
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(get(url))
    return p


def files(i):
    return json.loads(get(f"https://api.polyhaven.com/files/{i}"))


man = {"hdri": {}, "tex": {}, "model": {}}


def hdri(kv):
    man["hdri"][kv[0]] = save(files(kv[1])["hdri"]["2k" if kv[0].startswith("pano") else HDRI_RES]["hdr"]["url"], f"hdri/{kv[1]}.hdr")


def tex(kv):
    f, m = files(kv[1]), {}
    for k, keys in MAPS.items():
        for key in keys:
            if key in f and "2k" in f[key]:
                d = f[key]["2k"]
                d = d.get("jpg") or d.get("png")
                m[k] = save(d["url"], f"tex/{kv[1]}_{k}{os.path.splitext(d['url'])[1]}")
                break
    man["tex"][kv[0]] = m


def model(i):
    d = files(i)["blend"]["1k"]["blend"]
    p = save(d["url"], f"model/{i}/{i}.blend")
    for rel, inc in d.get("include", {}).items():
        save(inc["url"], f"model/{i}/{rel}")
    man["model"][i] = p


def safe(fn):
    def run(x):
        try:
            fn(x)
        except Exception as e:
            print("FAIL", x, repr(e)[:200])
    return run


with ThreadPoolExecutor(8) as ex:
    list(ex.map(safe(hdri), HDRI.items()))
    list(ex.map(safe(tex), TEX.items()))
    list(ex.map(safe(model), MODELS))
json.dump(man, open(os.path.join(OUT, "manifest.json"), "w"), indent=1)
print({k: sorted(v) for k, v in man.items()})
