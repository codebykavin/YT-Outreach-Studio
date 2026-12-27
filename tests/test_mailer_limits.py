"""Tests for campaign eligibility, opt-out protection, and daily cap previews."""

from app.services.mailer import is_lead_eligible, preview_campaign


def test_eligibility_blocks_opt_out_sent_and_invalid() -> None:
    assert is_lead_eligible({"status": "Do Not Contact", "email_status": "valid"})[0] is False
    assert is_lead_eligible({"status": "Sent", "email_status": "valid"})[0] is False
    assert is_lead_eligible({"status": "Queued", "email_status": "no_mx"})[0] is False
    assert is_lead_eligible({"status": "Queued", "email_status": "valid"})[0] is True


def test_preview_campaign_enforces_remaining_daily_cap() -> None:
    template = {
        "subject": "Hi {{Creator Name}}",
        "html_body": "<p>Test</p>",
        "text_body": "",
        "fallbacks": "{}",
        "include_opt_out": 1,
    }
    leads = [
        {"id": 1, "email": "a@gmail.com", "creator_name": "A", "status": "Queued", "email_status": "valid"},
        {"id": 2, "email": "b@gmail.com", "creator_name": "B", "status": "Queued", "email_status": "valid"},
    ]
    preview = preview_campaign(template, leads, daily_cap=40, sent_today=39)
    assert preview["sendable_now"] == 1
    assert preview["items"][0]["eligible"] is True
    assert preview["items"][1]["eligible"] is False
    assert "daily cap" in preview["items"][1]["skip_reason"].lower()
