#!/usr/bin/env python3
"""Last gate before posting: is the finished video complete, and does it have a voice?"""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
META = ROOT / "generated" / "latest_reel_meta.json"
TOPIC = ROOT / "generated" / "ai_topic.json"


def video_problems(path):
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True, timeout=60)
    if probe.returncode != 0:
        return ["The video file cannot be read."]
    info = json.loads(probe.stdout)
    video = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    audio = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    problems = []
    if not video or (video["width"], video["height"]) != (1080, 1920):
        problems.append("The picture is not 1080 x 1920.")
    seconds = float(info["format"]["duration"])
    if not 12 <= seconds <= 90:
        problems.append(f"The length is {seconds:.1f} seconds; it must be 12 to 90.")
    if not audio:
        return problems + ["There is no sound."]
    listen = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-vn",
         "-af", "silencedetect=noise=-45dB:d=0.3,volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, timeout=120).stderr
    volume = re.search(r"mean_volume: (-?[\d.]+|-inf)", listen)
    if not volume or volume.group(1) == "-inf" or float(volume.group(1)) < -40:
        return problems + ["The voice is silent or almost silent."]
    longest = max([float(x) for x in re.findall(r"silence_duration: ([\d.]+)", listen)] or [0])
    if longest > 4:
        problems.append(f"There is a {longest:.1f} second gap in the voice.")
    return problems


def main():
    meta = json.loads(META.read_text())
    topic = json.loads(TOPIC.read_text()) if TOPIC.exists() else {}
    problems = video_problems(meta["video_path"])
    if not topic.get("fact_checked") or topic.get("title") != meta["topic_title"]:
        problems.append("This reel did not come from a fact-checked draft.")
    for problem in problems:
        print(f"::error::{problem}")
    if problems:
        sys.exit(1)
    print(f"Reel is ready: {meta['topic_title']}")


if __name__ == "__main__":
    main()
