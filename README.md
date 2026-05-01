# AI-Powered Support Ticket Classifier

> **LangGraph + GPT-4o-mini / Gemini 1.5 Pro**  
> Phase-by-phase implementation following a modular production architecture.

---

## Architecture

```
Input Text
    │
    ▼
┌─────────────────┐
│  PII Redaction  │  ← Regex (email, CC, phone, SSN)
└────────┬────────┘
         │
         ▼
┌──────────────────────┐
│  Prompt Injection    │  ← Regex heuristics + LLM Guard
│  Check               │
└────────┬─────────────┘
         │ injection? → Fallback
         ▼
┌──────────────────────┐
│  Ticket Classification│  ← LLM with structured output + retries
└────────┬─────────────┘
         │ validation failed? → Fallback
         ▼
┌──────────────────────┐
│  LLM Output JSON     │  ← Pydantic v2 validation
│  Validation          │
└────────┬─────────────┘
         │
         ▼
┌──────────────────────┐
│  Cost Calculator     │  ← Token usage + USD cost
└──────────────────────┘
```

---

## Project Structure

```
support-ticket-classifier/
├── api/
│   └── main.py              # FastAPI app
├── demo_ui/
│   ├── index.html
│   ├── style.css
│   └── app.js
├── models/
│   ├── __init__.py
│   └── schemas.py           # Pydantic v2 models
├── modules/
│   ├── __init__.py
│   ├── classifier.py        # LangGraph pipeline
│   ├── cost_tracker.py
│   ├── injection_guard.py
│   ├── llm_client.py
│   └── pii_redaction.py
├── prompts/
│   └── classify_prompt.py
├── tests/
│   ├── test_pii.py
│   ├── test_injection.py
│   ├── test_schemas.py
│   └── test_api.py
├── logs/                    # Auto-created at runtime
├── .env.example
├── config.py
├── conftest.py
├── pytest.ini
└── requirements.txt
```

---

## Quick Start

### 1. Create & activate virtual environment

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env and add your API key
```

```env
# For OpenAI (default)
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...

# For Google Gemini
LLM_PROVIDER=google
GOOGLE_API_KEY=...
```

### 4. Run the API server

```bash
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

### 5. Open the Demo UI

Navigate to: **http://localhost:8000/ui**

Or open `demo_ui/index.html` directly in a browser (make sure the API is running at `localhost:8000`).

### 6. Test the API directly

```bash
curl -X POST http://localhost:8000/classify \
  -H "Content-Type: application/json" \
  -d '{"ticket_text": "My package is 5 days late! Order #98765", "source": "web_form"}'
```

---

## Running Tests

```bash
pytest
```

Tests run without an API key — the LLM pipeline is mocked in integration tests.

---

## Output Schema

```json
{
  "classification": {
    "issue_category": "delivery_issue",
    "assigned_team": "logistics_team",
    "priority": "critical",
    "user_sentiment": "angry",
    "confidence_score": 0.95,
    "reasoning": "Customer reports a 5-day delayed package with explicit anger.",
    "requires_human_review": true
  },
  "pii_detected": true,
  "injection_detected": false,
  "redacted_text": "My package is delayed. Email: [EMAIL REDACTED]",
  "cost_usd": 0.000048,
  "tokens_used": { "input": 71, "output": 62 }
}
```

---

## Features

| Feature | Implementation |
|---------|---------------|
| PII Redaction | Regex (email, CC, phone, SSN, IP) |
| Injection Guard | Regex heuristics + LLM meta-prompt |
| Classification | LangGraph + `with_structured_output` |
| Schema Validation | Pydantic v2 with enum enforcement |
| Retry Logic | `tenacity` — 3 attempts, exponential backoff |
| Fallback | Safe default when all retries fail |
| Cost Tracking | Token usage → USD cost → JSONL log |
| Demo UI | Vanilla HTML/CSS/JS, dark glassmorphism |
