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
import urllib.parse
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))

W, H, FPS = 1080, 1920, 24
GAP_S = 0.25          # pause after each spoken line
TAIL_S = 1.0          # hold on the last frame
BG = (11, 18, 38); GRID = (16, 25, 50); PANEL = (20, 30, 58)
WHITE = (245, 247, 252); YEL = (255, 204, 51); CYAN = (94, 214, 255)
MUTED = (150, 165, 195); RED = (255, 92, 92); BRAND = (120, 135, 170)
COLORS = {"cyan": CYAN, "yel": YEL, "red": RED}
STORY_VOICE = os.environ.get("STORY_VOICE", "hi-IN-MadhurNeural")

REQUIRED = ("kicker", "hook", "sub", "tags", "lines", "nodes")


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
    return problems


def estimate_durations(spec):
    return [len(l["text"].split()) / 2.5 + 0.2 for l in spec["lines"]]


def timeline(durations):
    """[(start, end)] per line, each followed by a short pause."""
    t, out = 0.0, []
    for d in durations:
        out.append((t, t + d))
        t += d + GAP_S
    return out, t + TAIL_S


# ── voice ────────────────────────────────────────────────────────────────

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

        async def _all():
            await asyncio.gather(*[edge_tts.Communicate(text, STORY_VOICE, rate="+6%").save(str(clip))
                                   for clip, text in todo])
        asyncio.run(_all())
    durs = []
    for clip in clips:
        d = get_audio_duration(clip) if clip.exists() and clip.stat().st_size else None
        if d is None:
            print(f"  no voice for {clip.name}")
            return None, None
        durs.append(d)
    return clips, durs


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


# ── scene image ──────────────────────────────────────────────────────────

def fetch_scene(prompt, seed=7):
    """Storybook scene from Pollinations.ai (free, no key). None on any failure."""
    if not prompt:
        return None
    import requests
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt)
           + f"?width=960&height=760&nologo=true&seed={seed}")
    for attempt in (1, 2):
        try:
            r = requests.get(url, timeout=90)
            r.raise_for_status()
            return Image.open(BytesIO(r.content)).convert("RGB")
        except Exception as e:  # never block the preview on an image
            print(f"  scene image attempt {attempt} failed: {e}")
    return None


# ── drawing ──────────────────────────────────────────────────────────────

class Style:
    def __init__(self):
        self.kicker = _font(MONO, 30)
        self.hook = _font(BOLD, 80)
        self.sub = _font(MEDIUM, 36)
        self.node = _font(BOLD, 40)
        self.nodesub = _font(MEDIUM, 28)
        self.cap = _font(BOLD, 60)
        self.tag = _font(MONO, 26)
        self.brand = _font(BOLD, 30)


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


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


def draw_base(spec, st):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    for y in range(0, H, 60):
        d.line([(0, y), (W, y)], fill=GRID)
    for x in range(0, W, 60):
        d.line([(x, 0), (x, H)], fill=GRID)
    d.text((70, 120), spec["kicker"], font=st.kicker, fill=CYAN)
    y = 172
    for i, line in enumerate(spec["hook"]):
        for part in wrap(d, line, st.hook, W - 140):
            d.text((70, y), part, font=st.hook, fill=WHITE if i == 0 else YEL)
            y += 96
    y += 8
    for part in wrap(d, spec["sub"], st.sub, W - 140):
        d.text((70, y), part, font=st.sub, fill=MUTED)
        y += 48
    tags = "  ·  ".join(spec["tags"])
    d.text(((W - d.textlength(tags, font=st.tag)) / 2, H - 120), tags, font=st.tag, fill=MUTED)
    d.text((70, H - 70), "AgentWave", font=st.brand, fill=BRAND)
    return im, y


def scene_panel(img, box):
    x0, y0, x1, y1 = box
    w, h = int(x1 - x0), int(y1 - y0)
    sw, sh = img.size
    scale = max(w / sw, h / sh)
    img = img.resize((int(sw * scale) + 1, int(sh * scale) + 1))
    left, top = (img.width - w) // 2, (img.height - h) // 2
    img = img.crop((left, top, left + w, top + h))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=32, fill=255)
    return img, mask


