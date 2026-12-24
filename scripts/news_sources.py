"""Recent AI stories from publisher RSS feeds, with the article text needed to
check claims. Headlines alone are never enough to write a reel from."""

import datetime
import html
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser

import requests

FEEDS = {
    "TechCrunch": "https://techcrunch.com/category/artificial-intelligence/feed/",
    "The Verge": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
    "Ars Technica": "https://arstechnica.com/ai/feed/",
    "MIT Technology Review": "https://www.technologyreview.com/topic/artificial-intelligence/feed",
    "OpenAI": "https://openai.com/news/rss.xml",
    "Google": "https://blog.google/technology/ai/rss/",
}
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; genai-reels-bot/2.0)"}
MAX_AGE_HOURS = 72
MIN_ARTICLE_CHARS = 800
MAX_ARTICLE_CHARS = 14000
ATOM = "{http://www.w3.org/2005/Atom}"
CONTENT = "{http://purl.org/rss/1.0/modules/content/}encoded"


class _Paragraphs(HTMLParser):
    SKIP = {"script", "style", "nav", "footer", "aside", "form", "noscript"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.inside = False
        self.current = []
        self.out = []

    def _flush(self):
        text = re.sub(r"\s+", " ", "".join(self.current)).strip()
        if len(text) > 30:
            self.out.append(text)
        self.current = []

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag in ("p", "li", "h2", "h3"):
            self._flush()
            self.inside = True

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in ("p", "li", "h2", "h3"):
            self._flush()
            self.inside = False

    def handle_data(self, data):
        if self.inside and not self.skip:
            self.current.append(data)


def html_to_text(markup):
    parser = _Paragraphs()
    parser.feed(markup or "")
    parser.close()
    parser._flush()
    return "\n".join(dict.fromkeys(parser.out))


def _plain(markup):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(markup or ""))).strip()


def _parse_date(value):
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        try:
            parsed = datetime.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.timezone.utc)
    return parsed


def parse_feed(xml_text, source):
    """Read RSS 2.0 or Atom. Items without a link or a date are dropped."""
    root = ET.fromstring(xml_text)
    stories = []
    for item in root.iter("item"):
        stories.append({
            "title": _plain(item.findtext("title")),
            "url": (item.findtext("link") or "").strip(),
            "published": _parse_date(item.findtext("pubDate")),
            "summary": _plain(item.findtext("description"))[:400],
            "body": html_to_text(item.findtext(CONTENT)),
            "source": source,
        })
    for entry in root.iter(f"{ATOM}entry"):
        link = next((l.get("href") for l in entry.findall(f"{ATOM}link")
                     if l.get("rel", "alternate") == "alternate"), "")
        stories.append({
            "title": _plain(entry.findtext(f"{ATOM}title")),
            "url": (link or "").strip(),
            "published": _parse_date(entry.findtext(f"{ATOM}published")
                                     or entry.findtext(f"{ATOM}updated")),
            "summary": _plain(entry.findtext(f"{ATOM}summary"))[:400],
            "body": html_to_text(entry.findtext(f"{ATOM}content")),
            "source": source,
        })
    return [s for s in stories if s["title"] and s["url"].startswith("https://") and s["published"]]


def fetch_stories(now=None, log=print):
    """All stories from the last MAX_AGE_HOURS, newest first."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    cutoff = now - datetime.timedelta(hours=MAX_AGE_HOURS)
    found, seen = [], set()
    for source, url in FEEDS.items():
        try:
            response = requests.get(url, headers=HEADERS, timeout=20)
            response.raise_for_status()
            stories = parse_feed(response.content, source)
        except Exception as error:
            log(f"  {source}: feed unavailable ({error})")
            continue
        fresh = [s for s in stories if cutoff <= s["published"] <= now + datetime.timedelta(hours=1)]
        log(f"  {source}: {len(fresh)} recent of {len(stories)}")
        for story in fresh:
            if story["url"] not in seen:
                seen.add(story["url"])
                found.append(story)
    return sorted(found, key=lambda s: s["published"], reverse=True)


def fetch_article_text(story, log=print):
    """Full article text, or "" when there is not enough to check facts against."""
    text = story.get("body", "")
    try:
        response = requests.get(story["url"], headers=HEADERS, timeout=25)
        response.raise_for_status()
        page = html_to_text(response.text)
        text = page if len(page) > len(text) else text
    except Exception as error:
        log(f"  Article page unavailable ({error})")
    return text[:MAX_ARTICLE_CHARS] if len(text) >= MIN_ARTICLE_CHARS else ""


if __name__ == "__main__":
    import sys
    recent = fetch_stories()
    readable = [s for s in recent[:8] if fetch_article_text(s)]
    print(f"{len(recent)} recent stories; {len(readable)} of the newest {min(8, len(recent))} are readable")
    sys.exit(0 if len(readable) >= 2 else 1)
