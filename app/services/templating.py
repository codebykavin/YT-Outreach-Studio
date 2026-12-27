"""Template rendering engine with dynamic placeholders, fallbacks, and opt-out footer."""

import html
import json
import re
from typing import Any, Dict, Tuple

# Matches {{Field Name}} or {{Field Name | fallback text}}
CURLY_TOKEN_RE = re.compile(r"\{\{\s*([^}|]+?)(?:\s*\|\s*([^}]*?))?\s*\}\}")
# Matches [Field Name] (backwards-compatible with email-automation/template.html)
BRACKET_TOKEN_RE = re.compile(r"\[([A-Za-z0-9 _-]+)\]")

OPT_OUT_HTML = (
    '<hr style="border:none;border-top:1px solid #e5e7eb;margin:24px 0 12px 0;">'
    '<p style="font-size:12px;color:#6b7280;margin:0;">'
    "If you'd rather not receive emails like this, just reply with \"stop\" and I won't reach out again."
    "</p>"
)

OPT_OUT_TEXT = (
    "\n\n---\n"
    "If you'd rather not receive emails like this, just reply with \"stop\" and I won't reach out again."
)


def build_lead_context(lead: Dict[str, Any]) -> Dict[str, str]:
    """Flatten standard lead columns and custom_fields into a lookup dict.

    Supports both snake_case keys (creator_name) and human-friendly labels (Creator Name)
    so users can write {{Creator Name}} or {{creator_name}} interchangeably.
    """
    custom_raw = lead.get("custom_fields") or {}
    if isinstance(custom_raw, str):
        try:
            custom_raw = json.loads(custom_raw)
        except json.JSONDecodeError:
            custom_raw = {}

    context: Dict[str, str] = {
        "Email": str(lead.get("email") or ""),
        "email": str(lead.get("email") or ""),
        "Creator Name": str(lead.get("creator_name") or ""),
        "creator_name": str(lead.get("creator_name") or ""),
        "Video Topic": str(lead.get("video_title") or ""),
        "Video Title": str(lead.get("video_title") or ""),
        "video_title": str(lead.get("video_title") or ""),
        "Video URL": str(lead.get("video_url") or ""),
        "video_url": str(lead.get("video_url") or ""),
        "Channel URL": str(lead.get("channel_url") or ""),
        "channel_url": str(lead.get("channel_url") or ""),
        "Keyword": str(lead.get("keyword") or ""),
        "keyword": str(lead.get("keyword") or ""),
        "Subscribers": str(lead.get("subscribers") or ""),
        "subscribers": str(lead.get("subscribers") or ""),
    }

    for key, value in custom_raw.items():
        clean_key = str(key).strip()
        if clean_key:
            context[clean_key] = "" if value is None else str(value)

    # Add case-insensitive lookup helper keys for forgiving matching.
    lower_index = {k.lower(): v for k, v in context.items()}
    for k, v in lower_index.items():
        context.setdefault(k, v)

    return context


def _resolve_value(
    key: str,
    inline_fallback: str,
    context: Dict[str, str],
    fallbacks: Dict[str, str],
) -> str:
    """Resolve a placeholder value using lead data -> inline fallback -> template fallback."""
    clean_key = key.strip()
    raw = context.get(clean_key) or context.get(clean_key.lower()) or ""
    if raw.strip():
        return raw.strip()
    if inline_fallback.strip():
        return inline_fallback.strip()
    for fb_key, fb_val in fallbacks.items():
        if fb_key.strip().lower() == clean_key.lower() and str(fb_val).strip():
            return str(fb_val).strip()
    return ""


def render_string(
    template_str: str,
    context: Dict[str, str],
    fallbacks: Dict[str, str],
    escape_html: bool,
) -> str:
    """Replace {{Field | fallback}} and [Field] tokens in template_str."""
    if not template_str:
        return ""

    def replace_curly(match: re.Match) -> str:
        key = match.group(1)
        inline_fb = match.group(2) or ""
        val = _resolve_value(key, inline_fb, context, fallbacks)
        return html.escape(val, quote=True) if escape_html else val

    def replace_bracket(match: re.Match) -> str:
        key = match.group(1)
        val = _resolve_value(key, "", context, fallbacks)
        return html.escape(val, quote=True) if escape_html else val

    rendered = CURLY_TOKEN_RE.sub(replace_curly, template_str)
    rendered = BRACKET_TOKEN_RE.sub(replace_bracket, rendered)
    return rendered


def render_email_for_lead(
    subject_tpl: str,
    html_tpl: str,
    text_tpl: str,
    lead: Dict[str, Any],
    fallbacks: Dict[str, str] | None = None,
    include_opt_out: bool = True,
) -> Tuple[str, str, str]:
    """Render (subject, html_body, text_body) for a specific lead."""
    fb_map = fallbacks or {}
    context = build_lead_context(lead)

    subject = render_string(subject_tpl, context, fb_map, escape_html=False)
    html_body = render_string(html_tpl, context, fb_map, escape_html=True)
    text_body = render_string(text_tpl, context, fb_map, escape_html=False)

    if include_opt_out:
        html_body = f"{html_body}{OPT_OUT_HTML}"
        if text_body.strip():
            text_body = f"{text_body}{OPT_OUT_TEXT}"

    return subject, html_body, text_body
