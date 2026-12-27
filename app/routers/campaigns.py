"""Campaign management, dry-run preview, rate-limited sending, and send logs."""

import json
import threading
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException

from app.database import get_connection, utc_now_iso
from app.models import CampaignCreate, CampaignStartRequest
from app.services.mailer import (
    get_sent_today_count,
    preview_campaign,
    run_campaign_worker,
    stop_campaign,
)

router = APIRouter(prefix="/api/campaigns", tags=["campaigns"])


def _load_target_leads(conn: Any, lead_ids: List[int] | None, status_filter: str | None) -> List[Dict[str, Any]]:
    """Fetch target leads either by explicit IDs, ALL_UNCONTACTED, or a specific status."""
    if lead_ids:
        placeholders = ",".join("?" for _ in lead_ids)
        rows = conn.execute(
            f"SELECT * FROM leads WHERE id IN ({placeholders}) ORDER BY id ASC",
            tuple(lead_ids),
        ).fetchall()
    elif status_filter == "ALL_UNCONTACTED":
        rows = conn.execute(
            "SELECT * FROM leads WHERE status IN ('New', 'Queued', 'Idea') ORDER BY id ASC"
        ).fetchall()
    elif status_filter:
        rows = conn.execute(
            "SELECT * FROM leads WHERE status = ? ORDER BY id ASC",
            (status_filter,),
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM leads WHERE status = 'Queued' ORDER BY id ASC").fetchall()
    return [dict(r) for r in rows]


@router.get("")
def list_campaigns() -> List[Dict[str, Any]]:
    """List all outreach campaigns with template names."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT c.*, t.name AS template_name
            FROM campaigns c
            LEFT JOIN templates t ON t.id = c.template_id
            ORDER BY c.id DESC
            """
        ).fetchall()
    return [dict(r) for r in rows]


@router.post("")
def create_campaign(payload: CampaignCreate) -> Dict[str, Any]:
    """Create a draft campaign."""
    now = utc_now_iso()
    with get_connection() as conn:
        tpl = conn.execute("SELECT id FROM templates WHERE id = ?", (payload.template_id,)).fetchone()
        if not tpl:
            raise HTTPException(status_code=404, detail="Selected template not found.")

        leads = _load_target_leads(conn, payload.lead_ids, payload.status_filter)
        cur = conn.execute(
            """
            INSERT INTO campaigns (
                name, template_id, status, target_status, target_lead_ids,
                min_delay_sec, max_delay_sec, daily_cap, total_count, created_at, updated_at
            ) VALUES (?, ?, 'draft', ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.name.strip(),
                payload.template_id,
                payload.status_filter or "ALL_UNCONTACTED",
                json.dumps(payload.lead_ids or []),
                payload.min_delay_sec,
                max(payload.min_delay_sec, payload.max_delay_sec),
                payload.daily_cap,
                len(leads),
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM campaigns WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


@router.post("/{campaign_id}/preview")
def dry_run_campaign(campaign_id: int, lead_ids: List[int] | None = None) -> Dict[str, Any]:
    """Return a dry-run preview of rendered emails and skip reasons."""
    with get_connection() as conn:
        campaign = conn.execute("SELECT * FROM campaigns WHERE id = ?", (campaign_id,)).fetchone()
        if not campaign:
            raise HTTPException(status_code=404, detail="Campaign not found.")
        template = conn.execute("SELECT * FROM templates WHERE id = ?", (campaign["template_id"],)).fetchone()
        if not template:
            raise HTTPException(status_code=404, detail="Template not found.")
        saved_ids = json.loads(campaign["target_lead_ids"] or "[]")
        leads = _load_target_leads(conn, lead_ids or saved_ids or None, campaign["target_status"])

    sent_today = get_sent_today_count()
    return preview_campaign(dict(template), leads, campaign["daily_cap"], sent_today)


@router.post("/{campaign_id}/start")
def start_campaign(campaign_id: int, payload: CampaignStartRequest) -> Dict[str, Any]:
    """Launch or resume a campaign in a background worker thread."""
    with get_connection() as conn:
        campaign = conn.execute("SELECT * FROM campaigns WHERE id = ?", (campaign_id,)).fetchone()
        if not campaign:
            raise HTTPException(status_code=404, detail="Campaign not found.")
        if campaign["status"] == "running":
            raise HTTPException(status_code=409, detail="Campaign is already running.")

        settings_rows = conn.execute("SELECT key, value FROM settings").fetchall()
        settings = {r["key"]: json.loads(r["value"]) for r in settings_rows}

        saved_ids = json.loads(campaign["target_lead_ids"] or "[]")
        leads = _load_target_leads(conn, payload.lead_ids or saved_ids or None, campaign["target_status"])
        if not leads:
            raise HTTPException(status_code=400, detail="No matching leads found for this campaign.")

    smtp_config = {
        "host": payload.smtp_host or settings.get("smtp_host") or "smtp.gmail.com",
        "port": payload.smtp_port or settings.get("smtp_port") or 465,
        "security": payload.smtp_security or settings.get("smtp_security") or "ssl",
        "username": (payload.smtp_username or settings.get("smtp_username") or "").strip(),
        "password": payload.smtp_password.strip(),
    }
    if not smtp_config["username"]:
        raise HTTPException(status_code=400, detail="SMTP username/email is required (set in Settings or send modal).")

    target_ids = [lead["id"] for lead in leads]
    worker = threading.Thread(
        target=run_campaign_worker,
        args=(campaign_id, target_ids, smtp_config),
        daemon=True,
    )
    worker.start()
    return {"status": "started", "campaign_id": campaign_id, "queued_leads": len(target_ids)}


@router.post("/{campaign_id}/stop")
def stop_running_campaign(campaign_id: int) -> Dict[str, str]:
    """Signal a running campaign to stop after its current email."""
    stop_campaign(campaign_id)
    return {"status": "stopping"}


@router.get("/{campaign_id}/logs")
def get_campaign_logs(campaign_id: int) -> List[Dict[str, Any]]:
    """Return send logs for a campaign."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM send_logs WHERE campaign_id = ? ORDER BY id DESC LIMIT 200",
            (campaign_id,),
        ).fetchall()
    return [dict(r) for r in rows]
