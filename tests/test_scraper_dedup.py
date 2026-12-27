"""Tests for email extraction, metadata filtering, and status-preserving deduplication."""

from pathlib import Path

from app.database import get_connection, init_db
from app.services.scraper import extract_emails_from_text, passes_filters, upsert_scraped_leads


def test_extract_emails_ignores_assets_and_dedups() -> None:
    text = "Business: Hero@Gmail.com, backup: hero@gmail.com, icon@2x.png, support@example.com"
    emails = extract_emails_from_text(text)
    assert emails == ["hero@gmail.com"]


def test_passes_filters_checks_subs_and_views() -> None:
    filters = {"min_subscribers": 1000, "max_subscribers": 50000, "min_views": 500}
    assert passes_filters(5000, 1000, "", "", filters) is True
    assert passes_filters(500, 1000, "", "", filters) is False
    assert passes_filters(60000, 1000, "", "", filters) is False
    assert passes_filters(5000, 100, "", "", filters) is False


def test_upsert_preserves_existing_sent_status(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    init_db(db_path)

    first_batch = [
        {
            "email": "creator@gmail.com",
            "creator_name": "Creator One",
            "channel_id": "UC123",
            "subscribers": 0,
            "video_views": 0,
        }
    ]
    new_c, dup_c = upsert_scraped_leads(first_batch, default_status="New", db_path=db_path, check_mx=False)
    assert (new_c, dup_c) == (1, 0)

    # Mark lead as Sent as if a campaign already emailed them.
    with get_connection(db_path) as conn:
        conn.execute("UPDATE leads SET status = 'Sent' WHERE email = 'creator@gmail.com'")

    # Re-scrape same channel with updated subscriber count.
    second_batch = [
        {
            "email": "creator@gmail.com",
            "creator_name": "Creator One",
            "channel_id": "UC123",
            "subscribers": 12000,
            "video_views": 4000,
        }
    ]
    new_c2, dup_c2 = upsert_scraped_leads(second_batch, default_status="New", db_path=db_path, check_mx=False)
    assert (new_c2, dup_c2) == (0, 1)

    with get_connection(db_path) as conn:
        row = conn.execute("SELECT status, subscribers FROM leads WHERE email = 'creator@gmail.com'").fetchone()
        assert row["status"] == "Sent"
        assert row["subscribers"] == 12000
