"""Tests for email syntax validation, typo detection, and DNS MX checks."""

from app.services import validator


def test_invalid_syntax_rejected() -> None:
    status, suggestion = validator.validate_email("not-an-email", check_mx=False)
    assert status == "invalid_syntax"
    assert suggestion == ""


def test_common_typo_detected_and_suggested() -> None:
    status, suggestion = validator.validate_email("Creator@Gmial.com", check_mx=False)
    assert status == "typo_suspected"
    assert suggestion == "creator@gmail.com"


def test_mx_lookup_flags_missing_mx(monkeypatch) -> None:
    monkeypatch.setattr(validator, "has_mx_record", lambda _domain: False)
    status, suggestion = validator.validate_email("user@nonexistent-domain.test", check_mx=True)
    assert status == "no_mx"
    assert suggestion == ""


def test_valid_email_with_mx(monkeypatch) -> None:
    monkeypatch.setattr(validator, "has_mx_record", lambda _domain: True)
    status, suggestion = validator.validate_email("user@gmail.com", check_mx=True)
    assert status == "valid"
    assert suggestion == ""
