"""
tests/test_schemas.py — Unit tests for Pydantic schema validation.
"""
import pytest
from pydantic import ValidationError

from models.schemas import (
    FallbackResponse,
    IssueCategory,
    Priority,
    Sentiment,
    TicketClassification,
    TicketRequest,
)


def make_valid_classification(**overrides):
    data = {
        "issue_category": "delivery_issue",
        "assigned_team": "logistics_team",
        "priority": "high",
        "user_sentiment": "angry",
        "confidence_score": 0.90,
        "reasoning": "Customer reports a delayed package.",
        "requires_human_review": False,
    }
    data.update(overrides)
    return TicketClassification(**data)


class TestTicketClassification:
    def test_valid_construction(self):
        cls = make_valid_classification()
        assert cls.issue_category == IssueCategory.DELIVERY_ISSUE
        assert cls.priority == Priority.HIGH

    def test_confidence_bounds(self):
        with pytest.raises(ValidationError):
            make_valid_classification(confidence_score=1.5)
        with pytest.raises(ValidationError):
            make_valid_classification(confidence_score=-0.1)

    def test_invalid_category_rejected(self):
        with pytest.raises(ValidationError):
            make_valid_classification(issue_category="unknown_garbage")

    def test_invalid_priority_rejected(self):
        with pytest.raises(ValidationError):
            make_valid_classification(priority="super_urgent")

    def test_critical_auto_flags_review(self):
        cls = make_valid_classification(priority="critical", requires_human_review=False)
        # Validator should auto-set requires_human_review=True for critical
        assert cls.requires_human_review is True

    def test_low_confidence_auto_flags_review(self):
        cls = make_valid_classification(confidence_score=0.3, requires_human_review=False)
        assert cls.requires_human_review is True


class TestTicketRequest:
    def test_too_short_rejected(self):
        with pytest.raises(ValidationError):
            TicketRequest(ticket_text="Hi")

    def test_valid_request(self):
        req = TicketRequest(ticket_text="My order is delayed.", source="email")
        assert req.source == "email"


class TestFallbackResponse:
    def test_defaults(self):
        fb = FallbackResponse()
        assert fb.confidence_score == 0.0
        assert fb.requires_human_review is True
        assert fb.assigned_team == "customer_support"
