import copy
import datetime
import json
import subprocess

import pytest

import ai_content_generator as gen
import channels
import check_reel
import fact_check as fc
import fetch_analytics as fa
import news_sources as ns
import render_motion as rm
import voice
import zernio_client as zc

ARTICLE = (
    "Acme released a coding assistant called Bolt on Tuesday. The company says Bolt can review 40 files at once. "
    "Bolt is available today for paying customers in the United States. A free version is planned for next year. "
    "Acme says it does not train on customer code. Early testers reported slower replies on large projects."
)
STORY = {"title": "Acme ships Bolt", "url": "https://news.example/bolt", "source": "Example News", "summary": "s",
         "published": datetime.datetime(2026, 12, 23, tzinfo=datetime.timezone.utc), "body": ""}


@pytest.fixture
def draft():
    return {
        "topic_title": "Acme Launches Bolt For Coders",
        "quiz": {"question": "How many files can Bolt review together?", "options": ["4", "40", "400"], "answer": "40",
                 "reveal": "Acme says Bolt reviews 40 files together",
                 "evidence": "The company says Bolt can review 40 files at once."},
        "points": [
            {"text": "Paying US customers can use it now", "visual": {"type": "icon", "icon": "code"},
             "evidence": "Bolt is available today for paying customers in the United States."},
            {"text": "Acme plans a free version next year", "evidence": "A free version is planned for next year.",
             "visual": {"type": "compare", "before": "Paid today", "after": "Free planned"}},
            {"text": "Testers saw slower replies on big projects", "visual": {"type": "number", "value": "40", "label": "files at once"},
             "evidence": "Early testers reported slower replies on large projects."},
        ],
        "cta": "Save this for later", "caption": "Bolt is here.", "thumbnail_text": "Meet Bolt",
        "youtube_title": "Acme Bolt explained", "youtube_description": "What Bolt does.",
        "engagement_comment": "Would you try it?", "hashtags": "#AI",
    }


def test_good_draft_passes(draft):
    assert fc.rule_problems(draft, ARTICLE, ["Why AI Just Entered Your CRM"]) == []


@pytest.mark.parametrize("change, expected", [
    (lambda d: d["quiz"].update(reveal="Bolt can review 400 files together"), "numbers"),
    (lambda d: d.update(caption="It is nine times faster"), "numbers"),
    (lambda d: d["quiz"].update(evidence="Bolt can replace every developer on your team."), "exact quote"),
    (lambda d: d["points"][0].update(evidence=""), "exact quote"),
    (lambda d: d["quiz"].update(reveal="Acme just killed code review"), "hype"),
    (lambda d: d["points"].pop(), "exactly 3"),
    (lambda d: d.update(topic_title="Why AI Just Entered Your Code"), "opens like"),
    (lambda d: d.update(youtube_description=None), "missing"),
    (lambda d: d.update(caption=ARTICLE[:180]), "copies"),
    (lambda d: d["quiz"].update(answer="41"), "exactly one of its options"),
    (lambda d: d["quiz"].update(options=["40", "40"]), "the same"),
    (lambda d: d.pop("quiz"), "quiz is missing"),
    (lambda d: d["points"][2]["visual"].update(value="90"), "numbers"),
    (lambda d: d["points"][1]["visual"].update(after="a label that is far too long"), "format"),
    (lambda d: d["points"][0].update(visual=None), "format"),
    (lambda d: [p.update(visual={"type": "icon", "icon": "bolt"}) for p in d["points"]], "different kinds"),
])
def test_bad_drafts_are_rejected(draft, change, expected):
    change(draft)
    assert expected in " ".join(fc.rule_problems(draft, ARTICLE, ["Why AI Just Entered Your CRM"]))


@pytest.mark.parametrize("reply", [{}, [], {"verdict": "fail"}, {"verdict": "pass", "problems": ["x"]}, {"verdict": "PASS?"}])
def test_only_a_clear_pass_counts(reply):
    assert fc.parse_review(reply)


