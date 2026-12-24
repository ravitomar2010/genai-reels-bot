#!/usr/bin/env python3
"""Shared Zernio API helpers used by post_reel.py and post_youtube.py."""

import time, os, requests

import channels

ZERNIO_KEY  = os.environ.get("ZERNIO_API_KEY", "")
ZERNIO_BASE = "https://zernio.com/api/v1"
HEADERS     = {"Authorization": f"Bearer {ZERNIO_KEY}", "Content-Type": "application/json"}

MAX_RETRIES = 3
RETRY_DELAY = 5


def log(msg): print(msg, flush=True)


def _retry(fn, description):
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return fn()
        except Exception as e:
            log(f"  {description} attempt {attempt}/{MAX_RETRIES} failed: {e}")
            if attempt == MAX_RETRIES:
                raise
            time.sleep(RETRY_DELAY * attempt)


def get_account_id(platform: str) -> str:
    """The connected account of this channel for a platform. Raises LookupError when there is no clear match."""
    def _fetch():
        log(f"Fetching connected {platform} account...")
        r = requests.get(f"{ZERNIO_BASE}/accounts", headers=HEADERS, timeout=30)
        r.raise_for_status()
        accounts = r.json()
        if isinstance(accounts, dict):
            accounts = accounts.get("accounts") or accounts.get("data") or []
        return accounts

    aid = channels.pick_account(_retry(_fetch, f"Fetch {platform} account"), platform)
    log(f"  Found {platform} account: {aid}")
    return aid


def upload_video(video_path) -> str:
    """Upload video via Zernio presigned URL flow. Returns the public URL."""
    from pathlib import Path
    video_path = Path(video_path)

    def _get_presigned():
        log("Getting presigned upload URL...")
        r = requests.post(f"{ZERNIO_BASE}/media/presign",
                          headers=HEADERS,
                          json={"filename": video_path.name, "contentType": "video/mp4"},
                          timeout=30)
        r.raise_for_status()
        return r.json()

    data = _retry(_get_presigned, "Get presigned URL")
    upload_url = data.get("uploadUrl")
    public_url = data.get("publicUrl")
    log(f"Uploading {video_path.name} ({video_path.stat().st_size // 1024} KB)...")

    def _upload_file():
        with open(video_path, "rb") as f:
            up = requests.put(upload_url,
                              data=f.read(),
                              headers={"Content-Type": "video/mp4"},
                              timeout=300)
        log(f"  Upload HTTP {up.status_code}")
        up.raise_for_status()

    _retry(_upload_file, "Upload file")
    log(f"Upload complete: {public_url}")
    return public_url


def upload_image(image_path) -> str:
    """Upload a JPG/PNG via Zernio presigned URL flow. Returns the public URL."""
    from pathlib import Path
    image_path = Path(image_path)
    content_type = "image/png" if image_path.suffix.lower() == ".png" else "image/jpeg"

    def _get_presigned():
        log("Getting presigned image upload URL...")
        r = requests.post(f"{ZERNIO_BASE}/media/presign",
                          headers=HEADERS,
                          json={"filename": image_path.name, "contentType": content_type},
                          timeout=30)
        r.raise_for_status()
        return r.json()

    data = _retry(_get_presigned, "Get presigned image URL")
    upload_url = data.get("uploadUrl")
    public_url = data.get("publicUrl")
    log(f"Uploading {image_path.name} ({image_path.stat().st_size // 1024} KB)...")

    def _upload_file():
        with open(image_path, "rb") as f:
            up = requests.put(upload_url,
                              data=f.read(),
                              headers={"Content-Type": content_type},
                              timeout=60)
        log(f"  Upload HTTP {up.status_code}")
        up.raise_for_status()

    _retry(_upload_file, "Upload image")
    log(f"Image upload complete: {public_url}")
    return public_url


class PostRejected(RuntimeError):
    """Zernio answered clearly that the post did not go out. Do not retry."""


def _id_of(post):
    return post.get("_id") or post.get("id") or post.get("postId")


