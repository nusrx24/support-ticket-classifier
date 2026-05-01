"""
modules/cost_tracker.py
Tracks token usage and calculates cost per request.
Logs each request to a JSONL file for audit purposes.
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from config import (
    COST_LOG_PATH,
    GEMINI_MODEL,
    GEMINI_PRICING,
    LLM_PROVIDER,
    OPENAI_MODEL,
    OPENAI_PRICING,
)

logger = logging.getLogger(__name__)


@dataclass
class UsageRecord:
    model: str
    provider: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    cost_usd: float
    timestamp: float = field(default_factory=time.time)


class CostTracker:
    """Calculates and logs LLM usage cost."""

    def calculate(
        self,
        input_tokens: int,
        output_tokens: int,
    ) -> UsageRecord:
        if LLM_PROVIDER == "google":
            model  = GEMINI_MODEL
            prices = GEMINI_PRICING.get(model, {"input": 0.0, "output": 0.0})
        else:
            model  = OPENAI_MODEL
            prices = OPENAI_PRICING.get(model, {"input": 0.0, "output": 0.0})

        cost = (input_tokens * prices["input"] + output_tokens * prices["output"]) / 1_000_000

        record = UsageRecord(
            model=model,
            provider=LLM_PROVIDER,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
            cost_usd=round(cost, 8),
        )

        logger.info(
            "Cost – model: %s | in: %d | out: %d | total: $%.6f",
            model, input_tokens, output_tokens, cost,
        )
        self._log_to_file(record)
        return record

    def _log_to_file(self, record: UsageRecord) -> None:
        try:
            with open(COST_LOG_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps(asdict(record)) + "\n")
        except Exception as e:
            logger.warning("Could not write cost log: %s", e)


# ── Module-level singleton ────────────────────────────────────────────────────
_tracker = CostTracker()


def track_cost(input_tokens: int, output_tokens: int) -> UsageRecord:
    return _tracker.calculate(input_tokens, output_tokens)
