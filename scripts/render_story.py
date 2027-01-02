"""Story-short test style: an everyday Indian moment, explained in Hinglish.

Layout: dark grid card, small kicker, two-line hook (white + yellow), one
optional storybook scene image, then a flow diagram that builds line by line,
and captions that highlight each word. Narration is one clip per line, so
every caption lasts exactly as long as its line is spoken.

Preview only: this script renders a file and posts nothing.

Usage:
    python3 scripts/render_story.py stories/fraud_sms.json generated/story_fraud_sms.mp4
    python3 scripts/render_story.py SPEC OUT --silent      # no voice, timing from word counts
"""

import asyncio
import json
import os
import subprocess
import sys
import tempfile
import math
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))

W, H = 1080, 1920
FPS = int(os.environ.get("STORY_FPS", "24"))
GAP_S = float(os.environ.get("STORY_GAP", "0.25"))          # pause after each spoken line
TAIL_S = float(os.environ.get("STORY_TAIL", "1.0"))          # hold on the last frame
BG = (11, 18, 38); GRID = (16, 25, 50); PANEL = (20, 30, 58)
WHITE = (245, 247, 252); YEL = (255, 204, 51); CYAN = (94, 214, 255)
MUTED = (150, 165, 195); RED = (255, 92, 92); BRAND = (120, 135, 170)
COLORS = {"cyan": CYAN, "yel": YEL, "red": RED}
STORY_VOICE = os.environ.get("STORY_VOICE", "hi-IN-MadhurNeural")

REQUIRED = ("kicker", "hook", "sub", "tags", "lines", "nodes")
# 3D scenes rendered with Blender (bpy): world -> (script, acts it knows)
BLENDER_WORLDS = {
    "bulbs_qa": ("blender_bulbs.py", {"q_setup", "q_rule", "q_ask", "think", "s1_on", "s1off_s2on",
                                      "enter_lit", "touch_warm", "touch_cold", "cta"}),
    "konark": ("blender_konark.py", {"hook", "temple", "temple2", "wheel", "spokes", "sundial",
                                     "close", "cta"}),
    "krishna": ("blender_krishna.py", {"hook", "janm", "bachpan", "kansa", "jarasandh", "dwarka", "shantidoot",
                                       "inkaar", "gita", "gandhari", "samba", "musal", "prabhas", "bhalka",
                                       "nijdhaam", "cta"}),
    "food": ("blender_food.py", {"table", "sum", "think", "kitchen", "answer", "ride", "traffic", "busy", "cta"}),
    "gift": ("blender_gift.py", {"hook", "timer", "brute", "idea", "walk", "found", "code", "loop"}),
    "photo": ("blender_photo.py", {"hook", "test", "flip", "map", "pile", "night", "loop"}),
    "balls_q": ("blender_reel.py", {"hook", "rule", "brute", "hint", "think", "loop"}),
    "balls_a": ("blender_reel.py", {"hook", "split", "first", "second", "idea", "loop"}),
    "song": ("blender_reel.py", {"hook", "phone", "map", "stars", "match", "name", "loop"}),
    "tapri": ("blender_reel.py", {"hook", "hint", "reveal", "sun", "ai", "loop"}),
}
# Worlds drawn edge to edge (cinematic) with their own overlay module.
BLENDER_FULL = {"konark": "overlay_konark", "krishna": "overlay_krishna", "food": "overlay_food", "gift": "overlay_gift", "photo": "overlay_photo",
                "balls_q": "overlay_reel", "balls_a": "overlay_reel", "song": "overlay_reel", "tapri": "overlay_reel"}


def _font(candidates, size):
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


