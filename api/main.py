"""
api/main.py — FastAPI application entry point.
"""
from __future__ import annotations

import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

# Add project root to path so imports work when uvicorn is run from any cwd
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import APP_ENV, GEMINI_MODEL, LLM_PROVIDER, LOG_LEVEL, OPENAI_MODEL
from models.schemas import FallbackResponse, TicketRequest, TicketResponse
from modules.classifier import run_pipeline

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, "INFO"),
    format="%(levelname)-8s %(name)s | %(message)s",
)
logger = logging.getLogger("api")


# ── Lifespan ──────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    model_name = GEMINI_MODEL if LLM_PROVIDER == "google" else OPENAI_MODEL
    logger.info(
        "\n%s\n  Model          : %s\n  Prompt Version : v2\n  PII Redaction  : enabled\n  Cost Tracking  : enabled\n%s",
        "─" * 46 + "\n  AI-Powered Support Ticket Classifier",
        model_name,
        "─" * 46,
    )
    yield
    logger.info("Application shutdown.")


# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="AI-Powered Support Ticket Classifier",
    description="Classifies support tickets with PII redaction, injection guardrails, and cost tracking.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Demo UI path
demo_ui_path = Path(__file__).resolve().parent.parent / "demo_ui"


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/", include_in_schema=False)
async def serve_index():
    """Serve the demo UI index at root."""
    return FileResponse(str(demo_ui_path / "index.html"))

@app.get("/style.css", include_in_schema=False)
async def serve_css():
    return FileResponse(str(demo_ui_path / "style.css"), media_type="text/css")

@app.get("/app.js", include_in_schema=False)
async def serve_js():
    return FileResponse(str(demo_ui_path / "app.js"), media_type="application/javascript")


@app.get("/health")
async def health():
    return {"status": "ok", "provider": LLM_PROVIDER}


@app.post("/classify", response_model=TicketResponse)
async def classify_ticket(request: TicketRequest):
    """
    Main classification endpoint.
    Accepts raw ticket text and returns a fully validated TicketResponse.
    """
    logger.info("POST /classify | source: %s | chars: %d", request.source, len(request.ticket_text))

    state = run_pipeline(request.ticket_text)
    classification = state.get("classification")
    redaction      = state.get("redaction_result")
    injection      = state.get("injection_result")

    if classification is None:
        raise HTTPException(status_code=500, detail="Classification pipeline returned no result.")

    return TicketResponse(
        classification=classification,
        pii_detected=redaction.pii_detected if redaction else False,
        injection_detected=injection.is_injection if injection else False,
        redacted_text=redaction.redacted_text if redaction else request.ticket_text,
        cost_usd=state.get("cost_usd", 0.0),
        tokens_used={
            "input":  state.get("input_tokens", 0),
            "output": state.get("output_tokens", 0),
        },
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception: %s", exc, exc_info=True)
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})


# ── Dev runner ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    uvicorn.run(
        "api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=(APP_ENV == "development"),
        log_level=LOG_LEVEL.lower(),
    )
