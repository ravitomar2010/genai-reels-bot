"""Everything that differs between the channels this bot runs.

The CHANNEL environment variable picks one. Each channel keeps its own history, so titles,
results and "already posted today" never mix."""

import os
import re
from pathlib import Path
from types import SimpleNamespace

BASE = Path(__file__).resolve().parent

CHANNELS = {
    "agentwave": dict(
        lang="en", handle="@agentwave.ai", host="robot", source_word="Source",
        platforms=("instagram", "youtube"), youtube_category="28",
        # Which connected Zernio accounts belong to this channel: by saved ID, or by name.
        account_ids=("6a410c979d9472faae1002e3", "6a6461da542d8bc5a6f13fa9"), account_name=r"agent\s*wave",
        history=BASE / "post_history.json", tracker=BASE / "topic_tracker.json",
        speaker="ritu", backup_voice="hi-IN-SwaraNeural",
        max_age_hours=72, points=3, extra_words=0, token_room=1,
        intro="@agentwave.ai, a short-video account about practical AI for developers and business professionals",
        prefer="Prefer concrete launches, research or changes that viewers can use or should know about, and variety of subject.",
        avoid="Avoid gossip, funding rounds, lawsuits, violence, politics, and medical or financial advice.",
        cta='"Save this for later" or "More daily on @agentwave.ai"', language_rules="- Plain English throughout.",
        icons=("phone", "shield", "chart", "code", "chat", "money", "clock", "globe", "lock", "bolt"),
        hashtags=("#AI", "#GenAI", "#ArtificialIntelligence", "#AITools", "#ChatGPT", "#Claude", "#LLM", "#PromptEngineering",
                  "#AIAgents", "#MachineLearning", "#TechTips", "#FutureOfAI", "#AIAutomation", "#DeepLearning", "#AIForBusiness"),
        feeds={
            "TechCrunch": "https://techcrunch.com/category/artificial-intelligence/feed/",
            "The Verge": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
            "Ars Technica": "https://arstechnica.com/ai/feed/",
            "MIT Technology Review": "https://www.technologyreview.com/topic/artificial-intelligence/feed",
            "OpenAI": "https://openai.com/news/rss.xml",
            "Google": "https://blog.google/technology/ai/rss/",
        }),
    "satyamevajeyta": dict(
        lang="hi", handle="Satyamevajeyta New India", host="elephant", source_word="स्रोत",
        # Facebook already has its own daily devotional posts, so this channel is YouTube only.
        platforms=("youtube",), youtube_category="27",
        account_ids=(), account_name=r"satyamev|सत्यमेव",
        history=BASE / "post_history_satyamevajeyta.json", tracker=BASE / "topic_tracker_satyamevajeyta.json",
        speaker="shubh", backup_voice="hi-IN-MadhurNeural",
        max_age_hours=168, points=5, extra_words=4, token_room=3,   # Hindi takes about three times the tokens
        intro="Satyamevajeyta New India, a Hindi short-video channel for Indian families: Indian science, space, wildlife, "
              "nature, history, culture and people doing good work",
        prefer="Prefer true stories set in India that make a family say \"I did not know that\": discoveries, animals, "
               "heritage, clever local solutions, inspiring people. Keep the tone warm and hopeful, and vary the subject.",
        avoid="Avoid politics, elections, crime, accidents, deaths, communal or religious claims, celebrity gossip, and medical or "
              "financial advice. This is not a devotional channel.",
        cta='"ऐसी और कहानियाँ रोज़ देखिए" or "यह कहानी घर पर सुनाइए"',
        language_rules="""- Every field except evidence, visual types, icon names, bg_prompt and youtube_tags is in Hindi, in Devanagari script. Write the simple spoken Hindi that a ten-year-old and a grandparent both follow. Short everyday English words such as "camera" are fine in Devanagari (कैमरा). No heavy Sanskritised words and no Hindi in Latin letters.
- The evidence quotes stay in the article's own language.
- Write figures with the digits 0-9, exactly as the article gives them. Do not convert million to lakh, or one unit to another. Write units as Hindi words (सेंटीमीटर, किलोमीटर, प्रतिशत), not cm or km.
- Together, the points tell the complete story in order: what was found or done, how, one surprising detail, why it matters, and what happens next or what we can learn. Introduce a person or thing before referring back to it. A viewer who never reads the article should feel nothing is missing.
- youtube_title is in Hindi and may end with 1 or 2 English search words. youtube_tags mix Hindi and English.""",
        icons=("leaf", "paw", "rocket", "book", "sun", "water", "heart", "star", "people", "monument", "globe", "clock", "chart", "bolt"),
        hashtags=("#हिंदी", "#भारत", "#रोचकतथ्य", "#ज्ञान", "#विज्ञान", "#Shorts", "#India", "#HindiFacts", "#IndianWildlife", "#Heritage"),
        feeds={
            "The Better India": "https://thebetterindia.com/feed",
            "Mongabay India": "https://india.mongabay.com/feed/",
            "The Hindu": "https://www.thehindu.com/sci-tech/science/feeder/default.rss",
            "Down To Earth": "https://www.downtoearth.org.in/feed",
        }),
}


def current():
    name = os.environ.get("CHANNEL") or "agentwave"
    if name not in CHANNELS:
        raise SystemExit(f"Unknown channel: {name}")
    return SimpleNamespace(name=name, **CHANNELS[name])


def pick_account(accounts, platform, channel=None):
    """The one connected account that belongs to this channel. Never guesses: posting to the
    wrong channel is worse than not posting."""
    channel = channel or current()

    def label(account):
        return " ".join(str(account.get(k) or "") for k in ("username", "displayName"))

    def account_id(account):
        return account.get("_id") or account.get("id") or account.get("accountId")

    mine = [a for a in accounts if a.get("platform") == platform]
    saved = [a for a in mine if account_id(a) in channel.account_ids]
    found = saved or [a for a in mine if re.search(channel.account_name, label(a), re.I)]
    if len(found) == 1:
        return account_id(found[0])
    names = ", ".join(label(a).strip() or "unnamed" for a in mine) or "none"
    raise LookupError(f"No single {platform} account for {channel.handle}. Connected {platform} accounts: {names}")