def test_clear_pass():
    assert fc.parse_review({"verdict": "pass", "problems": []}) == []


def run_drafts(monkeypatch, replies):
    calls = []

    def fake(client, model, prompt, max_tokens):
        calls.append((model, prompt))
        return copy.deepcopy(replies[len(calls) - 1])
    monkeypatch.setattr(gen, "ask_json", fake)
    return gen.write_checked_draft(None, STORY, ARTICLE, [], ""), calls


def test_rejected_draft_is_rewritten_with_the_reason(monkeypatch, draft):
    result, calls = run_drafts(monkeypatch, [draft, {"verdict": "fail", "problems": ["hook overstates"]},
                                             draft, {"verdict": "pass", "problems": []}])
    assert result == draft and "hook overstates" in calls[2][1] and draft["cta"] in calls[2][1]


def test_story_is_dropped_after_four_failures(monkeypatch, draft):
    no = {"verdict": "fail", "problems": ["wrong"]}
    assert run_drafts(monkeypatch, [draft, no] * 4)[0] is None


def test_nothing_is_written_when_no_draft_passes(monkeypatch, tmp_path):
    out = tmp_path / "ai_topic.json"
    out.write_text("old")
    monkeypatch.setattr(gen, "OUTPUT", out)
    monkeypatch.setattr(gen, "ANTHROPIC_API_KEY", "x")
    monkeypatch.setattr(gen, "fetch_stories", lambda log: [STORY])
    monkeypatch.setattr(gen, "fetch_article_text", lambda s, log: ARTICLE)
    monkeypatch.setattr(gen, "rank_stories", lambda c, s, p: s)
    monkeypatch.setattr(gen, "write_checked_draft", lambda *a: None)
    with pytest.raises(SystemExit):
        gen.main()
    assert not out.exists()


def test_topic_credits_the_source(draft):
    topic = gen.build_topic(draft, STORY)
    assert "Source: Example News" in topic["caption"] and STORY["url"] in topic["youtube_description"]
    assert topic["points"][0] == "Paying US customers can use it now"


