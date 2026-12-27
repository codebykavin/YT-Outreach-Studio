"""Rate-limited SMTP campaign runner with daily cap enforcement and dry-run previews."""

from datetime import datetime, timezone
from email.message import EmailMessage
import json
from pathlib import Path
import random
import smtplib
import ssl
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from app.database import get_connection, utc_now_iso
from app.services.templating import render_email_for_lead

# Track active campaign control events in memory so the UI can pause/stop immediately.
_CAMPAIGN_CONTROLS: Dict[int, threading.Event] = {}
_CONTROLS_LOCK = threading.Lock()


def get_sent_today_count(db_path: Optional[Path] = None) -> int:
    """Count how many emails were successfully sent since UTC midnight."""
    today_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT COUNT(*) FROM send_logs WHERE status = 'sent' AND sent_at LIKE ?",
            (f"{today_prefix}%",),
        ).fetchone()
        return int(row[0]) if row else 0


def build_mime_message(
    sender_email: str,
    recipient_email: str,
    subject: str,
    html_body: str,
    text_body: str = "",
) -> EmailMessage:
    """Construct a MIME email with plain-text fallback and HTML alternative."""
    message = EmailMessage()
    message["From"] = sender_email
    message["To"] = recipient_email
    message["Subject"] = subject
    message.set_content(text_body.strip() or "This email requires an HTML-capable email client.")
    message.add_alternative(html_body, subtype="html")
    return message


def is_lead_eligible(lead: Dict[str, Any]) -> Tuple[bool, str]:
    """Check whether a lead is safe to email (valid email & not opted-out/bounced)."""
    status = lead.get("status", "")
    email_status = lead.get("email_status", "unchecked")
    if status == "Do Not Contact":
        return False, "Opted out (Do Not Contact)"
    if status == "Bounced":
        return False, "Previously bounced"
    if status == "Sent":
        return False, "Already contacted (Sent)"
    if email_status in ("invalid_syntax", "no_mx"):
        return False, f"Invalid email ({email_status})"
    return True, ""


def preview_campaign(
    template: Dict[str, Any],
    leads: List[Dict[str, Any]],
    daily_cap: int,
    sent_today: int,
) -> Dict[str, Any]:
    """Generate a dry-run preview of all selected leads without sending any mail."""
    fallbacks = json.loads(template["fallbacks"]) if isinstance(template["fallbacks"], str) else template["fallbacks"]
    include_opt_out = bool(template["include_opt_out"])
    remaining_cap = max(0, daily_cap - sent_today)

    items: List[Dict[str, Any]] = []
    sendable_count = 0
    for lead in leads:
        eligible, reason = is_lead_eligible(lead)
        if eligible and sendable_count >= remaining_cap:
            eligible = False
            reason = f"Exceeds remaining daily cap ({remaining_cap} left today)"
        if eligible:
            sendable_count += 1

        subject, html_body, text_body = render_email_for_lead(
            template["subject"],
            template["html_body"],
            template.get("text_body", ""),
            lead,
            fallbacks=fallbacks,
            include_opt_out=include_opt_out,
        )
        items.append(
            {
                "lead_id": lead["id"],
                "email": lead["email"],
                "creator_name": lead.get("creator_name", ""),
                "eligible": eligible,
                "skip_reason": reason,
                "subject": subject,
                "html_body": html_body,
                "text_body": text_body,
            }
        )

    return {
        "total_selected": len(leads),
        "sendable_now": sendable_count,
        "daily_cap": daily_cap,
        "sent_today": sent_today,
        "remaining_today": remaining_cap,
        "items": items,
    }


def _open_smtp_connection(host: str, port: int, security: str, username: str, password: str) -> smtplib.SMTP:
    """Open an authenticated SMTP connection using SSL or STARTTLS."""
    context = ssl.create_default_context()
    if security == "ssl":
        server = smtplib.SMTP_SSL(host, port, context=context, timeout=30)
    else:
        server = smtplib.SMTP(host, port, timeout=30)
        server.starttls(context=context)
    server.login(username, password)
    return server


def stop_campaign(campaign_id: int) -> None:
    """Signal a running campaign worker thread to stop cleanly."""
    with _CONTROLS_LOCK:
        event = _CAMPAIGN_CONTROLS.get(campaign_id)
        if event:
            event.set()


