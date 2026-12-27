"""YouTube keyword scraper service (YouTube Data API v3 primary + yt-dlp fallback)
with metadata filtering and status-preserving deduplication.
"""

from datetime import datetime, timedelta, timezone
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
import yt_dlp

from app.database import get_connection, utc_now_iso
from app.services.validator import normalize_email, validate_email

EMAIL_EXTRACT_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IGNORED_DOMAINS = {"example.com", "domain.com", "email.com", "sentry.io", "wixpress.com"}
IGNORED_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".mp4")

YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"


def extract_emails_from_text(text: str) -> List[str]:
    """Extract unique, plausible email addresses from a block of description text."""
    if not text:
        return []
    found: List[str] = []
    seen = set()
    for match in EMAIL_EXTRACT_RE.findall(text):
        cleaned = normalize_email(match).strip(".,;:!?()[]<>\"'")
        if not cleaned or cleaned in seen:
            continue
        domain = cleaned.rsplit("@", 1)[-1]
        if domain in IGNORED_DOMAINS or cleaned.endswith(IGNORED_EXTENSIONS):
            continue
        seen.add(cleaned)
        found.append(cleaned)
    return found


def passes_filters(
    subscribers: int,
    views: int,
    published_at: str,
    language: str,
    filters: Dict[str, Any],
) -> bool:
    """Return True if a scraped video/channel matches the user's filter criteria."""
    min_subs = int(filters.get("min_subscribers") or 0)
    max_subs = int(filters.get("max_subscribers") or 0)
    min_views = int(filters.get("min_views") or 0)
    within_days = int(filters.get("published_within_days") or 0)
    target_lang = (filters.get("language") or "").strip().lower()

    if min_subs > 0 and subscribers < min_subs:
        return False
    if max_subs > 0 and subscribers > max_subs:
        return False
    if min_views > 0 and views < min_views:
        return False

    if target_lang and language:
        if not language.lower().startswith(target_lang):
            return False

    if within_days > 0 and published_at:
        try:
            pub_dt = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
            cutoff = datetime.now(timezone.utc) - timedelta(days=within_days)
            if pub_dt < cutoff:
                return False
        except ValueError:
            pass

    return True


def scrape_via_youtube_api(
    keywords: str,
    api_key: str,
    max_results: int,
    filters: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Query YouTube Data API v3 for videos matching keywords and extract creator emails."""
    if not api_key.strip():
        raise ValueError("YouTube Data API v3 key is missing. Add it in Settings or switch to yt-dlp mode.")

    params: Dict[str, Any] = {
        "part": "snippet",
        "q": keywords,
        "type": "video",
        "maxResults": min(max_results, 50),
        "key": api_key.strip(),
    }
    within_days = int(filters.get("published_within_days") or 0)
    if within_days > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(days=within_days)
        params["publishedAfter"] = cutoff.strftime("%Y-%m-%dT%H:%M:%SZ")
    if filters.get("language"):
        params["relevanceLanguage"] = filters["language"].strip()[:2].lower()

    with httpx.Client(timeout=20.0) as client:
        search_resp = client.get(f"{YOUTUBE_API_BASE}/search", params=params)
        if search_resp.status_code != 200:
            detail = search_resp.json().get("error", {}).get("message", search_resp.text)
            raise RuntimeError(f"YouTube API error: {detail}")

        search_items = search_resp.json().get("items", [])
        if not search_items:
            return []

        video_ids = [item["id"]["videoId"] for item in search_items if item.get("id", {}).get("videoId")]
        channel_ids = list({item["snippet"]["channelId"] for item in search_items if item.get("snippet", {}).get("channelId")})

        # Fetch full video descriptions & view counts.
        videos_map: Dict[str, Dict[str, Any]] = {}
        if video_ids:
            v_resp = client.get(
                f"{YOUTUBE_API_BASE}/videos",
                params={"part": "snippet,statistics", "id": ",".join(video_ids), "key": api_key.strip()},
            )
            if v_resp.status_code == 200:
                for v in v_resp.json().get("items", []):
                    videos_map[v["id"]] = v

        # Fetch channel descriptions & subscriber counts.
        channels_map: Dict[str, Dict[str, Any]] = {}
        if channel_ids:
            c_resp = client.get(
                f"{YOUTUBE_API_BASE}/channels",
                params={"part": "snippet,statistics", "id": ",".join(channel_ids), "key": api_key.strip()},
            )
            if c_resp.status_code == 200:
                for c in c_resp.json().get("items", []):
                    channels_map[c["id"]] = c

    results: List[Dict[str, Any]] = []
    for item in search_items:
        vid = item.get("id", {}).get("videoId", "")
        cid = item.get("snippet", {}).get("channelId", "")
        v_data = videos_map.get(vid, {})
        c_data = channels_map.get(cid, {})

        v_snippet = v_data.get("snippet") or item.get("snippet", {})
        c_snippet = c_data.get("snippet") or {}
        v_stats = v_data.get("statistics") or {}
        c_stats = c_data.get("statistics") or {}

        subscribers = int(c_stats.get("subscriberCount") or 0)
        views = int(v_stats.get("viewCount") or 0)
        published_at = v_snippet.get("publishedAt") or ""
        language = v_snippet.get("defaultAudioLanguage") or v_snippet.get("defaultLanguage") or ""

        if not passes_filters(subscribers, views, published_at, language, filters):
            continue

        combined_text = f"{v_snippet.get('description', '')}\n{c_snippet.get('description', '')}"
        emails = extract_emails_from_text(combined_text)
        if not emails:
            continue

        results.append(
            {
                "email": emails[0],
                "creator_name": c_snippet.get("title") or v_snippet.get("channelTitle") or "",
                "channel_id": cid,
                "channel_url": f"https://www.youtube.com/channel/{cid}" if cid else "",
                "video_title": v_snippet.get("title") or "",
                "video_url": f"https://www.youtube.com/watch?v={vid}" if vid else "",
                "keyword": keywords,
                "subscribers": subscribers,
                "video_views": views,
                "published_at": published_at,
                "language": language,
            }
        )
    return results


def scrape_via_yt_dlp(
    keywords: str,
    max_results: int,
    filters: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Fallback no-API-key scraper using yt-dlp ytsearch."""
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "ignoreerrors": True,
        "extract_flat": False,
    }
    query = f"ytsearch{max_results}:{keywords}"
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(query, download=False)

    entries = (info or {}).get("entries") or []
    results: List[Dict[str, Any]] = []
    for entry in entries:
        if not entry:
            continue
        description = entry.get("description") or ""
        emails = extract_emails_from_text(description)
        if not emails:
            continue

        subscribers = int(entry.get("channel_follower_count") or 0)
        views = int(entry.get("view_count") or 0)
        upload_date = entry.get("upload_date") or ""
        published_at = ""
        if len(upload_date) == 8 and upload_date.isdigit():
            published_at = f"{upload_date[:4]}-{upload_date[4:6]}-{upload_date[6:8]}T00:00:00Z"

        language = entry.get("language") or ""
        if not passes_filters(subscribers, views, published_at, language, filters):
            continue

        cid = entry.get("channel_id") or ""
        vid = entry.get("id") or ""
        results.append(
            {
                "email": emails[0],
                "creator_name": entry.get("channel") or entry.get("uploader") or "",
                "channel_id": cid,
                "channel_url": entry.get("channel_url") or (f"https://www.youtube.com/channel/{cid}" if cid else ""),
                "video_title": entry.get("title") or "",
                "video_url": entry.get("webpage_url") or (f"https://www.youtube.com/watch?v={vid}" if vid else ""),
                "keyword": keywords,
                "subscribers": subscribers,
                "video_views": views,
                "published_at": published_at,
                "language": language,
            }
        )
    return results


