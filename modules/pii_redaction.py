"""
modules/pii_redaction.py
PII detection and redaction using regex patterns.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import List

logger = logging.getLogger(__name__)


# ── PII Patterns ──────────────────────────────────────────────────────────────

PII_PATTERNS: list[tuple[str, str, str]] = [
    # (entity_type, regex_pattern, replacement)
    (
        "EMAIL",
        r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}",
        "[EMAIL REDACTED]",
    ),
    (
        "CREDIT_CARD",
        r"\b(?:\d[ \-]?){13,16}\b",
        "[CREDIT CARD REDACTED]",
    ),
    (
        "SSN",
        r"\b\d{3}[- ]\d{2}[- ]\d{4}\b",
        "[SSN REDACTED]",
    ),
    (
        "PHONE",
        r"\b(?:\+?\d[\d\s\-().]{7,}\d)\b",
        "[PHONE REDACTED]",
    ),
    (
        "IP_ADDRESS",
        r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
        "[IP REDACTED]",
    ),
]


# ── Result Dataclass ──────────────────────────────────────────────────────────

@dataclass
class RedactionResult:
    redacted_text: str
    detected_entity_types: List[str] = field(default_factory=list)
    pii_detected: bool = False


# ── Redactor ─────────────────────────────────────────────────────────────────

class PIIRedactor:
    """Applies all PII patterns sequentially and returns a RedactionResult."""

    def redact(self, text: str) -> RedactionResult:
        result_text = text
        found_types: list[str] = []

        for entity_type, pattern, replacement in PII_PATTERNS:
            compiled = re.compile(pattern, re.IGNORECASE)
            matches = compiled.findall(result_text)
            if matches:
                for original in matches:
                    logger.warning(
                        "PII detected – type: %s | original: %r | replaced with: %s",
                        entity_type,
                        original,
                        replacement,
                    )
                found_types.append(entity_type)
                result_text = compiled.sub(replacement, result_text)

        pii_found = len(found_types) > 0
        if pii_found:
            logger.info(
                "PII redaction complete – %d item(s) redacted, types: %s",
                len(found_types),
                ", ".join(found_types),
            )

        return RedactionResult(
            redacted_text=result_text,
            detected_entity_types=found_types,
            pii_detected=pii_found,
        )


# ── Module-level singleton ────────────────────────────────────────────────────
_redactor = PIIRedactor()


def redact_pii(text: str) -> RedactionResult:
    """Public convenience function."""
    return _redactor.redact(text)