def run_campaign_worker(
    campaign_id: int,
    lead_ids: List[int],
    smtp_config: Dict[str, Any],
    db_path: Optional[Path] = None,
) -> None:
    """Background worker that sends campaign emails with random delays and daily cap checks."""
    stop_event = threading.Event()
    with _CONTROLS_LOCK:
        _CAMPAIGN_CONTROLS[campaign_id] = stop_event

    try:
        with get_connection(db_path) as conn:
            campaign = conn.execute("SELECT * FROM campaigns WHERE id = ?", (campaign_id,)).fetchone()
            if not campaign:
                return
            template = conn.execute("SELECT * FROM templates WHERE id = ?", (campaign["template_id"],)).fetchone()
            if not template:
                conn.execute(
                    "UPDATE campaigns SET status = 'stopped', last_error = ?, updated_at = ? WHERE id = ?",
                    ("Template not found", utc_now_iso(), campaign_id),
                )
                return

            placeholders = ",".join("?" for _ in lead_ids)
            leads = (
                conn.execute(f"SELECT * FROM leads WHERE id IN ({placeholders})", tuple(lead_ids)).fetchall()
                if lead_ids
                else []
            )
            conn.execute(
                "UPDATE campaigns SET status = 'running', total_count = ?, last_error = '', updated_at = ? WHERE id = ?",
                (len(leads), utc_now_iso(), campaign_id),
            )

        fallbacks = json.loads(template["fallbacks"]) if template["fallbacks"] else {}
        include_opt_out = bool(template["include_opt_out"])
        min_delay = int(campaign["min_delay_sec"])
        max_delay = max(min_delay, int(campaign["max_delay_sec"]))
        daily_cap = int(campaign["daily_cap"])

        server = _open_smtp_connection(
            smtp_config["host"],
            int(smtp_config["port"]),
            smtp_config["security"],
            smtp_config["username"],
            smtp_config["password"],
        )

        try:
            for idx, lead_row in enumerate(leads):
                if stop_event.is_set():
                    break

                lead = dict(lead_row)
                eligible, reason = is_lead_eligible(lead)
                sent_today = get_sent_today_count(db_path)

                if eligible and sent_today >= daily_cap:
                    with get_connection(db_path) as conn:
                        conn.execute(
                            "UPDATE campaigns SET status = 'paused', last_error = ?, updated_at = ? WHERE id = ?",
                            (f"Daily cap ({daily_cap}) reached. Resume tomorrow.", utc_now_iso(), campaign_id),
                        )
                    return

                if not eligible:
                    with get_connection(db_path) as conn:
                        conn.execute(
                            """
                            INSERT INTO send_logs (campaign_id, lead_id, recipient_email, subject, status, error_message, sent_at)
                            VALUES (?, ?, ?, '', 'skipped', ?, ?)
                            """,
                            (campaign_id, lead["id"], lead["email"], reason, utc_now_iso()),
                        )
                        conn.execute(
                            "UPDATE campaigns SET skipped_count = skipped_count + 1, updated_at = ? WHERE id = ?",
                            (utc_now_iso(), campaign_id),
                        )
                    continue

                subject, html_body, text_body = render_email_for_lead(
                    template["subject"],
                    template["html_body"],
                    template["text_body"],
                    lead,
                    fallbacks=fallbacks,
                    include_opt_out=include_opt_out,
                )

                try:
                    msg = build_mime_message(
                        smtp_config["username"],
                        lead["email"],
                        subject,
                        html_body,
                        text_body,
                    )
                    server.send_message(msg)
                    now = utc_now_iso()
                    with get_connection(db_path) as conn:
                        conn.execute(
                            """
                            INSERT INTO send_logs (campaign_id, lead_id, recipient_email, subject, status, sent_at)
                            VALUES (?, ?, ?, ?, 'sent', ?)
                            """,
                            (campaign_id, lead["id"], lead["email"], subject, now),
                        )
                        conn.execute(
                            "UPDATE leads SET status = 'Sent', last_contacted_at = ?, updated_at = ? WHERE id = ?",
                            (now, now, lead["id"]),
                        )
                        conn.execute(
                            "UPDATE campaigns SET sent_count = sent_count + 1, updated_at = ? WHERE id = ?",
                            (now, campaign_id),
                        )
                except Exception as exc:
                    now = utc_now_iso()
                    with get_connection(db_path) as conn:
                        conn.execute(
                            """
                            INSERT INTO send_logs (campaign_id, lead_id, recipient_email, subject, status, error_message, sent_at)
                            VALUES (?, ?, ?, ?, 'failed', ?, ?)
                            """,
                            (campaign_id, lead["id"], lead["email"], subject, str(exc), now),
                        )
                        conn.execute(
                            "UPDATE campaigns SET failed_count = failed_count + 1, updated_at = ? WHERE id = ?",
                            (now, campaign_id),
                        )

                # Wait a randomized interval between emails to protect Gmail sender reputation.
                if idx < len(leads) - 1 and max_delay > 0:
                    delay = random.uniform(min_delay, max_delay)
                    if stop_event.wait(timeout=delay):
                        break
        finally:
            try:
                server.quit()
            except Exception:
                pass

        final_status = "stopped" if stop_event.is_set() else "completed"
        with get_connection(db_path) as conn:
            conn.execute(
                "UPDATE campaigns SET status = ?, updated_at = ? WHERE id = ?",
                (final_status, utc_now_iso(), campaign_id),
            )
    except Exception as exc:
        with get_connection(db_path) as conn:
            conn.execute(
                "UPDATE campaigns SET status = 'stopped', last_error = ?, updated_at = ? WHERE id = ?",
                (str(exc), utc_now_iso(), campaign_id),
            )
    finally:
        with _CONTROLS_LOCK:
            _CAMPAIGN_CONTROLS.pop(campaign_id, None)
