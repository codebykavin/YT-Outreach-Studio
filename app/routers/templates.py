"""Email template CRUD and live placeholder preview routes."""

import json
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException

from app.database import get_connection, utc_now_iso
from app.models import TemplateCreate, TemplatePreviewRequest
from app.services.templating import render_email_for_lead

router = APIRouter(prefix="/api/templates", tags=["templates"])


def _row_to_template(row: Any) -> Dict[str, Any]:
    """Convert a SQLite template row into a JSON-ready dict."""
    item = dict(row)
    try:
        item["fallbacks"] = json.loads(item.get("fallbacks") or "{}")
    except json.JSONDecodeError:
        item["fallbacks"] = {}
    item["include_opt_out"] = bool(item.get("include_opt_out", 1))
    return item


@router.get("")
def list_templates() -> List[Dict[str, Any]]:
    """Return all saved email templates."""
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM templates ORDER BY id DESC").fetchall()
    return [_row_to_template(r) for r in rows]


@router.post("")
def create_template(payload: TemplateCreate) -> Dict[str, Any]:
    """Create a new email template."""
    now = utc_now_iso()
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO templates (
                name, subject, html_body, text_body, fallbacks, include_opt_out, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.name.strip(),
                payload.subject,
                payload.html_body,
                payload.text_body,
                json.dumps(payload.fallbacks),
                1 if payload.include_opt_out else 0,
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM templates WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _row_to_template(row)


@router.put("/{template_id}")
def update_template(template_id: int, payload: TemplateCreate) -> Dict[str, Any]:
    """Update an existing email template."""
    with get_connection() as conn:
        existing = conn.execute("SELECT id FROM templates WHERE id = ?", (template_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Template not found.")

        conn.execute(
            """
            UPDATE templates
            SET name = ?, subject = ?, html_body = ?, text_body = ?, fallbacks = ?,
                include_opt_out = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                payload.name.strip(),
                payload.subject,
                payload.html_body,
                payload.text_body,
                json.dumps(payload.fallbacks),
                1 if payload.include_opt_out else 0,
                utc_now_iso(),
                template_id,
            ),
        )
        row = conn.execute("SELECT * FROM templates WHERE id = ?", (template_id,)).fetchone()
    return _row_to_template(row)


@router.delete("/{template_id}")
def delete_template(template_id: int) -> Dict[str, str]:
    """Delete a template if not referenced by a running campaign."""
    with get_connection() as conn:
        in_use = conn.execute(
            "SELECT id FROM campaigns WHERE template_id = ? LIMIT 1",
            (template_id,),
        ).fetchone()
        if in_use:
            raise HTTPException(
                status_code=409,
                detail="Cannot delete template because a campaign references it.",
            )
        cur = conn.execute("DELETE FROM templates WHERE id = ?", (template_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Template not found.")
    return {"status": "deleted"}


@router.post("/preview")
def preview_template(payload: TemplatePreviewRequest) -> Dict[str, str]:
    """Render a template against a chosen lead (or sample data if no lead_id)."""
    sample_lead: Dict[str, Any] = {
        "email": "creator@example.com",
        "creator_name": "Alex Tech",
        "video_title": "Top 5 Performance Tweaks Tested",
        "video_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "channel_url": "https://www.youtube.com/@alextech",
        "keyword": "performance test",
        "subscribers": 45000,
        "custom_fields": {},
    }

    if payload.lead_id is not None:
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM leads WHERE id = ?", (payload.lead_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Lead not found for preview.")
            sample_lead = dict(row)

    subject, html_body, text_body = render_email_for_lead(
        payload.subject,
        payload.html_body,
        payload.text_body,
        sample_lead,
        fallbacks=payload.fallbacks,
        include_opt_out=payload.include_opt_out,
    )
    return {"subject": subject, "html_body": html_body, "text_body": text_body}