BOLD = ["/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf",
        "/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
MEDIUM = ["/usr/share/fonts/truetype/google-fonts/Poppins-Medium.ttf",
          "/usr/share/fonts/opentype/inter/InterDisplay-Medium.otf",
          "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
MONO = ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"]


def validate(spec):
    """Return a list of problems with a story spec (empty when it is fine)."""
    problems = [f"missing {k}" for k in REQUIRED if not spec.get(k)]
    if problems:
        return problems
    if len(spec["hook"]) != 2:
        problems.append("hook needs exactly 2 lines")
    for i, line in enumerate(spec["lines"]):
        if not line.get("text") or not line.get("say"):
            problems.append(f"line {i} needs text and say")
    for i, node in enumerate(spec["nodes"]):
        if not 0 <= node.get("at", -1) < len(spec["lines"]):
            problems.append(f"node {i} 'at' must point at a line")
        if node.get("color", "cyan") not in COLORS:
            problems.append(f"node {i} has an unknown color")
    sc = spec.get("scene") or {}
    if sc.get("type") == "game":
        from game_scene import validate_scene
        problems += validate_scene(sc, len(spec["lines"]))
    if sc.get("type") == "blender":
        world, acts = sc.get("world"), sc.get("acts")
        if world not in BLENDER_WORLDS:
            problems.append(f"scene.world must be one of {sorted(BLENDER_WORLDS)}")
        elif not isinstance(acts, list) or len(acts) != len(spec["lines"]):
            problems.append("scene.acts needs one act per line")
        elif set(acts) - BLENDER_WORLDS[world][1]:
            problems.append(f"unknown acts for {world}: {sorted(set(acts) - BLENDER_WORLDS[world][1])}")
    return problems


def estimate_durations(spec):
    return [len(l["text"].split()) / 2.5 + 0.2 + float(l.get("pause", 0)) for l in spec["lines"]]


def timeline(durations):
    """[(start, end)] per line, each followed by a short pause."""
    t, out = 0.0, []
    for d in durations:
        out.append((t, t + d))
        t += d + GAP_S
    return out, t + TAIL_S


# ── voice ────────────────────────────────────────────────────────────────

def clips_pause(spec, i):
    """Optional silent thinking pause after a line ("pause": seconds)."""
    return float(spec["lines"][i].get("pause", 0))


def make_voice(spec, workdir):
    """One clip per line (Sarvam when SARVAM_API_KEY is set, else edge-tts).
    Returns (clip paths, durations) or (None, None) when no voice could be made."""
    from voice import SARVAM_API_KEY, _sarvam_tts, get_audio_duration
    clips = [workdir / f"line{i}.mp3" for i in range(len(spec["lines"]))]
    todo = []
    for clip, line in zip(clips, spec["lines"]):
        if not (SARVAM_API_KEY and _sarvam_tts(line["say"], clip)):
            todo.append((clip, line["say"]))
    if todo:
        import edge_tts

        async def _one(sem, clip, text):
            # The voice service closes connections when hit with many requests
            # at once, so keep a few in flight and retry each line with backoff.
            async with sem:
                for attempt in range(7):
                    # after a few failures, drop the nukta dot (U+093C), which the
                    # voice service sometimes chokes on; the sound barely changes
                    say = text if attempt < 3 else text.replace("\u093c", "")
                    try:
                        rate = os.environ.get("STORY_RATE", "+6%")
                        if spec.get("edit") == "pro":          # also keep when every word is spoken
                            words, sound = [], b""
                            async for c in edge_tts.Communicate(say, STORY_VOICE, rate=rate, boundary="WordBoundary").stream():
                                if c["type"] == "audio":
                                    sound += c["data"]
                                elif c["type"] == "WordBoundary":
                                    words.append([c["offset"] / 1e7, c["duration"] / 1e7, c["text"]])
                            if not sound:
                                raise RuntimeError("no audio")
                            clip.write_bytes(sound)
                            clip.with_suffix(".words.json").write_text(json.dumps(words, ensure_ascii=False))
                        else:
                            await edge_tts.Communicate(say, STORY_VOICE, rate=rate).save(str(clip))
                        return
                    except Exception as e:
                        print(f"  voice retry {attempt + 1} for {clip.name}: {type(e).__name__}")
                        await asyncio.sleep(3 * (attempt + 1))

        async def _all():
            sem = asyncio.Semaphore(int(os.environ.get("STORY_VOICE_PARALLEL", "3")))
            await asyncio.gather(*[_one(sem, clip, text) for clip, text in todo])
        asyncio.run(_all())
    for clip in clips:
        _trim_silence(clip)
    durs = []
    for clip in clips:
        d = get_audio_duration(clip) if clip.exists() and clip.stat().st_size else None
        if d is None:
            print(f"  no voice for {clip.name}")
            return None, None
        durs.append(d + clips_pause(spec, len(durs)))
    return clips, durs


def _trim_silence(clip):
    """Cut leading and trailing silence so lines follow each other tightly."""
    if not (clip.exists() and clip.stat().st_size):
        return
    tmp = clip.with_suffix(".trim.mp3")
    edge = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05"
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(clip), "-af",
                        f"{edge},areverse,{edge},areverse", str(tmp)])
    if r.returncode == 0 and tmp.exists() and tmp.stat().st_size:
        tmp.replace(clip)


def join_voice(clips, durations, out):
    """Pad each clip to its slot (line + pause) and join them into one track."""
    cmd, parts = ["ffmpeg", "-y", "-loglevel", "error"], []
    for i, (clip, d) in enumerate(zip(clips, durations)):
        cmd += ["-i", str(clip)]
        slot = d + GAP_S
        parts.append(f"[{i}:a]aresample=44100,apad=whole_dur={slot:.3f},atrim=duration={slot:.3f}[a{i}]")
    parts.append("".join(f"[a{i}]" for i in range(len(clips))) + f"concat=n={len(clips)}:v=0:a=1,loudnorm[out]")
    cmd += ["-filter_complex", ";".join(parts), "-map", "[out]", "-ar", "44100", str(out)]
    subprocess.run(cmd, check=True)
    return out


# ── animation helpers ────────────────────────────────────────────────────

def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def back(t):
    """Ease out with a small overshoot, for things that pop in."""
    t = max(0.0, min(1.0, t))
    c = 1.9
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def mix(a, b, k):
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


