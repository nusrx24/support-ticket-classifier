"""
models/schemas.py — Pydantic v2 models for the ticket classification output.
"""
from __future__ import annotations

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


# ── Enum definitions ──────────────────────────────────────────────────────────

class IssueCategory(str, Enum):
    DELIVERY_ISSUE   = "delivery_issue"
    BILLING          = "billing"
    TECHNICAL        = "technical"
    LOGIN            = "login"
    RETURNS_REFUNDS  = "returns_refunds"
    ACCOUNT_MGMT     = "account_management"
    PRODUCT_INQUIRY  = "product_inquiry"
    OTHER            = "other"


class AssignedTeam(str, Enum):
    LOGISTICS        = "logistics_team"
    BILLING          = "billing_team"
    TECH_SUPPORT     = "tech_support_team"
    CUSTOMER_SUPPORT = "customer_support"
    ACCOUNT_MGMT     = "account_management_team"


class Priority(str, Enum):
    LOW      = "low"
    MEDIUM   = "medium"
    HIGH     = "high"
    CRITICAL = "critical"


class Sentiment(str, Enum):
    HAPPY       = "happy"
    NEUTRAL     = "neutral"
    FRUSTRATED  = "frustrated"
    ANGRY       = "angry"


# ── Core Output Schema ─────────────────────────────────────────────────────────

class TicketClassification(BaseModel):
    """Structured output produced by the classification LLM."""

    issue_category: IssueCategory = Field(
        description="The primary category of the support ticket."
    )
    assigned_team: AssignedTeam = Field(
        description="The internal team that should handle this ticket."
    )
    priority: Priority = Field(
        description="Urgency level for routing."
    )
    user_sentiment: Sentiment = Field(
        description="The emotional tone of the customer."
    )
    confidence_score: float = Field(
        ge=0.0, le=1.0,
        description="Model confidence in its classification (0.0 – 1.0)."
    )
    reasoning: str = Field(
        description="Short human-readable explanation for the classification."
    )
    requires_human_review: bool = Field(
        default=False,
        description="True if confidence is low or priority is CRITICAL."
    )

    @field_validator("requires_human_review", mode="before")
    @classmethod
    def auto_flag_review(cls, v, info):
        """Auto-set requires_human_review when conditions warrant it."""
        data = info.data
        if data.get("priority") == Priority.CRITICAL:
            return True
        if data.get("confidence_score", 1.0) < 0.5:
            return True
        return v


# ── API Request / Response wrappers ───────────────────────────────────────────

class TicketRequest(BaseModel):
    ticket_text: str = Field(
        min_length=5,
        description="Raw customer ticket text from web form or email."
    )
    source: str = Field(
        default="web_form",
        description="Origin of the ticket: 'web_form' or 'email'."
    )


class TicketResponse(BaseModel):
    classification: TicketClassification
    pii_detected: bool
    injection_detected: bool
    redacted_text: str
    cost_usd: float
    tokens_used: dict

class FallbackResponse(BaseModel):
    """Returned when all retries fail or injection is detected."""
    issue_category: str = "other"
    assigned_team: str  = "customer_support"
    priority: str       = "medium"
    user_sentiment: str = "neutral"
    confidence_score: float = 0.0
    reasoning: str      = "Automatic fallback: classification failed after all retries"
    requires_human_review: bool = True
