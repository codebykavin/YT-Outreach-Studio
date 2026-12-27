"""Tests for template placeholder rendering, fallbacks, HTML escaping, and opt-out footer."""

from app.services.templating import render_email_for_lead


def test_renders_standard_and_custom_placeholders_with_escaping() -> None:
    lead = {
        "email": "test@gmail.com",
        "creator_name": "Alex <Pro>",
        "video_title": "BGMI 120 FPS",
        "custom_fields": {"Niche": "Mobile Gaming"},
    }
    subject, html_body, text_body = render_email_for_lead(
        subject_tpl="Hi {{Creator Name}} on [Video Topic]",
        html_tpl="<p>Hello {{Creator Name}}, love your {{Niche}} content!</p>",
        text_tpl="Hello {{Creator Name}}, love your {{Niche}} content!",
        lead=lead,
        include_opt_out=False,
    )
    assert subject == "Hi Alex <Pro> on BGMI 120 FPS"
    assert "Alex &lt;Pro&gt;" in html_body
    assert "Mobile Gaming" in html_body
    assert "Alex <Pro>" in text_body


def test_inline_and_template_fallbacks_when_field_empty() -> None:
    lead = {"email": "test@gmail.com", "creator_name": "", "video_title": ""}
    subject, html_body, _ = render_email_for_lead(
        subject_tpl="About {{Video Topic}}",
        html_tpl="<p>Hey {{Creator Name | there}},</p>",
        text_tpl="",
        lead=lead,
        fallbacks={"Video Topic": "your channel"},
        include_opt_out=True,
    )
    assert subject == "About your channel"
    assert "Hey there," in html_body
    assert "reply with" in html_body
