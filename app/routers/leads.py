"""Lead CRM routes: CRUD, filtering, email validation, typo fixes, and CSV import/export."""

import csv
import io
import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse

from app.database import get_connection, utc_now_iso
from app.models import BulkDeleteRequest, BulkStatusRequest, LeadCreate, LeadUpdate
from app.services.validator import normalize_email, validate_email

router = APIRouter(prefix="/api/leads", tags=["leads"])


def _row_to_lead(row: Any) -> Dict[str, Any]:
    """Convert a SQLite Row into a JSON-serializable lead dict."""
    item = dict(row)
    try:
        item["custom_fields"] = json.loads(item.get("custom_fields") or "{}")
    except json.JSONDecodeError:
        item["custom_fields"] = {}
    return item


@router.get("")
def list_leads(
    status: Optional[str] = Query(default=None),
    email_status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    keyword: Optional[str] = Query(default=None),
) -> List[Dict[str, Any]]:
    """Return leads filtered by status, email validation state, keyword, or text search."""
    clauses: List[str] = []
    params: List[Any] = []

    if status:
        clauses.append("status = ?")
        params.append(status)
    if email_status:
        clauses.append("email_status = ?")
        params.append(email_status)
    if keyword:
        clauses.append("keyword = ?")
        params.append(keyword)
    if search:
        like = f"%{search.strip()}%"
        clauses.append("(email LIKE ? OR creator_name LIKE ? OR video_title LIKE ? OR tags LIKE ?)")
        params.extend([like, like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_connection() as conn:
        rows = conn.execute(
            f"SELECT * FROM leads {where_sql} ORDER BY id DESC",
            tuple(params),
        ).fetchall()
    return [_row_to_lead(r) for r in rows]


@router.post("")
def create_lead(payload: LeadCreate) -> Dict[str, Any]:
    """Manually create a lead and validate its email."""
    email = normalize_email(payload.email)
    if not email:
        raise HTTPException(status_code=400, detail="Email is required.")

    email_status, suggestion = validate_email(email)
    now = utc_now_iso()

    with get_connection() as conn:
        existing = conn.execute("SELECT id FROM leads WHERE email = ?", (email,)).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="A lead with this email already exists.")

        cursor = conn.execute(
            """
            INSERT INTO leads (
                email, creator_name, channel_id, channel_url, video_title, video_url,
                keyword, subscribers, video_views, published_at, language,
                status, email_status, email_suggestion, tags, notes, custom_fields,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                email,
                payload.creator_name,
                payload.channel_id,
                payload.channel_url,
                payload.video_title,
                payload.video_url,
                payload.keyword,
                payload.subscribers,
                payload.video_views,
                payload.published_at,
                payload.language,
                payload.status,
                email_status,
                suggestion,
                payload.tags,
                payload.notes,
                json.dumps(payload.custom_fields),
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM leads WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return _row_to_lead(row)


@router.patch("/{lead_id}")
def update_lead(lead_id: int, payload: LeadUpdate) -> Dict[str, Any]:
    """Update fields on an existing lead and re-validate email if changed."""
    with get_connection() as conn:
        existing = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Lead not found.")

        updates: Dict[str, Any] = payload.model_dump(exclude_unset=True)
        if "email" in updates and updates["email"] is not None:
            new_email = normalize_email(updates["email"])
            email_status, suggestion = validate_email(new_email)
            updates["email"] = new_email
            updates["email_status"] = email_status
            updates["email_suggestion"] = suggestion

        if "custom_fields" in updates and updates["custom_fields"] is not None:
            updates["custom_fields"] = json.dumps(updates["custom_fields"])

        if updates:
            updates["updated_at"] = utc_now_iso()
            set_clause = ", ".join(f"{col} = ?" for col in updates.keys())
            conn.execute(
                f"UPDATE leads SET {set_clause} WHERE id = ?",
                (*updates.values(), lead_id),
            )

        row = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
    return _row_to_lead(row)


@router.post("/{lead_id}/fix-typo")
def apply_typo_fix(lead_id: int) -> Dict[str, Any]:
    """Apply the suggested email typo correction and re-validate via DNS MX."""
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Lead not found.")
        suggestion = (row["email_suggestion"] or "").strip()
        if not suggestion:
            raise HTTPException(status_code=400, detail="No typo suggestion available for this lead.")

        duplicate = conn.execute(
            "SELECT id FROM leads WHERE email = ? AND id != ?",
            (suggestion, lead_id),
        ).fetchone()
        if duplicate:
            raise HTTPException(status_code=409, detail="Corrected email already exists on another lead.")

        email_status, next_suggestion = validate_email(suggestion)
        conn.execute(
            """
            UPDATE leads SET email = ?, email_status = ?, email_suggestion = ?, updated_at = ?
            WHERE id = ?
            """,
            (suggestion, email_status, next_suggestion, utc_now_iso(), lead_id),
        )
        updated = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
    return _row_to_lead(updated)


@router.post("/bulk-status")
def bulk_update_status(payload: BulkStatusRequest) -> Dict[str, int]:
    """Update status for multiple leads at once."""
    if not payload.lead_ids:
        return {"updated": 0}
    placeholders = ",".join("?" for _ in payload.lead_ids)
    with get_connection() as conn:
        cur = conn.execute(
            f"UPDATE leads SET status = ?, updated_at = ? WHERE id IN ({placeholders})",
            (payload.status, utc_now_iso(), *payload.lead_ids),
        )
    return {"updated": cur.rowcount}


@router.post("/bulk-delete")
def bulk_delete_leads(payload: BulkDeleteRequest) -> Dict[str, int]:
    """Delete multiple leads by ID."""
    if not payload.lead_ids:
        return {"deleted": 0}
    placeholders = ",".join("?" for _ in payload.lead_ids)
    with get_connection() as conn:
        cur = conn.execute(f"DELETE FROM leads WHERE id IN ({placeholders})", tuple(payload.lead_ids))
    return {"deleted": cur.rowcount}


@router.post("/validate-all")
def revalidate_all_leads() -> Dict[str, int]:
    """Re-run syntax, typo, and MX validation across all leads."""
    with get_connection() as conn:
        rows = conn.execute("SELECT id, email FROM leads").fetchall()
        now = utc_now_iso()
        for row in rows:
            email_status, suggestion = validate_email(row["email"], check_mx=True)
            conn.execute(
                "UPDATE leads SET email_status = ?, email_suggestion = ?, updated_at = ? WHERE id = ?",
                (email_status, suggestion, now, row["id"]),
            )
    return {"validated": len(rows)}


@router.post("/import-csv")
async def import_csv(file: UploadFile = File(...)) -> Dict[str, int]:
    """Import leads from a CSV file (compatible with email-automation/recipients.csv).

    Standard columns are mapped automatically; extra columns are saved into custom_fields
    so they immediately become usable as {{placeholders}} in templates.
    """
    raw_bytes = await file.read()
    text = raw_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV file appears empty or has no header row.")

    # Normalize header lookup so 'Creator Name', 'creator_name', 'Video Topic' all map cleanly.
    standard_aliases = {
        "email": "email",
        "creator name": "creator_name",
        "creator_name": "creator_name",
        "name": "creator_name",
        "video topic": "video_title",
        "video title": "video_title",
        "video_title": "video_title",
        "video url": "video_url",
        "video_url": "video_url",
        "channel url": "channel_url",
        "channel_url": "channel_url",
        "channel id": "channel_id",
        "channel_id": "channel_id",
        "keyword": "keyword",
        "subscribers": "subscribers",
        "video views": "video_views",
        "video_views": "video_views",
        "status": "status",
        "tags": "tags",
        "notes": "notes",
    }

    imported = 0
    skipped_duplicates = 0
    now = utc_now_iso()

    with get_connection() as conn:
        for row in reader:
            mapped: Dict[str, Any] = {}
            custom: Dict[str, str] = {}
            for raw_key, raw_val in row.items():
                if raw_key is None:
                    continue
                clean_key = raw_key.strip()
                val = (raw_val or "").strip()
                target = standard_aliases.get(clean_key.lower())
                if target:
                    mapped[target] = val
                elif val:
                    custom[clean_key] = val

            email = normalize_email(mapped.get("email", ""))
            if not email:
                continue

            existing = conn.execute("SELECT id FROM leads WHERE email = ?", (email,)).fetchone()
            if existing:
                skipped_duplicates += 1
                continue

            email_status, suggestion = validate_email(email, check_mx=True)
            conn.execute(
                """
                INSERT INTO leads (
                    email, creator_name, channel_id, channel_url, video_title, video_url,
                    keyword, subscribers, video_views, status, email_status, email_suggestion,
                    tags, notes, custom_fields, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    email,
                    mapped.get("creator_name", ""),
                    mapped.get("channel_id", ""),
                    mapped.get("channel_url", ""),
                    mapped.get("video_title", ""),
                    mapped.get("video_url", ""),
                    mapped.get("keyword", "csv-import"),
                    int(mapped.get("subscribers") or 0) if str(mapped.get("subscribers", "")).isdigit() else 0,
                    int(mapped.get("video_views") or 0) if str(mapped.get("video_views", "")).isdigit() else 0,
                    mapped.get("status") or "New",
                    email_status,
                    suggestion,
                    mapped.get("tags", ""),
                    mapped.get("notes", ""),
                    json.dumps(custom),
                    now,
                    now,
                ),
            )
            imported += 1

    return {"imported": imported, "skipped_duplicates": skipped_duplicates}


@router.get("/export-csv")
def export_csv(status: Optional[str] = Query(default=None)) -> StreamingResponse:
    """Export leads (including custom fields) as a UTF-8 CSV download."""
    with get_connection() as conn:
        if status:
            rows = conn.execute("SELECT * FROM leads WHERE status = ? ORDER BY id DESC", (status,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM leads ORDER BY id DESC").fetchall()

    leads = [_row_to_lead(r) for r in rows]
    custom_keys = sorted({k for lead in leads for k in lead["custom_fields"].keys()})
    base_cols = [
        "email",
        "creator_name",
        "video_title",
        "video_url",
        "channel_url",
        "keyword",
        "subscribers",
        "video_views",
        "status",
        "email_status",
        "tags",
        "notes",
        "last_contacted_at",
    ]

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(base_cols + custom_keys)
    for lead in leads:
        row_vals = [lead.get(col, "") for col in base_cols]
        row_vals.extend(lead["custom_fields"].get(k, "") for k in custom_keys)
        writer.writerow(row_vals)

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=yt_outreach_leads.csv"},
    )
