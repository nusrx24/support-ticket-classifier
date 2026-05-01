"""
modules/classifier.py
Core LangGraph-based classification pipeline.

Pipeline nodes (matching the architecture diagram):
  Input → PII Redaction → Injection Check → Ticket Classification
       → JSON Validation → Cost Calculator
              ↓ (validation failed)
          Fallback
"""
from __future__ import annotations

import logging
from typing import Optional, TypedDict

from langchain_core.messages import AIMessage
from langgraph.graph import END, StateGraph
from pydantic import ValidationError
from tenacity import retry, stop_after_attempt, wait_exponential

from models.schemas import FallbackResponse, TicketClassification
from modules.cost_tracker import track_cost
from modules.injection_guard import InjectionCheckResult, check_injection
from modules.llm_client import get_llm_client
from modules.pii_redaction import RedactionResult, redact_pii
from prompts.classify_prompt import classification_prompt

logger = logging.getLogger(__name__)


# ── Graph State ───────────────────────────────────────────────────────────────

class GraphState(TypedDict, total=False):
    # Input
    raw_text: str

    # After PII redaction
    redaction_result: RedactionResult

    # After injection check
    injection_result: InjectionCheckResult

    # After classification
    llm_response: AIMessage
    classification: Optional[TicketClassification]

    # After cost calculation
    input_tokens: int
    output_tokens: int
    cost_usd: float

    # Control flow
    error: Optional[str]
    used_fallback: bool


# ── Nodes ─────────────────────────────────────────────────────────────────────

def node_pii_redaction(state: GraphState) -> GraphState:
    """Node 1: Redact PII from raw ticket text."""
    result = redact_pii(state["raw_text"])
    return {**state, "redaction_result": result}


def node_injection_check(state: GraphState) -> GraphState:
    """Node 2: Detect prompt injection in the (redacted) text."""
    text = state["redaction_result"].redacted_text
    result = check_injection(text)
    return {**state, "injection_result": result}


def route_after_injection(state: GraphState) -> str:
    """Conditional edge: if injection detected → fallback, else → classify."""
    if state["injection_result"].is_injection:
        logger.warning("Routing to fallback due to injection detection.")
        return "fallback"
    return "classify"


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8))
def _call_llm(text: str) -> tuple[TicketClassification, int, int]:
    """Call LLM with retry. Returns (classification, input_tokens, output_tokens)."""
    llm = get_llm_client()
    structured_llm = llm.with_structured_output(TicketClassification)
    chain = classification_prompt | structured_llm

    result = chain.invoke({"ticket_text": text})

    # Extract token usage from the underlying response if available
    input_tokens  = getattr(result, "__input_tokens__", 0)
    output_tokens = getattr(result, "__output_tokens__", 0)

    # Fallback token estimation (rough: 4 chars ≈ 1 token)
    if input_tokens == 0:
        input_tokens  = len(text) // 4
        output_tokens = 80  # typical classification response

    return result, input_tokens, output_tokens


def node_classify(state: GraphState) -> GraphState:
    """Node 3: Call the LLM to classify the ticket (with retries)."""
    text = state["redaction_result"].redacted_text
    try:
        classification, in_tok, out_tok = _call_llm(text)
        return {
            **state,
            "classification": classification,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "error": None,
        }
    except Exception as e:
        logger.error("Classification failed after retries: %s", e)
        return {**state, "error": str(e)}


def route_after_classify(state: GraphState) -> str:
    """Conditional edge: validation failed → fallback, else → cost."""
    if state.get("error") or state.get("classification") is None:
        return "fallback"
    return "cost_calculator"


def node_validate_output(state: GraphState) -> GraphState:
    """Node 4: Validate that the Pydantic model is well-formed."""
    cls = state.get("classification")
    if cls is None:
        return {**state, "error": "No classification produced"}
    try:
        # Re-validate by constructing from model_dump (catches edge-case enum mismatches)
        TicketClassification(**cls.model_dump())
        return state
    except ValidationError as e:
        logger.error("Output validation failed: %s", e)
        return {**state, "error": str(e), "classification": None}


def node_cost_calculator(state: GraphState) -> GraphState:
    """Node 5: Track cost and attach to state."""
    record = track_cost(
        state.get("input_tokens", 0),
        state.get("output_tokens", 0),
    )
    return {**state, "cost_usd": record.cost_usd}


def node_fallback(state: GraphState) -> GraphState:
    """Fallback node: produce safe default classification."""
    logger.info("Fallback node activated.")
    fb = FallbackResponse()
    classification = TicketClassification(
        issue_category=fb.issue_category,    # type: ignore[arg-type]
        assigned_team=fb.assigned_team,      # type: ignore[arg-type]
        priority=fb.priority,                # type: ignore[arg-type]
        user_sentiment=fb.user_sentiment,    # type: ignore[arg-type]
        confidence_score=fb.confidence_score,
        reasoning=fb.reasoning,
        requires_human_review=fb.requires_human_review,
    )
    return {
        **state,
        "classification": classification,
        "cost_usd": 0.0,
        "used_fallback": True,
    }


# ── Build LangGraph ───────────────────────────────────────────────────────────

def build_graph() -> StateGraph:
    workflow = StateGraph(GraphState)

    # Register nodes
    workflow.add_node("pii_redaction",   node_pii_redaction)
    workflow.add_node("injection_check", node_injection_check)
    workflow.add_node("classify",        node_classify)
    workflow.add_node("validate_output", node_validate_output)
    workflow.add_node("cost_calculator", node_cost_calculator)
    workflow.add_node("fallback",        node_fallback)

    # Edges
    workflow.set_entry_point("pii_redaction")
    workflow.add_edge("pii_redaction", "injection_check")
    workflow.add_conditional_edges(
        "injection_check",
        route_after_injection,
        {"classify": "classify", "fallback": "fallback"},
    )
    workflow.add_edge("classify", "validate_output")
    workflow.add_conditional_edges(
        "validate_output",
        route_after_classify,
        {"cost_calculator": "cost_calculator", "fallback": "fallback"},
    )
    workflow.add_edge("cost_calculator", END)
    workflow.add_edge("fallback", END)

    return workflow.compile()


# ── Singleton compiled graph ──────────────────────────────────────────────────
_graph = build_graph()


def run_pipeline(ticket_text: str) -> GraphState:
    """Run the full classification pipeline and return the final state."""
    logger.info("graph | Starting pipeline for ticket of %d chars", len(ticket_text))
    final_state = _graph.invoke({"raw_text": ticket_text})
    return final_state
