"""YouTube keyword scrape job routes."""

import json
import threading
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException

from app.database import get_connection, utc_now_iso
from app.models import ScrapeRequest
from app.services.scraper import (
    scrape_via_youtube_api,
    scrape_via_yt_dlp,
    upsert_scraped_leads,
)

router = APIRouter(prefix="/api/scrape", tags=["scrape"])


def _run_scrape_job(job_id: int, payload: ScrapeRequest) -> None:
    """Execute the keyword scrape in a background thread and persist results."""
    filters = {
        "min_subscribers": payload.min_subscribers,
        "max_subscribers": payload.max_subscribers,
        "min_views": payload.min_views,
        "published_within_days": payload.published_within_days,
        "language": payload.language,
    }
    try:
        with get_connection() as conn:
            conn.execute("UPDATE scrape_jobs SET status = 'running' WHERE id = ?", (job_id,))
            api_key_row = conn.execute(
                "SELECT value FROM settings WHERE key = 'youtube_api_key'"
            ).fetchone()
            api_key = json.loads(api_key_row["value"]) if api_key_row else ""

        if payload.engine == "youtube_api":
            found = scrape_via_youtube_api(payload.keywords, api_key, payload.max_results, filters)
        else:
            found = scrape_via_yt_dlp(payload.keywords, payload.max_results, filters)

        new_count, dup_count = upsert_scraped_leads(found, default_status=payload.default_status)

        with get_connection() as conn:
            conn.execute(
                """
                UPDATE scrape_jobs
                SET status = 'completed', found_count = ?, new_count = ?, duplicate_count = ?, completed_at = ?
                WHERE id = ?
                """,
                (len(found), new_count, dup_count, utc_now_iso(), job_id),
            )
    except Exception as exc:
        with get_connection() as conn:
            conn.execute(
                """
                UPDATE scrape_jobs
                SET status = 'failed', error_message = ?, completed_at = ?
                WHERE id = ?
                """,
                (str(exc), utc_now_iso(), job_id),
            )


@router.post("")
def start_scrape(payload: ScrapeRequest) -> Dict[str, Any]:
    """Create a scrape job and run it asynchronously."""
    filters = {
        "min_subscribers": payload.min_subscribers,
        "max_subscribers": payload.max_subscribers,
        "min_views": payload.min_views,
        "published_within_days": payload.published_within_days,
        "language": payload.language,
    }
    now = utc_now_iso()
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO scrape_jobs (keywords, engine, filters, status, created_at)
            VALUES (?, ?, ?, 'pending', ?)
            """,
            (payload.keywords.strip(), payload.engine, json.dumps(filters), now),
        )
        job_id = cur.lastrowid

    thread = threading.Thread(target=_run_scrape_job, args=(job_id, payload), daemon=True)
    thread.start()

    with get_connection() as conn:
        row = conn.execute("SELECT * FROM scrape_jobs WHERE id = ?", (job_id,)).fetchone()
    return dict(row)


@router.get("/jobs")
def list_scrape_jobs() -> List[Dict[str, Any]]:
    """Return recent scrape jobs."""
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM scrape_jobs ORDER BY id DESC LIMIT 20").fetchall()
    return [dict(r) for r in rows]


@router.get("/jobs/{job_id}")
def get_scrape_job(job_id: int) -> Dict[str, Any]:
    """Return status and counts for a single scrape job."""
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM scrape_jobs WHERE id = ?", (job_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Scrape job not found.")
    return dict(row)
