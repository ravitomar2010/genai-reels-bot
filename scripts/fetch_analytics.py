#!/usr/bin/env python3
"""
Pull recent post performance from Zernio and merge it into post_history.json,
so ai_content_generator.py can see which topics and hooks actually worked.

Zernio lists analytics under its own analytics IDs. The ID we saved when posting
comes back as `latePostId`, so that is what records are matched on. Recent posts
missing from the list are looked up one by one.
"""

import datetime
import json
from pathlib import Path

from zernio_client import ZERNIO_KEY, get_account_id, get_analytics, get_post_analytics, log

HISTORY_PATH = Path(__file__).resolve().parent / "post_history.json"
PLATFORMS = ("instagram", "youtube")
LOOKBACK_DAYS = 45
MAX_SINGLE_LOOKUPS = 40


def _first(d, *keys):
    return next((d[k] for k in keys if isinstance(d, dict) and d.get(k) is not None), None)


def record_ids(record):
    """Every ID a record could be known by. Zernio's original post ID comes first."""
    return [str(record[k]) for k in ("latePostId", "postId", "_id", "id") if record.get(k)]


def extract_metrics(record, platform):
    """Return the metrics for one platform, or None when there are none yet."""
    source = None
    for key in ("platformAnalytics", "platforms"):
        for item in record.get(key) or []:
            if isinstance(item, dict) and item.get("platform") == platform:
                source = item.get("analytics") or item.get("metrics")
    source = source or record.get("analytics") or record.get("metrics")
    if not isinstance(source, dict):
        return None
    metrics = {
        "views":    _first(source, "views", "viewCount", "video_views", "impressions"),
        "likes":    _first(source, "likes", "likeCount"),
        "comments": _first(source, "comments", "commentCount"),
        "shares":   _first(source, "shares", "shareCount", "reposts"),
        "saves":    _first(source, "saves", "saveCount"),
    }
    return metrics if any(v is not None for v in metrics.values()) else None


def merge(records, posts, platform):
    """Write metrics into matching history entries. Returns how many matched."""
    by_id = {str(p[f"{platform}_post_id"]): p for p in posts if p.get(f"{platform}_post_id")}
    matched = 0
    for record in records:
        entry = next((by_id[i] for i in record_ids(record) if i in by_id), None)
        metrics = extract_metrics(record, platform) if entry else None
        if metrics:
            entry[f"{platform}_metrics"] = metrics
            entry[f"{platform}_metrics_date"] = str(datetime.date.today())
            matched += 1
    return matched


def update_platform(platform, posts):
    try:
        records = get_analytics(platform=platform, account_id=get_account_id(platform), limit=50)
    except Exception as e:
        log(f"  {platform}: list unavailable ({e})")
        records = []
    matched = merge(records, posts, platform)

    today = str(datetime.date.today())
    oldest = str(datetime.date.today() - datetime.timedelta(days=LOOKBACK_DAYS))
    missing = [p for p in posts if p.get(f"{platform}_post_id") and p["date"] >= oldest
               and p.get(f"{platform}_metrics_date") != today]
    looked_up = 0
    for entry in missing[-MAX_SINGLE_LOOKUPS:]:
        try:
            metrics = extract_metrics(get_post_analytics(entry[f"{platform}_post_id"]), platform)
        except Exception as e:
            log(f"  {platform}: single lookup stopped ({e})")
            break
        if metrics:
            entry[f"{platform}_metrics"] = metrics
            entry[f"{platform}_metrics_date"] = today
            looked_up += 1
    log(f"  {platform}: {len(records)} records, {matched} matched, {looked_up} more looked up")
    return matched + looked_up


def main():
    if not ZERNIO_KEY:
        raise EnvironmentError("ZERNIO_API_KEY secret not set in GitHub repo settings")
    if not HISTORY_PATH.exists():
        log("No post history yet.")
        return
    with open(HISTORY_PATH) as f:
        history = json.load(f)
    posts = history.get("posts", [])
    if not posts:
        log("No tracked posts yet.")
        return

    log("=== Fetching Zernio analytics ===")
    total = sum(update_platform(platform, posts) for platform in PLATFORMS)
    with open(HISTORY_PATH, "w") as f:
        json.dump(history, f, indent=2)
    if total == 0:
        print("::warning::No performance numbers matched any tracked post")


if __name__ == "__main__":
    main()