NUM = re.compile(r"(?<![A-Za-z])\d+(?:\.\d+)?")


def count_up(text, k):
    """Replace the first number in text with its value scaled by k (0..1)."""
    m = NUM.search(text)
    if not m or k >= 1:
        return text
    raw = m.group(0)
    dec = len(raw.split(".")[1]) if "." in raw else 0
    val = float(raw) * k
    return text[:m.start()] + (f"{val:.{dec}f}" if dec else str(int(val))) + text[m.end():]


# ── scene (drawn in code, zero cost) ─────────────────────────────────────

def _phone(d, box):
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, radius=56, fill=(4, 7, 16), outline=(70, 86, 128), width=6)
    d.rounded_rectangle([x0 + 18, y0 + 18, x1 - 18, y1 - 18], radius=42, fill=(16, 24, 46))
    d.rounded_rectangle([(x0 + x1) / 2 - 60, y0 + 30, (x0 + x1) / 2 + 60, y0 + 50], radius=10, fill=(4, 7, 16))
    return x0 + 44, y0 + 80, x1 - 44, y1 - 40


def _bubble(d, x0, y, x1, text, font, fill, color, pad=22, dx=0):
    rows = wrap(d, text, font, x1 - x0 - 2 * pad)
    h = len(rows) * (font.size + 10) + 2 * pad
    d.rounded_rectangle([x0 + dx, y, x1 + dx, y + h], radius=24, fill=fill)
    for i, r in enumerate(rows):
        d.text((x0 + dx + pad, y + pad + i * (font.size + 10)), r, font=font, fill=color)
    return y + h


