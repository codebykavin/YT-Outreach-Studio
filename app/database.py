"""SQLite database connection, schema initialization, and default settings."""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from typing import Any, Dict, Iterator, Optional

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "yt_outreach.db"

VALID_LEAD_STATUSES = (
    "Idea",
    "New",
    "Queued",
    "Sent",
    "Replied",
    "Bounced",
    "Do Not Contact",
)

DEFAULT_SETTINGS: Dict[str, Any] = {
    "youtube_api_key": "",
    "smtp_preset": "gmail",
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 465,
    "smtp_security": "ssl",
    "smtp_username": "",
    "default_min_delay_sec": 30,
    "default_max_delay_sec": 90,
    "default_daily_cap": 40,
    "custom_field_definitions": [],
}

STARTER_TEMPLATE_HTML = """<div style="font-family: Arial, sans-serif; color: #1f2937; line-height: 1.6; max-width: 600px;">
  <p>Hey {{Creator Name | there}},</p>
  <p>I just watched your video <strong>{{Video Topic | on YouTube}}</strong> and really liked how you broke it down.</p>
  <p>I'm reaching out because I built a tool that might be super useful for your audience and your workflow.</p>
  <p>Would love to share a quick demo or free access if you're open to checking it out!</p>
  <p>Best,<br>Your Name</p>
</div>"""

STARTER_TEMPLATE_TEXT = (
    "Hey {{Creator Name | there}},\n\n"
    "I just watched your video \"{{Video Topic | on YouTube}}\" and really liked how you broke it down.\n\n"
    "I'm reaching out because I built a tool that might be useful for your audience.\n"
    "Would love to share a quick demo or free access if you're open to checking it out!\n\n"
    "Best,\nYour Name"
)


def get_db_path() -> Path:
    """Return the active SQLite database path (overridable via env var for tests)."""
    env_path = os.environ.get("YT_OUTREACH_DB_PATH", "").strip()
    return Path(env_path) if env_path else DEFAULT_DB_PATH


def utc_now_iso() -> str:
    """Return the current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def get_connection(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with row_factory and foreign keys enabled."""
    target = db_path or get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Optional[Path] = None) -> None:
    """Create all tables if missing and seed default settings and a starter template."""
    with get_connection(db_path) as conn:
        # WAL mode allows concurrent reads from the UI while a background scrape/send writes.
        conn.execute("PRAGMA journal_mode = WAL;")

        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                creator_name TEXT DEFAULT '',
                channel_id TEXT DEFAULT '',
                channel_url TEXT DEFAULT '',
                video_title TEXT DEFAULT '',
                video_url TEXT DEFAULT '',
                keyword TEXT DEFAULT '',
                subscribers INTEGER DEFAULT 0,
                video_views INTEGER DEFAULT 0,
                published_at TEXT DEFAULT '',
                language TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'New',
                email_status TEXT NOT NULL DEFAULT 'unchecked',
                email_suggestion TEXT DEFAULT '',
                tags TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                custom_fields TEXT NOT NULL DEFAULT '{}',
                last_contacted_at TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status);
            CREATE INDEX IF NOT EXISTS idx_leads_channel_id ON leads(channel_id);

            CREATE TABLE IF NOT EXISTS templates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                subject TEXT NOT NULL,
                html_body TEXT NOT NULL,
                text_body TEXT NOT NULL DEFAULT '',
                fallbacks TEXT NOT NULL DEFAULT '{}',
                include_opt_out INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS campaigns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                template_id INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'draft',
                target_status TEXT DEFAULT 'Queued',
                target_lead_ids TEXT NOT NULL DEFAULT '[]',
                min_delay_sec INTEGER NOT NULL DEFAULT 30,
                max_delay_sec INTEGER NOT NULL DEFAULT 90,
                daily_cap INTEGER NOT NULL DEFAULT 40,
                total_count INTEGER NOT NULL DEFAULT 0,
                sent_count INTEGER NOT NULL DEFAULT 0,
                failed_count INTEGER NOT NULL DEFAULT 0,
                skipped_count INTEGER NOT NULL DEFAULT 0,
                last_error TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (template_id) REFERENCES templates(id)
            );

            CREATE TABLE IF NOT EXISTS send_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                campaign_id INTEGER NOT NULL,
                lead_id INTEGER NOT NULL,
                recipient_email TEXT NOT NULL,
                subject TEXT NOT NULL,
                status TEXT NOT NULL,
                error_message TEXT DEFAULT '',
                sent_at TEXT NOT NULL,
                FOREIGN KEY (campaign_id) REFERENCES campaigns(id) ON DELETE CASCADE,
                FOREIGN KEY (lead_id) REFERENCES leads(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_send_logs_sent_at ON send_logs(sent_at);

            CREATE TABLE IF NOT EXISTS scrape_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                keywords TEXT NOT NULL,
                engine TEXT NOT NULL,
                filters TEXT NOT NULL DEFAULT '{}',
                status TEXT NOT NULL DEFAULT 'pending',
                found_count INTEGER NOT NULL DEFAULT 0,
                new_count INTEGER NOT NULL DEFAULT 0,
                duplicate_count INTEGER NOT NULL DEFAULT 0,
                error_message TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                completed_at TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )

        # Migrate older databases if new campaign targeting columns are missing.
        camp_cols = {row[1] for row in conn.execute("PRAGMA table_info(campaigns)").fetchall()}
        if "target_status" not in camp_cols:
            conn.execute("ALTER TABLE campaigns ADD COLUMN target_status TEXT DEFAULT 'Queued'")
        if "target_lead_ids" not in camp_cols:
            conn.execute("ALTER TABLE campaigns ADD COLUMN target_lead_ids TEXT NOT NULL DEFAULT '[]'")

        # Seed default settings only if keys do not yet exist.
        for key, value in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (key, json.dumps(value)),
            )

        # Seed one starter template on first launch so users can test immediately.
        template_count = conn.execute("SELECT COUNT(*) FROM templates").fetchone()[0]
        if template_count == 0:
            now = utc_now_iso()
            conn.execute(
                """
                INSERT INTO templates (
                    name, subject, html_body, text_body, fallbacks, include_opt_out, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "Creator Intro (Starter)",
                    "Quick question about {{Video Topic | your channel}}",
                    STARTER_TEMPLATE_HTML,
                    STARTER_TEMPLATE_TEXT,
                    json.dumps({"Creator Name": "there", "Video Topic": "your recent video"}),
                    1,
                    now,
                    now,
                ),
            )
