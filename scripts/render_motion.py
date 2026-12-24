#!/usr/bin/env python3
"""Turn generated/ai_topic.json into an animated reel with the kit in motion/.

The voice is made first and sets the length of every scene. The first frame shows
the whole question, because it is also the thumbnail."""

import datetime
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import channels
from voice import concatenate_audio_segments, generate_segment_voiceovers, get_audio_duration

ROOT = Path(__file__).resolve().parent.parent
MOTION = ROOT / "motion"
OUT = ROOT / "generated"
CH = channels.current()
GUESS = 1.8        # seconds to guess after the question is read
PAD = 0.35         # breath after each line
SHORTEST = 2.2


def trim(path):
    """Cut the silence that voice services leave around a line. Returns (path, seconds)."""
    tight = path.with_name(f"{path.stem}_tight.wav")
    edge = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-af",
                    f"{edge},areverse,{edge},areverse", str(tight)], check=True)
    seconds = get_audio_duration(tight) or 0
    if seconds < 0.3:
        raise SystemExit("A voice line is empty. Nothing will be posted.")
    return tight, seconds


def build_scenes(topic, durations):
    """durations: seconds of speech for the quiz, the reveal, each point and the CTA."""
    quiz = topic["quiz"]
    times = [round(max(SHORTEST, d + PAD), 3) for d in durations]
    times[0] = round(max(3.0, durations[0] + GUESS), 3)
    scenes = [
        {"kind": "quiz", "question": quiz["question"], "options": quiz["options"], "guess": GUESS},
        {"kind": "reveal", "answer": quiz["answer"], "text": quiz["reveal"]},
    ]
    scenes += [{"kind": "point", "text": text, "visual": visual}
               for text, visual in zip(topic["points"], topic["visuals"])]
    scenes.append({"kind": "cta", "text": topic["cta"]})
    if len(scenes) != len(times):
        raise ValueError(f"{len(scenes)} scenes but {len(times)} voice parts")
    for scene, seconds in zip(scenes, times):
        scene["dur"] = seconds
    return scenes


def main():
    topic = json.loads((OUT / "ai_topic.json").read_text())
    with tempfile.TemporaryDirectory() as folder:
        parts = generate_segment_voiceovers(
            {"hook": topic["quiz"]["question"], "title": topic["quiz"]["reveal"],
             "points": topic["points"], "cta": topic["cta"]}, Path(folder))
        if not parts or any(path is None for path, _ in parts):
            raise SystemExit("Part of the voice is missing. Nothing will be posted.")
        parts = [trim(path) for path, _ in parts]
        scenes = build_scenes(topic, [seconds for _, seconds in parts])
        joined = concatenate_audio_segments(parts, [s["dur"] for s in scenes], Path(folder) / "joined.mp3")
        if not joined:
            raise SystemExit("The voice parts could not be joined.")
        public = MOTION / "public"
        public.mkdir(exist_ok=True)
        voice = public / "voice.mp3"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(joined), "-af",
                        "loudnorm=I=-14:TP=-2:LRA=7", "-ar", "48000", "-b:a", "192k", str(voice)], check=True)

    props = {"scenes": scenes, "audio": "voice.mp3", "handle": CH.handle, "source": topic.get("source_name"),
             "sourceWord": CH.source_word, "host": CH.host, "lang": CH.lang}
    props_file = OUT / "motion_props.json"
    props_file.write_text(json.dumps(props, ensure_ascii=False, indent=2))
    video = OUT / f"reel_{CH.name}_{datetime.date.today():%Y%m%d}.mp4"
    command = [shutil.which("npx") or "npx", "remotion", "render", "src/index.jsx", "Reel", str(video),
               f"--props={props_file}", "--crf=20", "--log=error"]
    if os.environ.get("REMOTION_BROWSER"):
        command.append(f"--browser-executable={os.environ['REMOTION_BROWSER']}")
    subprocess.run(command, cwd=MOTION, check=True, timeout=1500)

    thumbnail = OUT / "thumbnail_motion.jpg"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-frames:v", "1", "-q:v", "2",
                    str(thumbnail)], check=True)
    keep = ("youtube_title", "youtube_description", "youtube_tags", "youtube_hashtags",
            "engagement_comment", "hook", "source_url", "caption")
    meta = {key: topic.get(key) for key in keep}
    meta.update(video_path=str(video), thumbnail_path=str(thumbnail), topic_id=topic["id"],
                topic_title=topic["title"], style="motion-quiz",
                generated_at=datetime.datetime.now().isoformat())
    (OUT / "latest_reel_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    print(f"Rendered {video.name}: {sum(s['dur'] for s in scenes):.1f}s, {len(scenes)} scenes")


if __name__ == "__main__":
    main()