def draw_scene(spec, size, st, t):
    """A phone screen drawn with Pillow that moves with time t (seconds).
    scene = {"type": "sms"|"feed"|"call"|"code"|"options"|"card", ...}"""
    sc = spec.get("scene") or {}
    w, h = size
    im = Image.new("RGB", size, BG)
    d = ImageDraw.Draw(im)
    pw = min(540, w - 40)
    bob = 6 * math.sin(t * 2.2)
    shake = 0
    if sc.get("type") == "sms":
        hit = t - 0.2
        if 0 < hit < 0.6:
            shake = 14 * math.sin(hit * 60) * (1 - hit / 0.6)
    box = ((w - pw) / 2 + shake, 10 + bob, (w + pw) / 2 + shake, h - 10 + bob)
    x0, y0, x1, y1 = _phone(d, box)
    small, title, mono = st.scene_small, st.scene_title, st.scene_mono
    kind = sc.get("type")
    if kind == "sms":
        d.text((x0, y0), sc.get("from", "BANK"), font=title, fill=WHITE)
        dot = 0.5 + 0.5 * math.sin(t * 6)
        d.ellipse([x1 - 30, y0 + 4, x1 - 6, y0 + 28], fill=mix(BG, RED, 0.5 + 0.5 * dot))
        y = y0 + 70
        for i, msg in enumerate(sc.get("messages", [])):
            a = ease((t - 0.2 - i * 0.9) / 0.35)
            if a <= 0:
                break
            y = _bubble(d, x0, y + (1 - a) * 40, x1, msg, small, (34, 48, 84), WHITE, dx=(1 - a) * -60) + 22
        if sc.get("buttons"):
            a = back((t - 0.2 - len(sc.get("messages", [])) * 0.9) / 0.4)
            if a > 0:
                bw = (x1 - x0 - 20) / len(sc["buttons"])
                for i, b in enumerate(sc["buttons"]):
                    bx = x0 + i * (bw + 20)
                    cy, hh = y + 45, 35 * a
                    pulse = 1 + (0.06 * math.sin(t * 7) if i == 1 else 0)
                    d.rounded_rectangle([bx, cy - hh * pulse, bx + bw, cy + hh * pulse], radius=20,
                                        fill=YEL if i == 0 else RED)
                    if a > 0.7:
                        d.text((bx + (bw - d.textlength(b, font=small)) / 2, cy - 16), b, font=small,
                               fill=(10, 14, 30) if i == 0 else WHITE)
    elif kind == "feed":
        cols, gap = 2, 16
        cw = (x1 - x0 - gap) / cols
        ch = cw * 1.45
        labels = sc.get("tiles", []) or ["Reel"]
        scroll = (t * 70) % (ch + gap)
        n = len(labels)
        row0 = int(t * 70 // (ch + gap))
        for r in range(-1, 4):
            for c in range(cols):
                idx = ((row0 + r) * cols + c) % n
                cx = x0 + c * (cw + gap)
                cy = y0 + r * (ch + gap) - scroll
                if cy > y1 or cy + ch < y0:
                    continue
                warm = (70, 45, 20) if idx % 2 == 0 else (40, 30, 20)
                d.rounded_rectangle([cx, max(cy, y0), cx + cw, min(cy + ch, y1)], radius=22, fill=warm)
                pc = cy + ch / 2
                if y0 < pc < y1:
                    s = 1 + 0.12 * math.sin(t * 5 + idx)
                    d.polygon([(cx + cw / 2 - 18 * s, pc - 24 * s), (cx + cw / 2 - 18 * s, pc + 24 * s),
                               (cx + cw / 2 + 24 * s, pc)], fill=WHITE)
                if y0 < cy + ch - 50 < y1:
                    d.text((cx + 16, cy + ch - 50), labels[idx], font=small, fill=YEL)
        # floating hearts
        for k in range(3):
            p = ((t * 0.6 + k / 3) % 1.0)
            hx = x1 - 40 - 10 * math.sin(p * 6 + k)
            hy = y1 - 40 - p * (y1 - y0) * 0.6
            r = 14 * (1 - p) + 4
            d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=mix(BG, RED, 1 - p))
    elif kind == "call":
        name = sc.get("name", "Customer care")
        d.text(((x0 + x1 - d.textlength(name, font=title)) / 2, y0 + 30), name, font=title, fill=WHITE)
        secs = 7 + int(t)
        sub = sc.get("status", "Connected").split("·")[0].strip() + f" · 00:{secs:02d}"
        d.text(((x0 + x1 - d.textlength(sub, font=small)) / 2, y0 + 80), sub, font=small, fill=MUTED)
        mid = (y0 + y1) / 2
        nbar = 22
        bw = (x1 - x0) / nbar
        for i in range(nbar):
            amp = 20 + 140 * abs(math.sin(t * 6 + i * 0.55)) * (0.5 + 0.5 * math.sin(t * 2.3 + i * 0.3))
            bx = x0 + i * bw + 3
            d.rounded_rectangle([bx, mid - amp / 2, bx + bw - 6, mid + amp / 2], radius=6, fill=CYAN)
        for j, (lab, col) in enumerate([("Mute", (34, 48, 84)), ("End", RED)]):
            cx = x0 + (x1 - x0) * (0.3 + 0.4 * j)
            rr = 52 + (4 * math.sin(t * 5) if j == 1 else 0)
            d.ellipse([cx - rr, y1 - 98 - rr, cx + rr, y1 - 98 + rr], fill=col)
            d.text((cx - d.textlength(lab, font=small) / 2, y1 - 112), lab, font=small, fill=WHITE)
    elif kind == "code":
        d.text((x0, y0), sc.get("file", "main.py"), font=small, fill=MUTED)
        y = y0 + 60
        kw = {"def", "return", "while", "if", "else:", "else", "for", "in", "and", "or", "not"}
        chars = int(t * 38)
        shown = 0
        cur_line = 0
        for n, line in enumerate(sc.get("code", []), 1):
            if shown >= chars:
                break
            visible = line[: max(0, chars - shown)]
            shown += len(line)
            cur_line = n
            d.text((x0, y), f"{n:>2}", font=mono, fill=(90, 105, 140))
            x = x0 + 50
            for tok in re.split(r"(\s+)", visible):
                col = YEL if tok in kw else (CYAN if tok[:1].isdigit() else WHITE)
                d.text((x, y), tok, font=mono, fill=col)
                x += d.textlength(tok, font=mono)
            if shown >= chars and int(t * 3) % 2 == 0:
                d.rectangle([x + 2, y + 4, x + 16, y + 34], fill=YEL)
            y += 44
        if sc.get("ask") and chars > sum(len(l) for l in sc.get("code", [])):
            a = back((t - sum(len(l) for l in sc["code"]) / 38) / 0.4)
            _bubble(d, x0, y + 30 + (1 - a) * 30, x1, sc["ask"], small, (60, 48, 12), YEL)
    elif kind in ("options", "card"):
        d.text((x0, y0), sc.get("title", ""), font=title, fill=WHITE)
        y = y0 + 70
        for i, opt in enumerate(sc.get("rows", [])):
            a = ease((t - 0.3 - i * 0.6) / 0.35)
            if a <= 0:
                break
            label = f"{chr(65 + i)}.  {opt}" if kind == "options" else opt
            y = _bubble(d, x0, y, x1, label, small, (34, 48, 84), WHITE, dx=(1 - a) * 300) + 18
        if sc.get("note"):
            a = back((t - 0.3 - len(sc.get("rows", [])) * 0.6) / 0.4)
            if a > 0:
                _bubble(d, x0, y + 12 + (1 - a) * 30, x1, sc["note"], small, (60, 48, 12), YEL)
    return im


# ── drawing ──────────────────────────────────────────────────────────────

class Style:
    def __init__(self):
        self.kicker = _font(MONO, 30)
        self.hook = _font(BOLD, 80)
        self.sub = _font(MEDIUM, 36)
        self.node = _font(BOLD, 40)
        self.nodesub = _font(MEDIUM, 28)
        self.cap = _font(BOLD, 62)
        self.tag = _font(MONO, 26)
        self.brand = _font(BOLD, 30)
        self.scene_small = _font(MEDIUM, 28)
        self.scene_title = _font(BOLD, 34)
        self.scene_mono = _font(MONO, 30)
        self.count_font = _font(BOLD, 150)


