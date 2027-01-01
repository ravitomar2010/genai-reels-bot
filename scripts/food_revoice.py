#!/usr/bin/env python3
"""Record some lines again (a pronunciation fix) and fit them to the planned timing, so the
rendered frames still match. usage: food_revoice.py stories/x.json plan 0,1,2"""
import asyncio
import json
import subprocess
import sys
from pathlib import Path

import edge_tts

import render_story as R
from voice import get_audio_duration


async def speak(text, out):
    for k in range(6):
        try:
            await edge_tts.Communicate(text, R.STORY_VOICE, rate="+6%").save(str(out))
            return
        except Exception as e:
            print("retry", k, type(e).__name__)
            await asyncio.sleep(3 * (k + 1))
    raise SystemExit(f"no voice for {out}")


def main(spec, plan, which):
    spec, plan = json.loads(Path(spec).read_text(encoding="utf-8")), Path(plan)
    durs = json.loads((plan / "durations.json").read_text())
    for i in map(int, which.split(",")):
        clip, raw = plan / f"line{i}.mp3", plan / f"raw{i}.mp3"
        asyncio.run(speak(spec["lines"][i]["say"], raw))
        R._trim_silence(raw)
        have, want = get_audio_duration(raw), durs[i] - R.clips_pause(spec, i)
        f = max(.88, min(1.15, have / want))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af", f"atempo={f:.4f}", str(clip)], check=True)
        print(f"line {i}: {have:.2f} s fitted to {want:.2f} s (x{f:.3f})")
    R.join_voice([plan / f"line{i}.mp3" for i in range(len(durs))], durs, plan / "voice.m4a")


if __name__ == "__main__":
    main(*sys.argv[1:4])