def upsert_scraped_leads(
    leads_data: List[Dict[str, Any]],
    default_status: str = "New",
    db_path: Optional[Path] = None,
    check_mx: bool = True,
) -> Tuple[int, int]:
    """Insert new leads and deduplicate against existing email or channel_id.

    CRITICAL: Never overwrites an existing lead's status (e.g. Sent, Replied, Do Not Contact)
    when a creator re-appears in a later keyword search.
    Returns (new_count, duplicate_count).
    """
    new_count = 0
    duplicate_count = 0
    now = utc_now_iso()

    with get_connection(db_path) as conn:
        for item in leads_data:
            email = normalize_email(item.get("email", ""))
            if not email:
                continue
            channel_id = (item.get("channel_id") or "").strip()

            existing = conn.execute(
                "SELECT id FROM leads WHERE email = ? OR (channel_id != '' AND channel_id = ?)",
                (email, channel_id),
            ).fetchone()

            if existing:
                duplicate_count += 1
                # Enrich missing metadata without touching status, notes, or email.
                conn.execute(
                    """
                    UPDATE leads SET
                        subscribers = CASE WHEN subscribers = 0 THEN ? ELSE subscribers END,
                        video_views = CASE WHEN video_views = 0 THEN ? ELSE video_views END,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        int(item.get("subscribers") or 0),
                        int(item.get("video_views") or 0),
                        now,
                        existing["id"],
                    ),
                )
                continue

            email_status, suggestion = validate_email(email, check_mx=check_mx)
            conn.execute(
                """
                INSERT INTO leads (
                    email, creator_name, channel_id, channel_url, video_title, video_url,
                    keyword, subscribers, video_views, published_at, language,
                    status, email_status, email_suggestion, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    email,
                    item.get("creator_name", ""),
                    channel_id,
                    item.get("channel_url", ""),
                    item.get("video_title", ""),
                    item.get("video_url", ""),
                    item.get("keyword", ""),
                    int(item.get("subscribers") or 0),
                    int(item.get("video_views") or 0),
                    item.get("published_at", ""),
                    item.get("language", ""),
                    default_status,
                    email_status,
                    suggestion,
                    now,
                    now,
                ),
            )
            new_count += 1

    return new_count, duplicate_count
