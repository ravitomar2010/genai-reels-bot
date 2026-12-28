# Story shorts (test style)

A second, separate style modelled on everyday-India explainers: a two-line Hinglish hook, a phone screen drawn in code, a flow diagram that builds line by line, and word-by-word captions.

- Each video is one JSON file in `stories/`. In `lines`, `text` is the on-screen Hinglish caption and `say` is what the voice reads (Devanagari with English tech words, which Hindi voices read more naturally than Roman Hinglish). `nodes[].at` is the line on which each diagram box appears. `scene` is an optional phone screen drawn in code (`sms`, `feed` or `call`), so nothing costs money.
- `python3 scripts/render_story.py stories/fraud_sms.json out.mp4` renders one video; `--silent` skips voice and image for a quick layout check.
- The **Story shorts preview** workflow renders every story with an edge-tts Hindi voice (`STORY_VOICE`) and uploads the videos as the `story-shorts` artifact.

It posts nothing and is not scheduled. The daily reel is unchanged.