def wrap(draw, text, font, maxw):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if draw.textlength(trial, font=font) <= maxw:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def layout_hook(spec, st):
    d = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    rows, y = [], 172
    for i, line in enumerate(spec["hook"]):
        for part in wrap(d, line, st.hook, W - 140):
            rows.append((part, y, i))
            y += 96
    y += 8
    subs = []
    for part in wrap(d, spec["sub"], st.sub, W - 140):
        subs.append((part, y))
        y += 48
    return rows, subs, y


def draw_background(im, t):
    d = ImageDraw.Draw(im)
    off = (t * 18) % 60
    for y in range(-60, H, 60):
        d.line([(0, y + off), (W, y + off)], fill=GRID)
    for x in range(0, W, 60):
        d.line([(x, 0), (x, H)], fill=GRID)
    # two slow glows
    for k, col in enumerate([(22, 36, 78), (40, 34, 18)]):
        cx = W / 2 + 380 * math.sin(t * 0.35 + k * 2.5)
        cy = 900 + 500 * math.cos(t * 0.27 + k * 1.7)
        for r, a in ((260, 0.35), (170, 0.6), (90, 1.0)):
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=mix(BG, col, a))
    return d


def draw_header(d, spec, st, t, hook_rows, subs, total):
    # progress bar
    d.rectangle([0, 0, W * min(1, t / total), 10], fill=YEL)
    kick = spec["kicker"][: max(1, int(t * 40) + 8)]
    d.text((70, 120), kick, font=st.kicker, fill=CYAN)
    for part, y, i in hook_rows:
        if i == 1:
            sweep = ease((t - 0.2) / 0.6)
            tw = d.textlength(part, font=st.hook)
            d.rectangle([60, y + 14, 60 + (tw + 20) * sweep, y + 92], fill=(78, 60, 8))
        bounce = -8 * math.sin(math.pi * min(1, max(0, (t - 0.05 * i)) / 0.35)) if t < 0.5 else 0
        d.text((70, y + bounce), part, font=st.hook, fill=WHITE if i == 0 else YEL)
    for part, y in subs:
        d.text((70, y), part, font=st.sub, fill=MUTED)
    tags = "  ·  ".join(spec["tags"])
    d.text(((W - d.textlength(tags, font=st.tag)) / 2, H - 120), tags, font=st.tag, fill=MUTED)
    d.text((70, H - 70), "AgentWave", font=st.brand, fill=BRAND)


def scene_panel(img, box):
    x0, y0, x1, y1 = box
    w, h = int(x1 - x0), int(y1 - y0)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=32, fill=255)
    return img.resize((w, h)) if img.size != (w, h) else img, mask


def draw_flow(d, spec, t, tl, top, st):
    nodes = spec["nodes"]
    area_top, area_bot = top + 40, 1330
    gap = (area_bot - area_top) / len(nodes)
    bw, bh, cx = 660, min(150, gap - 40), W // 2
    starts = [tl[nd["at"]][0] + 0.25 * sum(1 for p in nodes[:i] if p["at"] == nd["at"])
              for i, nd in enumerate(nodes)]
    latest = max((i for i, s in enumerate(starts) if s <= t), default=-1)
    for i, nd in enumerate(nodes):
        p = (t - starts[i]) / 0.45
        if p <= 0:
            continue
        a, s = ease(p), back(p)
        yc = area_top + gap * i + gap / 2
        # arrow from the previous box draws itself first
        if i > 0:
            ya = area_top + gap * (i - 1) + gap / 2 + bh / 2 + 6
            yb = yc - bh / 2 - 6
            col = COLORS[nd.get("color", "cyan")]
            if yb > ya:
                yl = ya + (yb - ya) * ease(p * 2)
                d.line([(cx, ya), (cx, yl)], fill=col, width=6)
                if p * 2 >= 1:
                    d.polygon([(cx - 15, yb - 20), (cx + 15, yb - 20), (cx, yb)], fill=col)
                    py = ya + (yb - ya) * ((t * 1.1 + i * 0.3) % 1.0)
                    d.ellipse([cx - 9, py - 9, cx + 9, py + 9], fill=YEL)
        hw, hh = bw / 2 * s, bh / 2 * s
        if hw < 4:
            continue
        col = COLORS[nd.get("color", "cyan")]
        glow = i == latest
        width = 3 + (int(3 + 2 * math.sin(t * 8)) if glow else 0)
        fill = mix(PANEL, col, 0.12 + (0.08 * math.sin(t * 6) if glow else 0)) if glow else PANEL
        d.rounded_rectangle([cx - hw, yc - hh, cx + hw, yc + hh], radius=26, fill=fill,
                            outline=mix(BG, col, a), width=width)
        if p < 0.5:
            continue
        k = ease((t - starts[i] - 0.2) / 1.0)
        title = count_up(nd["title"], k)
        has_sub = bool(nd.get("sub"))
        d.text((cx - d.textlength(title, font=st.node) / 2, yc - (40 if has_sub else 24)),
               title, font=st.node, fill=WHITE)
        if has_sub:
            d.text((cx - d.textlength(nd["sub"], font=st.nodesub) / 2, yc + 12),
                   nd["sub"], font=st.nodesub, fill=MUTED)


