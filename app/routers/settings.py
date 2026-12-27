"""Application settings and dashboard summary metrics."""

import json
from typing import Any, Dict

from fastapi import APIRouter

from app.database import DEFAULT_SETTINGS, get_connection
from app.models import SettingsUpdate
from app.services.mailer import get_sent_today_count

router = APIRouter(prefix="/api", tags=["settings"])


@router.get("/settings")
def get_settings() -> Dict[str, Any]:
    """Return all saved application settings."""
    result = dict(DEFAULT_SETTINGS)
    with get_connection() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        for row in rows:
            try:
                result[row["key"]] = json.loads(row["value"])
            except json.JSONDecodeError:
                result[row["key"]] = row["value"]
    return result


@router.put("/settings")
def update_settings(payload: SettingsUpdate) -> Dict[str, Any]:
    """Persist updated application settings."""
    updates = payload.model_dump(exclude_unset=True)
    with get_connection() as conn:
        for key, value in updates.items():
            conn.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                (key, json.dumps(value)),
            )
    return get_settings()


@router.get("/dashboard")
def get_dashboard_stats() -> Dict[str, Any]:
    """Aggregate KPI counts for the Dashboard view."""
    with get_connection() as conn:
        total_leads = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        valid_emails = conn.execute("SELECT COUNT(*) FROM leads WHERE email_status = 'valid'").fetchone()[0]
        typo_suspected = conn.execute(
            "SELECT COUNT(*) FROM leads WHERE email_status = 'typo_suspected'"
        ).fetchone()[0]
        status_rows = conn.execute(
            "SELECT status, COUNT(*) AS cnt FROM leads GROUP BY status"
        ).fetchall()
        status_counts = {r["status"]: r["cnt"] for r in status_rows}
        recent_jobs = [
            dict(r)
            for r in conn.execute("SELECT * FROM scrape_jobs ORDER BY id DESC LIMIT 5").fetchall()
        ]
        recent_campaigns = [
            dict(r)
            for r in conn.execute("SELECT * FROM campaigns ORDER BY id DESC LIMIT 5").fetchall()
        ]
        cap_row = conn.execute("SELECT value FROM settings WHERE key = 'default_daily_cap'").fetchone()
        daily_cap = json.loads(cap_row["value"]) if cap_row else 40

    return {
        "total_leads": total_leads,
        "valid_emails": valid_emails,
        "typo_suspected": typo_suspected,
        "sent_today": get_sent_today_count(),
        "daily_cap": daily_cap,
        "status_counts": status_counts,
        "recent_jobs": recent_jobs,
        "recent_campaigns": recent_campaigns,
    }
