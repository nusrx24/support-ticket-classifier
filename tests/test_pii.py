"""
tests/test_pii.py — Unit tests for PII redaction module.
"""
import pytest
from modules.pii_redaction import redact_pii


@pytest.mark.parametrize("text, expected_type, should_redact", [
    # Email
    ("Contact me at user@example.com please", "EMAIL", True),
    # Credit card (16 digits)
    ("Card: 1234567890123456", "CREDIT_CARD", True),
    # Credit card with dashes
    ("Card: 1234-5678-9012-3456", "CREDIT_CARD", True),
    # Phone number
    ("Call me at +1-800-555-0199", "PHONE", True),
    # SSN
    ("SSN: 123-45-6789", "SSN", True),
    # Clean text — nothing to redact
    ("My order hasn't arrived yet.", None, False),
])
def test_pii_redaction(text, expected_type, should_redact):
    result = redact_pii(text)
    assert result.pii_detected == should_redact
    if should_redact:
        assert expected_type in result.detected_entity_types
        assert "REDACTED]" in result.redacted_text   # e.g. "[EMAIL REDACTED]"


def test_multiple_pii_types():
    text = "Email: user@example.com, CC: 1234567890123456"
    result = redact_pii(text)
    assert result.pii_detected is True
    assert "EMAIL" in result.detected_entity_types
    assert "CREDIT_CARD" in result.detected_entity_types
    assert "user@example.com" not in result.redacted_text
    assert "1234567890123456" not in result.redacted_text


def test_original_text_unchanged():
    """Ensure original text is NOT mutated in-place."""
    text = "My email is test@domain.org"
    result = redact_pii(text)
    assert text == "My email is test@domain.org"  # original should remain
    assert "test@domain.org" not in result.redacted_text