def draw_caption(d, spec, t, tl, st):
    for (s, e), line in zip(tl, spec["lines"]):
        if not s <= t < e + GAP_S:
            continue
        words = line["text"].split()
        e -= float(line.get("pause", 0))
        k = min(len(words) - 1, int((t - s) / max(e - s, 0.01) * len(words)))
        rows = wrap(d, line["text"], st.cap, W - 160)
        lp = ease((t - s) / 0.2)
        y, pad, idx = 1395 + (1 - lp) * 30, 22, 0
        d.rounded_rectangle([60, y - pad, W - 60, y + len(rows) * 76 + pad], radius=24, fill=(6, 10, 24))
        per = (e - s) / max(len(words), 1)
        for row in rows:
            x = (W - d.textlength(row, font=st.cap)) / 2
            for w in row.split():
                ww = d.textlength(w, font=st.cap)
                if idx <= k:
                    lift = -10 * (1 - ease((t - s - idx * per) / 0.15)) if idx == k else 0
                    if idx == k:
                        d.rounded_rectangle([x - 8, y + 4, x + ww + 8, y + 72], radius=12, fill=(78, 60, 8))
                    d.text((x, y + lift), w, font=st.cap, fill=YEL if idx == k else WHITE)
                else:
                    d.text((x, y), w, font=st.cap, fill=(70, 80, 105))
                x += ww + d.textlength(" ", font=st.cap)
                idx += 1
            y += 76
        return