RSS = """<rss><channel><item><title>A &amp; B</title><link>https://x.example/a</link>
<pubDate>Tue, 22 Dec 2026 21:13:30 +0000</pubDate><description>&lt;p&gt;Hi&lt;/p&gt;</description></item>
<item><title>No date</title><link>https://x.example/b</link></item></channel></rss>"""
ATOM = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>C</title>
<link rel="alternate" href="https://x.example/c"/><published>2026-12-22T10:00:00Z</published></entry></feed>"""


def test_feeds():
    assert [(s["title"], s["summary"]) for s in ns.parse_feed(RSS, "X")] == [("A & B", "Hi")]
    assert ns.parse_feed(ATOM, "Y")[0]["url"] == "https://x.example/c"


def test_article_text_ignores_scripts_and_menus():
    text = ns.html_to_text("<nav><p>Menu item that is long enough to be kept</p></nav><script>var a</script>"
                           "<p>This sentence is long enough to be <b>kept</b> by the reader.</p>")
    assert text == "This sentence is long enough to be kept by the reader."


def test_metrics_match_on_the_original_zernio_id():
    posts = [{"date": "2026-12-20", "instagram_post_id": "orig1"}]
    records = [{"_id": "analytics9", "latePostId": "orig1", "analytics": {"views": 0, "likes": 3}}]
    assert fa.merge(records, posts, "instagram") == 1
    assert posts[0]["instagram_metrics"]["views"] == 0 and posts[0]["instagram_metrics"]["likes"] == 3


def test_platform_metrics_are_preferred_and_empty_is_none():
    record = {"analytics": {"views": 99}, "platformAnalytics": [{"platform": "youtube", "analytics": {"views": 7}}]}
    assert fa.extract_metrics(record, "youtube")["views"] == 7
    assert fa.extract_metrics({"analytics": {}}, "youtube") is None


class Reply:
    def __init__(self, status, body):
        self.status_code, self.body, self.text = status, body, json.dumps(body)

    def json(self):
        return self.body


def post_with(monkeypatch, replies):
    keys = []

    def fake(url, headers, json, timeout):
        keys.append(headers["Idempotency-Key"])
        reply = replies[len(keys) - 1]
        if isinstance(reply, Exception):
            raise reply
        return reply
    monkeypatch.setattr(zc.requests, "post", fake)
    monkeypatch.setattr(zc.time, "sleep", lambda s: None)
    return lambda: zc.create_post({}, "k1"), keys


def test_a_timeout_retries_with_the_same_key(monkeypatch):
    send, keys = post_with(monkeypatch, [zc.requests.Timeout("slow"), Reply(200, {"post": {"_id": "p1"}})])
    assert send() == "p1" and keys == ["k1", "k1"]


def test_duplicate_returns_the_existing_post(monkeypatch):
    send, _ = post_with(monkeypatch, [Reply(409, {"details": {"existingPostId": "p0"}})])
    assert send() == "p0"


@pytest.mark.parametrize("reply", [Reply(400, {}), Reply(201, {}), Reply(207, {"post": {"_id": "p", "status": "failed"}})])
def test_a_refused_post_is_an_error_and_not_retried(monkeypatch, reply):
    send, keys = post_with(monkeypatch, [reply])
    with pytest.raises(zc.PostRejected):
        send()
    assert len(keys) == 1


def test_already_posted_today(tmp_path):
    path = tmp_path / "h.json"
    path.write_text(json.dumps({"posts": [{"date": str(datetime.date.today()), "instagram_post_id": "a"}]}))
    assert zc.already_posted("instagram", path) and not zc.already_posted("youtube", path)


@pytest.mark.parametrize("sound, expected", [("sine=frequency=300", ""), ("anullsrc=r=44100", "silent"), (None, "no sound")])
def test_video_check(tmp_path, sound, expected):
    out = tmp_path / "v.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=blue:s=1080x1920:r=5"]
    cmd += ["-f", "lavfi", "-i", sound, "-c:a", "aac"] if sound else []
    subprocess.run(cmd + ["-t", "13", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(out)], check=True)
    problems = " ".join(check_reel.video_problems(out))
    assert (expected in problems) if expected else problems == ""


def test_wrong_quiz_options_may_hold_other_numbers_but_reach_the_checker(draft):
    assert fc.rule_problems(draft, ARTICLE, []) == []
    assert "4 / 40 / 400" in fc.review_prompt(draft, ARTICLE, STORY)


def test_scenes_follow_the_voice(draft):
    topic = gen.build_topic(draft, STORY)
    scenes = rm.build_scenes(topic, [3.0, 2.5, 3.0, 1.0, 3.0, 1.2])
    assert [s["kind"] for s in scenes] == ["quiz", "reveal", "point", "point", "point", "cta"]
    assert scenes[0]["dur"] == 3.0 + rm.GUESS and scenes[3]["dur"] == rm.SHORTEST
    assert scenes[2]["visual"] == {"type": "icon", "icon": "code"}
    assert sorted(scenes[0]["options"]) == ["4", "40", "400"]
    with pytest.raises(ValueError):
        rm.build_scenes(topic, [1.0])


def test_silence_around_a_line_is_cut(tmp_path):
    padded = tmp_path / "line.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=1",
                    "-af", "adelay=600,apad=pad_dur=1.5", str(padded)], check=True)
    _, seconds = rm.trim(padded)
    assert 0.9 < seconds < 1.3


# ---- the Hindi channel
@pytest.fixture
def hindi(monkeypatch):
    monkeypatch.setenv("CHANNEL", "satyamevajeyta")
    lines = ["एक्मे ने बोल्ट नाम का नया सहायक बनाया है", "कंपनी कहती है कि यह 40 फ़ाइलें साथ जाँचता है", "अमेरिका के ग्राहक इसे आज से ले सकते हैं",
             "मुफ़्त रूप अगले साल लाने की योजना है", "बड़े काम में जवाब धीमे मिले, ऐसा जाँचने वालों ने बताया"]
    quotes = ["Acme released a coding assistant called Bolt on Tuesday.", "The company says Bolt can review 40 files at once.",
              "Bolt is available today for paying customers in the United States.", "A free version is planned for next year.",
              "Early testers reported slower replies on large projects."]
    visuals = [{"type": "icon", "icon": "star"}, {"type": "number", "value": "४०", "label": "फ़ाइलें एक साथ"}, {"type": "icon", "icon": "globe"},
               {"type": "compare", "before": "अभी पैसे देकर", "after": "मुफ़्त की योजना"}, {"type": "icon", "icon": "clock"}]
    return {"topic_title": "बोल्ट कैसे करता है जाँच", "cta": "ऐसी और कहानियाँ रोज़ देखिए", "caption": "बोल्ट की कहानी", "thumbnail_text": "कितनी फ़ाइलें",
            "quiz": {"question": "बोल्ट एक साथ कितनी फ़ाइलें जाँच सकता है?", "options": ["4", "40", "400"], "answer": "40",
                     "reveal": "कंपनी के अनुसार बोल्ट 40 फ़ाइलें साथ जाँचता है", "evidence": quotes[1]},
            "points": [{"text": t, "evidence": q, "visual": v} for t, q, v in zip(lines, quotes, visuals)],
            "youtube_title": "बोल्ट की पूरी कहानी", "youtube_description": "बोल्ट क्या करता है।", "engagement_comment": "आपको क्या लगता है?", "hashtags": "#ज्ञान"}


def test_hindi_draft_passes_with_five_points(hindi):
    assert fc.rule_problems(hindi, ARTICLE, []) == []


@pytest.mark.parametrize("change, expected", [
    (lambda d: d["points"][0].update(text="Acme ne naya sahayak banaya"), "Devanagari"),
    (lambda d: d["points"][2].update(text="यह ५० देशों में मिलता है"), "not in the article: 50"),
    (lambda d: d["points"].pop(), "exactly 5"),
    (lambda d: d["points"][0]["visual"].update(icon="code"), "format"),
    (lambda d: d.update(caption="यह सब कुछ बदल देगा"), "hype"),
])
def test_bad_hindi_drafts_are_rejected(hindi, change, expected):
    change(hindi)
    assert expected in " ".join(fc.rule_problems(hindi, ARTICLE, []))


def test_repeated_hindi_title_is_caught(hindi):
    assert "opens like" in " ".join(fc.rule_problems(hindi, ARTICLE, ["बोल्ट कैसे करता है काम"]))


def test_hindi_survives_the_voice_cleaner():
    assert voice.strip_emoji("नमस्ते 🙏 ₹40") == "नमस्ते  ₹40"


YT = [{"_id": "6a6461da542d8bc5a6f13fa9", "platform": "youtube", "username": "whatever"},
      {"_id": "sat1", "platform": "youtube", "username": "@satyamevajeytanewindia", "displayName": "Satyamevajeyta New India"},
      {"_id": "katha", "platform": "youtube", "displayName": "Katha Darbar"}]


def test_each_channel_finds_only_its_own_account(monkeypatch):
    assert channels.pick_account(YT, "youtube") == "6a6461da542d8bc5a6f13fa9"
    monkeypatch.setenv("CHANNEL", "satyamevajeyta")
    assert channels.pick_account(YT, "youtube") == "sat1"
    for wrong in (YT[:1], YT[::2], [], YT + [dict(YT[1], _id="sat2")]):
        with pytest.raises(LookupError):
            channels.pick_account(wrong, "youtube")


def test_channels_keep_separate_history(monkeypatch):
    first = channels.current().history
    monkeypatch.setenv("CHANNEL", "satyamevajeyta")
    assert channels.current().history != first