def draw_flow(d, spec, t, tl, top, st):
    nodes = spec["nodes"]
    area_top, area_bot = top + 40, 1330
    gap = (area_bot - area_top) / len(nodes)
    bw, bh, cx = 640, min(150, gap - 40), W // 2
    for i, nd in enumerate(nodes):
        a = ease((t - tl[nd["at"]][0]) / 0.5)
        if a <= 0:
            continue
        yc = area_top + gap * i + gap / 2 + (1 - a) * 40
        col = COLORS[nd.get("color", "cyan")]
        col = tuple(int(BG[k] + (col[k] - BG[k]) * a) for k in range(3))
        d.rounded_rectangle([cx - bw / 2, yc - bh / 2, cx + bw / 2, yc + bh / 2], radius=26,
                            fill=PANEL, outline=col, width=3)
        has_sub = bool(nd.get("sub"))
        d.text((cx - d.textlength(nd["title"], font=st.node) / 2, yc - (40 if has_sub else 24)),
               nd["title"], font=st.node, fill=WHITE)
        if has_sub:
            d.text((cx - d.textlength(nd["sub"], font=st.nodesub) / 2, yc + 12),
                   nd["sub"], font=st.nodesub, fill=MUTED)
        if i > 0:
            y0 = area_top + gap * (i - 1) + gap / 2 + bh / 2 + 6
            y1 = yc - bh / 2 - 6
            if y1 > y0:
                d.line([(cx, y0), (cx, y1)], fill=col, width=5)
                d.polygon([(cx - 14, y1 - 18), (cx + 14, y1 - 18), (cx, y1)], fill=col)
                if a >= 1:
                    py = y0 + (y1 - y0) * ((t * 0.9) % 1.0)
                    d.ellipse([cx - 9, py - 9, cx + 9, py + 9], fill=YEL)


def draw_caption(d, spec, t, tl, st):
    for (s, e), line in zip(tl, spec["lines"]):
        if not s <= t < e + GAP_S:
            continue
        words = line["text"].split()
        k = min(len(words) - 1, int((t - s) / max(e - s, 0.01) * len(words)))
        rows = wrap(d, line["text"], st.cap, W - 160)
        y, pad, idx = 1400, 22, 0
        d.rounded_rectangle([60, y - pad, W - 60, y + len(rows) * 74 + pad], radius=24, fill=(6, 10, 24))
        for row in rows:
            x = (W - d.textlength(row, font=st.cap)) / 2
            for w in row.split():
                d.text((x, y), w, font=st.cap, fill=YEL if idx == k else WHITE)
                x += d.textlength(w + " ", font=st.cap)
                idx += 1
            y += 74
        return


def render(spec, out, durations, audio=None, scene=None):
    st = Style()
    tl, total = timeline(durations)
    base, top = draw_base(spec, st)
    first_node = min(tl[n["at"]][0] for n in spec["nodes"])
    box = (60, top + 30, W - 60, 1340)
    panel = scene_panel(scene, box) if scene else None

    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    cmd += ["-i", str(audio)] if audio else ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    cmd += ["-c:a", "aac", "-b:a", "160k", "-t", f"{total:.3f}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(int(total * FPS)):
        t = f / FPS
        im = base.copy()
        if panel:
            fade = 1 - ease((t - first_node) / 0.6)
            if fade > 0:
                img, mask = panel
                if fade < 1:
                    mask = mask.point(lambda v: int(v * fade))
                im.paste(img, (int(box[0]), int(box[1])), mask)
        d = ImageDraw.Draw(im)
        draw_flow(d, spec, t, tl, top, st)
        draw_caption(d, spec, t, tl, st)
        proc.stdin.write(im.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit(f"ffmpeg failed for {out}")
    print(f"  {out}: {total:.1f}s")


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
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        clips, durs = (None, None) if silent else make_voice(spec, tmp)
        if not silent and clips is None:
            raise SystemExit("no voice: refusing to make a silent video (use --silent for a layout check)")
        audio = join_voice(clips, durs, tmp / "voice.m4a") if clips else None
        scene = None if silent else fetch_scene(spec.get("scene"))
        render(spec, out, durs or estimate_durations(spec), audio, scene)


if __name__ == "__main__":
    main(sys.argv)
