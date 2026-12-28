# Story shorts (test style)

A second, separate style modelled on everyday-India explainers: a two-line Hinglish hook, a phone screen drawn in code, a flow diagram that builds line by line, and word-by-word captions.

- Each video is one JSON file in `stories/`. In `lines`, `text` is the on-screen Hinglish caption and `say` is what the voice reads (Devanagari with English tech words, which Hindi voices read more naturally than Roman Hinglish). `nodes[].at` is the line on which each diagram box appears. `scene` is an optional phone screen drawn in code (`sms`, `feed`, `call`, `code`, `options` or `card`), so nothing costs money.
- `python3 scripts/render_story.py stories/fraud_sms.json out.mp4` renders one video; `--silent` skips voice and image for a quick layout check.
- The **Story shorts preview** workflow renders every story with an edge-tts Hindi voice (`STORY_VOICE`) and uploads the videos as the `story-shorts` artifact.

It posts nothing and is not scheduled. The daily reel is unchanged.

Everything moves: the phone screen animates (messages slide in, reels scroll, the waveform and timer run, code types itself), arrows draw themselves, boxes pop in and their numbers count up, captions highlight word by word, the hook gets a highlighter swipe, the background drifts and the camera pushes in slowly. A progress bar runs along the top.

## Game scenes (characters)

A story can use `"scene": {"type": "game", "world": "bulbs" | "metro", "acts": [...]}`.
The stage stays on screen for the whole reel, and a cartoon character drawn with
pygame acts out each line: `acts[i]` is what happens while line `i` is spoken.
See `scripts/game_scene.py` for the worlds and the acts each one knows.

## 3D scenes (Blender)

`"scene": {"type": "blender", "world": "bulbs_qa", "acts": [...]}` renders the stage as
a real 3D scene with Blender's free Python module (`pip install bpy`, Python 3.13):
modelled rooms, lights and shadows, a character and a moving camera, rendered with
Cycles on the CPU. Labels, speech bubbles, the 3-2-1 countdown and confetti are drawn
on top by `scripts/overlay3d.py`. `STORY_3D_SCALE` (default 0.66) and
`STORY_3D_SAMPLES` (default 8) trade quality for render time. The preview workflow
can render only some stories: run it with `stories` set to a glob such as `puzzle_bulbs_qa`.