def create_post(body: dict, idempotency_key: str) -> str:
    """Publish once. The key makes a retry return the first post instead of
    creating a second one, so a timeout can never cause a double post."""
    headers = {**HEADERS, "Idempotency-Key": idempotency_key}
    last_error = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            r = requests.post(f"{ZERNIO_BASE}/posts", headers=headers, json=body, timeout=120)
        except requests.RequestException as e:
            last_error = f"network error: {e}"
        else:
            try:
                result = r.json()
            except ValueError:
                result = {}
            if r.status_code == 409:
                existing = (result.get("details") or {}).get("existingPostId")
                if existing:
                    log("  Already posted earlier; using the existing post")
                    return str(existing)
                last_error = "an earlier attempt is still being processed"
            elif r.status_code == 429 or r.status_code >= 500:
                last_error = f"HTTP {r.status_code}"
            elif r.status_code >= 400:
                raise PostRejected(f"Zernio refused the post: HTTP {r.status_code} {r.text[:300]}")
            else:
                post = result.get("post") or result
                if post.get("status") in ("failed", "partial"):
                    raise PostRejected(f"Zernio could not publish: {str(result.get('platformResults'))[:300]}")
                post_id = _id_of(post)
                if not post_id:
                    raise PostRejected("Zernio returned no post ID")
                return str(post_id)
        log(f"  Create post attempt {attempt}/{MAX_RETRIES} failed: {last_error}")
        if attempt < MAX_RETRIES:
            time.sleep(RETRY_DELAY * attempt * 2)
    raise RuntimeError(f"Create post failed: {last_error}")


def idempotency_key(platform: str, topic_title: str) -> str:
    import datetime, uuid
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"genai-reels-bot/{platform}/{datetime.date.today()}/{topic_title}"))


def already_posted(platform: str, history_path) -> bool:
    """True when today's post for this platform is already recorded."""
    import datetime, json
    from pathlib import Path
    if not Path(history_path).exists():
        return False
    with open(history_path) as f:
        posts = json.load(f).get("posts", [])
    today = str(datetime.date.today())
    return any(p.get("date") == today and p.get(f"{platform}_post_id") for p in posts)


def get_post_analytics(post_id: str) -> dict:
    """Metrics for one post, looked up by the Zernio ID saved when it was posted.
    Returns {} when Zernio has nothing for it yet."""
    r = requests.get(f"{ZERNIO_BASE}/analytics", headers=HEADERS, params={"postId": post_id}, timeout=30)
    if r.status_code in (202, 404, 424):
        return {}
    r.raise_for_status()
    data = r.json()
    return data if isinstance(data, dict) else {}


def get_analytics(platform: str = None, account_id: str = None, limit: int = 50) -> list:
    """Fetch recent post analytics from Zernio. Returns the raw list of records —
    exact field names per platform aren't fully documented, so callers should
    inspect entries defensively rather than assume a fixed schema."""
    def _fetch():
        params = {"limit": limit, "sortBy": "date", "source": "late"}
        if platform:
            params["platform"] = platform
        if account_id:
            params["accountId"] = account_id
        r = requests.get(f"{ZERNIO_BASE}/analytics", headers=HEADERS, params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
        if isinstance(data, dict):
            data = data.get("analytics") or data.get("posts") or data.get("data") or []
        return data

    return _retry(_fetch, f"Fetch analytics ({platform or 'all'})")


def record_post_history(topic_id, topic_title, hook, platform, post_id, history_path, source_url=None, style=None):
    """Append/update today's entry for this topic in the post-history log,
    recording which platform post IDs correspond to which topic so a later
    analytics pull can be matched back to specific hooks/topics."""
    import json, datetime
    from pathlib import Path

    history_path = Path(history_path)
    data = {"posts": []}
    if history_path.exists():
        with open(history_path) as f:
            data = json.load(f)

    today = str(datetime.date.today())
    entry = next((p for p in data["posts"] if p["topic_id"] == topic_id and p["date"] == today), None)
    if entry is None:
        entry = {"date": today, "topic_id": topic_id, "topic_title": topic_title, "hook": hook}
        data["posts"].append(entry)

    if style:
        entry["style"] = style
    if source_url:
        entry["source_url"] = source_url
    entry[f"{platform}_post_id"] = post_id
    entry.setdefault(f"{platform}_metrics", None)

    history_path.parent.mkdir(exist_ok=True, parents=True)
    with open(history_path, "w") as f:
        json.dump(data, f, indent=2)


if __name__ == "__main__":
    # Used by the workflow before any paid step: exit 0 when every platform of this channel is connected.
    import sys
    try:
        for name in channels.current().platforms:
            get_account_id(name)
    except LookupError as error:
        print(f"::warning::{error}")
        sys.exit(1)