def blender_job(spec, tl, total, size, out):
    sc = spec["scene"]
    scale = float(os.environ.get("STORY_3D_SCALE", "0.66"))
    return dict(script=BLENDER_WORLDS[sc["world"]][0], acts=sc["acts"], world=sc["world"], tl=[list(x) for x in tl],
                fps=FPS, total=total,
                size=[int(size[0] * scale) // 2 * 2, int(size[1] * scale) // 2 * 2],
                out=str(out), samples=int(os.environ.get("STORY_3D_SAMPLES", "8")))


def load_meta(fdir):
    """Frames may come from several parallel shards, each with its own meta file."""
    meta = {}
    for fp in sorted(Path(fdir).glob("meta_*.json")):
        meta.update(json.loads(fp.read_text()))
    return meta


def render_blender(spec, tl, total, size):
    """Render the 3D stage frames with Blender's Python module (free).
    Uses STORY_BLENDER_PY if set, else this Python (pip install bpy)."""
    reuse = os.environ.get("STORY_3D_FRAMES")      # frames rendered earlier (or by parallel jobs)
    if reuse:
        return Path(reuse), load_meta(reuse), size
    work = Path(tempfile.mkdtemp(prefix="story3d_"))
    job = blender_job(spec, tl, total, size, work)
    script = Path(__file__).resolve().parent / job["script"]
    (work / "job.json").write_text(json.dumps(job))
    py = os.environ.get("STORY_BLENDER_PY", sys.executable)
    print(f"  3D: rendering {int(total * FPS)} frames at {job['size']} with Blender...", flush=True)
    res = subprocess.run([py, str(script), str(work / "job.json")], capture_output=True, text=True)
    if res.returncode != 0:
        raise SystemExit(f"Blender render failed:\n{res.stdout[-2000:]}\n{res.stderr[-2000:]}")
    return work, load_meta(work), size


def full_layout(spec):
    sc = spec.get("scene") or {}
    return sc.get("type") == "blender" and sc.get("world") in BLENDER_FULL


def shade(im, top, bottom):
    """Darken the top and bottom of a full-bleed frame so text stays readable."""
    g = Image.new("L", (1, H))
    for y in range(H):
        a = 0
        if y < top:
            a = 200 * (1 - y / top) ** 1.3
        elif y > H - bottom:
            a = 215 * ((y - (H - bottom)) / bottom) ** 1.2
        g.putpixel((0, y), int(a))
    return Image.composite(Image.new("RGB", (W, H), (4, 6, 14)), im, g.resize((W, H)))


def render(spec, out, durations, audio=None):
    st = Style()
    if spec.get("hook_size"):
        st.hook = st.hook.font_variant(size=spec["hook_size"])
    tl, total = timeline(durations)
    hook_rows, subs, top = layout_hook(spec, st)
    first_node = min(tl[n["at"]][0] for n in spec["nodes"])
    box = (60, top + 30, W - 60, 1340)
    bw_, bh_ = int(box[2] - box[0]), int(box[3] - box[1])
    mask = scene_panel(Image.new("RGB", (bw_, bh_)), box)[1] if spec.get("scene") else None
    stage = None
    frames3d = None
    full = full_layout(spec)
    if full:
        frames3d = render_blender(spec, tl, total, (W, H))
        overlay_mod = __import__(BLENDER_FULL[spec["scene"]["world"]])
        if hasattr(overlay_mod, "setup"):
            overlay_mod.setup(spec)
        cuts = [s_ for s_, _ in tl[1:]]
        shade_mask = shade(Image.new("RGB", (W, H), (255, 255, 255)), top + 60, 640)
    elif (spec.get("scene") or {}).get("type") == "blender":
        sh_ = min(880, 1350 - (top + 30))
        sw_ = int(sh_ * 960 / 880)
        box = ((W - sw_) // 2, top + 30, (W + sw_) // 2, top + 30 + sh_)
        mask = scene_panel(Image.new("RGB", (sw_, sh_)), box)[1]
        frames3d = render_blender(spec, tl, total, (sw_, sh_))
    if (spec.get("scene") or {}).get("type") == "game":
        # Game stage stays on screen the whole reel; characters act out each line.
        from game_scene import Stage, LW, LH
        sh_ = min(LH, 1350 - (top + 30))
        sw_ = int(sh_ * LW / LH)
        box = ((W - sw_) // 2, top + 30, (W + sw_) // 2, top + 30 + sh_)
        stage = Stage(spec["scene"], (sw_, sh_))
        mask = scene_panel(Image.new("RGB", (sw_, sh_)), box)[1]

    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    cmd += ["-i", str(audio)] if audio else ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    cmd += ["-c:a", "aac", "-b:a", "160k", "-t", f"{total:.3f}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    pro = spec.get("edit") == "pro" and full
    if pro:
        pdir = Path(audio).parent
        load = lambda q: json.loads((pdir / q).read_text()) if (pdir / q).exists() else None
        overlay_mod.begin(spec, tl, total, load("words.json"), load("job.json"))
    for f in range(int(total * FPS)):
        t = f / FPS
        if pro:                               # the overlay module does the whole finish: no fades, no fixed header
            fr = Image.open(frames3d[0] / f"{f:05d}.png").convert("RGB")
            proc.stdin.write(overlay_mod.compose(fr, t, st, (W, H)).tobytes())
            continue
        if full:
            fdir, meta, _ = frames3d
            fr = Image.open(fdir / f"{f:05d}.png").convert("RGB")
            fr = overlay_mod.post(fr).resize((W, H), Image.LANCZOS)
            im = Image.composite(fr, Image.new("RGB", (W, H), (4, 6, 14)), shade_mask.convert("L"))
            if t < 0.5:                       # fade in from black
                im = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), im, ease(t / 0.5))
            dip = min([t - c for c in cuts if 0 <= t - c < 0.12], default=None)
            if dip is not None:               # quick dip at each new beat
                im = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), im, 0.35 + 0.65 * ease(dip / 0.12))
            overlay_mod.draw(im, meta[str(f)], t, st)
            d = ImageDraw.Draw(im)
            draw_header(d, spec, st, t, hook_rows, subs, total)
            draw_caption(d, spec, t, tl, st)
            proc.stdin.write(im.tobytes())
            continue
        im = Image.new("RGB", (W, H), BG)
        d = draw_background(im, t)
        if frames3d is not None:
            import overlay3d
            fdir, meta, (sw_, sh_) = frames3d
            fr = Image.open(fdir / f"{f:05d}.png").convert("RGB").resize((sw_, sh_), Image.LANCZOS)
            overlay3d.draw(fr, meta[str(f)], t, st)
            im.paste(fr, (box[0], int(box[1] + (1 - ease(t / 0.4)) * 120)), mask)
        elif stage is not None:
            enter = ease(t / 0.4)
            im.paste(stage.frame(t, tl), (box[0], int(box[1] + (1 - enter) * 120)), mask)
        elif mask is not None:
            leave = ease((t - first_node + 0.1) / 0.5)
            if leave < 1:
                enter = ease(t / 0.35) if t < 0.35 else 1
                scene = draw_scene(spec, (bw_, bh_), st, t)
                x = int(box[0] - leave * (W + 40))
                y = int(box[1] + (1 - enter) * 120)
                im.paste(scene, (x, y), mask)
        draw_header(d, spec, st, t, hook_rows, subs, total)
        if stage is None and frames3d is None:
            draw_flow(d, spec, t, tl, top, st)
        draw_caption(d, spec, t, tl, st)
        # slow camera push-in
        z = 1 + 0.035 * (t / total)
        if z > 1.001:
            cw_, ch_ = int(W / z), int(H / z)
            ox = int((W - cw_) / 2 + 10 * math.sin(t * 0.4))
            oy = int((H - ch_) / 2)
            im = im.crop((ox, oy, ox + cw_, oy + ch_)).resize((W, H), Image.BILINEAR)
        proc.stdin.write(im.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit(f"ffmpeg failed for {out}")
    print(f"  {out}: {total:.1f}s")


def mix_music(voice, durs, workdir):
    """Lay the free synthesized devotional bed (scripts/music_bed.py) under the
    voice, ducked while the voice speaks."""
    tl, total = timeline(durs)
    bed = Path(workdir) / "music.wav"
    hits = ",".join(f"{x:.2f}" for x in (0.1, tl[4][0], tl[8][0], tl[14][0]))
    flute = ",".join(f"{x:.2f}" for x in (tl[2][0], tl[14][0]))
    subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "music_bed.py"), str(bed),
                    f"{total:.3f}", "--hits", hits, "--flute", flute], check=True)
    out = Path(workdir) / "voice_music.m4a"
    fc = ("[1:a]volume=0.55[m];[m][0:a]sidechaincompress=threshold=0.04:ratio=5:attack=30:release=400[md];"
          "[0:a][md]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.72:attack=2:release=60:level=false[out]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(voice), "-i", str(bed), "-filter_complex", fc,
                    "-map", "[out]", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", str(out)], check=True)
    return out


def main(argv):
    if len(argv) < 3:
        raise SystemExit(__doc__)
    spec = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    problems = validate(spec)
    if problems:
        raise SystemExit(f"{argv[1]}: " + "; ".join(problems))
    out = Path(argv[2])
    out.parent.mkdir(parents=True, exist_ok=True)
    silent = "--silent" in argv
    if "--plan" in argv:
        # Step 1 of a parallel 3D render: make the voice and the Blender job only.
        out.mkdir(parents=True, exist_ok=True)
        clips, durs = make_voice(spec, out)
        if clips is None:
            raise SystemExit("no voice: cannot plan the timeline")
        if spec.get("beat"):                # pad lines a little so every cut lands on the beat
            grid, t = 30 / spec["beat"], 0.0
            for i, line in enumerate(spec["lines"]):
                g = grid * 2 if i == len(durs) - 1 else grid
                end = math.ceil((t + max(durs[i] + GAP_S, line.get("len", 0))) / g - 1e-6) * g
                durs[i], t = end - t - GAP_S, end
        join_voice(clips, durs, out / "voice.m4a")
        (out / "durations.json").write_text(json.dumps(durs))
        tl, total = timeline(durs)
        size = (W, H) if full_layout(spec) else None
        if size is None:
            raise SystemExit("--plan is only for full-screen 3D worlds")
        if spec.get("edit") == "pro":       # one file with all word times on the reel's own clock
            allw = []
            for i, clip in enumerate(clips):
                w = clip.with_suffix(".words.json")
                w = json.loads(w.read_text()) if w.exists() else []
                allw.append([[a - w[0][0] + .05 + tl[i][0], b, s] for a, b, s in w])
            (out / "words.json").write_text(json.dumps(allw, ensure_ascii=False))
        job = blender_job(spec, tl, total, size, "frames")
        if spec.get("edit") == "pro":
            job["cue"] = {}
            for act, line, w in zip(job["acts"], spec["lines"], allw):
                if len(w) == sum(k for _, k in line["words"]):
                    n = [sum(k for _, k in line["words"][:q]) for q in range(len(line["words"]))]
                    job["cue"][act] = [round(w[q][0], 3) for q in n]
        (out / "job.json").write_text(json.dumps(job))
        print(f"  plan: {total:.1f}s, {int(total * FPS)} frames")
        return
    if "--voice" in argv:
        # Step 3: use the planned voice and the frames from STORY_3D_FRAMES.
        vdir = Path(argv[argv.index("--voice") + 1])
        durs = json.loads((vdir / "durations.json").read_text())
        audio = vdir / "voice.m4a"
        if spec.get("music"):
            audio = mix_music(audio, durs, vdir)
        if spec.get("sound"):              # quiet synthesized background, lowered while the voice speaks
            bg = vdir / "sound.wav"
            subprocess.run([sys.executable, str(Path(__file__).resolve().parent / f"{spec['sound']}_sound.py"),
                            str(vdir / "job.json"), str(bg)], check=True)
            mixed = vdir / "voice_sound.m4a"
            duck = "threshold=0.022:ratio=5:attack=12:release=240" if spec.get("edit") == "pro" else "threshold=0.05:ratio=3:attack=40:release=350"
            fc = (f"[0:a]apad=whole_dur={timeline(durs)[1] + 2:.3f},asplit=2[v][k];[1:a]aresample=44100,apad=whole_dur={timeline(durs)[1] + 2:.3f}[m];[m][k]sidechaincompress={duck}[md];"
                  f"[v][md]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.72:attack=2:release=60:level=false,atrim=0:{timeline(durs)[1]:.3f}[out]")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio), "-i", str(bg), "-filter_complex", fc,
                            "-map", "[out]", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", str(mixed)], check=True)
            audio = mixed
        render(spec, out, durs, audio)
        return
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        clips, durs = (None, None) if silent else make_voice(spec, tmp)
        if not silent and clips is None:
            raise SystemExit("no voice: refusing to make a silent video (use --silent for a layout check)")
        audio = join_voice(clips, durs, tmp / "voice.m4a") if clips else None
        render(spec, out, durs or estimate_durations(spec), audio)


if __name__ == "__main__":
    main(sys.argv)
