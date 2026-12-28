import json
from pathlib import Path

import pytest

import render_story as rs

STORIES = sorted((Path(__file__).resolve().parent.parent / "stories").glob("*.json"))


@pytest.mark.parametrize("path", STORIES, ids=lambda p: p.stem)
def test_story_specs_are_valid(path):
    assert rs.validate(json.loads(path.read_text(encoding="utf-8"))) == []


def test_validate_flags_problems():
    spec = json.loads(STORIES[0].read_text(encoding="utf-8"))
    spec["nodes"][0]["at"] = 99
    spec["lines"][0]["say"] = ""
    problems = rs.validate(spec)
    assert any("node 0" in p for p in problems) and any("line 0" in p for p in problems)


def test_timeline_adds_pauses():
    tl, total = rs.timeline([1.0, 2.0])
    assert tl == [(0.0, 1.0), (1.0 + rs.GAP_S, 3.0 + rs.GAP_S)]
    assert total == pytest.approx(3.0 + 2 * rs.GAP_S + rs.TAIL_S)


def test_count_up_skips_labels():
    import render_story as r
    assert r.count_up("Jalta = S2", 0.3) == "Jalta = S2"
    assert r.count_up("24 steps", 0.5) == "12 steps"


def test_game_scene_checks_acts():
    spec = json.loads((Path(__file__).resolve().parent.parent / "stories" / "puzzle_bulbs_answer.json").read_text(encoding="utf-8"))
    assert rs.validate(spec) == []
    spec["scene"]["acts"] = spec["scene"]["acts"][:-1]
    assert any("one act per line" in p for p in rs.validate(spec))
    spec["scene"]["acts"] = ["fly"] * len(spec["lines"])
    assert any("unknown acts" in p for p in rs.validate(spec))
