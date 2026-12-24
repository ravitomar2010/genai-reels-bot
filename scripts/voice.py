"""Narration: Sarvam AI first, edge-tts as the fallback, and joining the parts."""

import asyncio
import json
import os
import re
import subprocess
from pathlib import Path

import channels

CH = channels.current()
VOICE = CH.backup_voice

def strip_emoji(t):
    return re.sub(r'[^\x00-\x7FÀ-ɏऀ-ॿ₹‐-⁯ ]','',t).strip()

# Sarvam AI's TTS (Bulbul) is the primary voice — "ritu" was picked after
# comparing several voices side by side on both Hindi and English test lines.
# Tried first per-segment when configured; any failure falls back to
# edge-tts so a Sarvam outage/quota issue never breaks the daily unattended
# render.
SARVAM_API_KEY = os.environ.get("SARVAM_API_KEY", "")
SARVAM_SPEAKER = os.environ.get("SARVAM_SPEAKER") or CH.speaker  # female bulbul:v3 voice — best of
                                                             # ritu/neha/pooja/shubh/aditya/rahul
                                                             # on both Hindi and English content in
                                                             # side-by-side testing. "shubh" (male)
                                                             # was the runner-up if a change is wanted.
SARVAM_MODEL   = "bulbul:v3"


def _sarvam_tts(text: str, out_path: Path) -> bool:
    """POST to Sarvam's TTS API, decode the base64 result to out_path.
    Returns True on success, False on any failure (caller falls back to
    edge-tts for this segment — never raises)."""
    import requests, base64
    try:
        r = requests.post(
            "https://api.sarvam.ai/text-to-speech",
            headers={"api-subscription-key": SARVAM_API_KEY, "Content-Type": "application/json"},
            json={
                "text": text,
                "language_code": "hi-IN",
                "speaker": SARVAM_SPEAKER,
                "model": SARVAM_MODEL,
                "output_audio_codec": "mp3",
            },
            timeout=30,
        )
        r.raise_for_status()
        audio_b64 = r.json()["audios"][0]
        out_path.write_bytes(base64.b64decode(audio_b64))
        return out_path.exists() and out_path.stat().st_size > 0
    except Exception as e:
        print(f"    Sarvam TTS failed ({e}) — falling back to edge-tts for this segment")
        return False


def get_audio_duration(path):
    """Return duration in seconds via ffprobe, or None on failure."""
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(path)],
            capture_output=True, text=True, timeout=10,
        )
        return float(json.loads(r.stdout)["format"]["duration"])
    except Exception as e:
        print(f"  Could not measure audio duration: {e}")
        return None


def generate_segment_voiceovers(topic, seg_dir):
    """Generate one MP3 per slide in parallel.
    Returns list of (Path|None, duration_s) in slide order:
    [hook, title, point0..N, cta]
    """
    try:
        import edge_tts
    except ImportError:
        print("  edge-tts not installed, skipping voiceover")
        return None

    # hook/title/points/cta are the Hinglish text itself — same content
    # drives both the on-screen cards and the spoken narration.
    slide_scripts = [
        ("hook",  strip_emoji(topic["hook"].replace("\n", ". "))),
        ("title", strip_emoji(topic["title"])),
    ]
    for i, p in enumerate(topic["points"]):
        slide_scripts.append((f"point{i}", strip_emoji(p)))
    slide_scripts.append(("cta", strip_emoji(topic["cta"])))

    print(f"  Generating {len(slide_scripts)} voiceover segments...")

    non_empty = [(n, t) for n, t in slide_scripts if t.strip()]
    edge_needed = non_empty
    if SARVAM_API_KEY:
        print("  Trying Sarvam AI TTS...")
        edge_needed = []
        for name, text in non_empty:
            out = seg_dir / f"seg_{name}.mp3"
            if not _sarvam_tts(text, out):
                edge_needed.append((name, text))
        if edge_needed:
            print(f"  {len(edge_needed)}/{len(non_empty)} segment(s) falling back to edge-tts")

    async def _gen_all():
        coros = []
        for name, text in edge_needed:
            out = seg_dir / f"seg_{name}.mp3"
            comm = edge_tts.Communicate(text, VOICE, rate="+0%", pitch="+2Hz")
            coros.append(comm.save(str(out)))
        await asyncio.gather(*coros)

    if edge_needed:
        asyncio.run(_gen_all())

    results = []
    for name, _ in slide_scripts:
        out = seg_dir / f"seg_{name}.mp3"
        if out.exists() and out.stat().st_size > 0:
            dur = get_audio_duration(out) or 2.0
            results.append((out, dur))
            print(f"    {name}: {dur:.1f}s")
        else:
            print(f"    {name}: MISSING — using 2.0s default")
            results.append((None, 2.0))
    return results


def concatenate_audio_segments(segments, slide_durs, output_path):
    """
    Pad each TTS segment to its exact slide duration, then concatenate.

    segments  : list of (path_or_None, tts_dur_s) — one per slide
    slide_durs: list of floats — final video duration for each slide
    output_path: destination MP3

    Each segment is padded with silence to whole_dur=slide_dur (via apad),
    then trimmed to that same value so any overshoot is removed.
    Missing segments (path=None) become pure silence via anullsrc.
    """
    assert len(segments) == len(slide_durs), (
        f"segments len {len(segments)} != slide_durs len {len(slide_durs)}"
    )

    cmd          = ["ffmpeg", "-y"]
    filter_parts = []
    idx          = 0   # ffmpeg input index

    for i, ((path, _), dur) in enumerate(zip(segments, slide_durs)):
        d = f"{dur:.4f}"
        if path and Path(path).exists():
            cmd += ["-i", str(path)]
            # apad fills silence up to whole_dur; atrim removes any rare overshoot
            filter_parts.append(
                f"[{idx}:a]apad=whole_dur={d},atrim=duration={d}[a{i}]"
            )
        else:
            # Pure silence — lavfi anullsrc needs no real file
            cmd += ["-f", "lavfi", "-i", f"anullsrc=r=24000:cl=mono"]
            filter_parts.append(
                f"[{idx}:a]atrim=duration={d}[a{i}]"
            )
        idx += 1

    n          = len(segments)
    concat_in  = "".join(f"[a{i}]" for i in range(n))
    filter_parts.append(f"{concat_in}concat=n={n}:v=0:a=1[outa]")

    cmd += [
        "-filter_complex", ";".join(filter_parts),
        "-map", "[outa]",
        "-c:a", "libmp3lame", "-b:a", "192k",
        str(output_path),
    ]

    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        print("ffmpeg pad+concat error:", r.stderr[-500:])
        return None

    # Sanity-check: total audio should equal total video (±0.1 s)
    actual   = get_audio_duration(output_path)
    expected = sum(slide_durs)
    if actual is not None:
        drift = actual - expected
        if abs(drift) > 0.1:
            print(f"  WARNING audio drift {drift:+.2f}s "
                  f"(got {actual:.2f}s, expected {expected:.2f}s)")
        else:
            print(f"  Audio {actual:.2f}s == video {expected:.2f}s ✓")

    return Path(output_path)
