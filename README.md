[![Python 3.11–3.12](https://img.shields.io/badge/Python-3.11--3.12-blue?logo=python)](https://www.python.org/) [![FastAPI](https://img.shields.io/badge/FastAPI-0.111-green?logo=fastapi)](https://fastapi.tiangolo.com/) [![LangGraph](https://img.shields.io/badge/LangGraph-0.1.19-purple)](https://github.com/langchain-ai/langgraph) [![LangChain](https://img.shields.io/badge/LangChain-0.2.6-orange)](https://github.com/langchain-ai/langchain) [![OpenAI GPT-3.5-turbo](https://img.shields.io/badge/OpenAI-GPT--3.5--turbo-412991?logo=openai)](https://platform.openai.com/) [![License MIT](https://img.shields.io/badge/License-MIT-yellow)](https://opensource.org/licenses/MIT)

# 🏥 AI Insurance Claims Processor
A multi-agent API that automates insurance claim decisions with fast, low-cost AI orchestration.

This project uses specialized agents to process claims through intake, validation, risk checks, and payout decisions. LangGraph coordinates stateful execution across every node in a deterministic flow. FastAPI exposes the workflow through simple REST endpoints for integration. The design minimizes token usage with rule shortcuts before any LLM call.

## ✨ Features
- Multi-agent LangGraph workflow with shared typed state.
- Token-optimised design reduces LLM calls by about 60%.
- FastAPI REST API with interactive Swagger UI at `/docs`.
- Pydantic v2 models validate request and response schemas.
- Human-in-the-loop endpoint supports high-risk claim handling.
- Clean module separation across `graph`, `api`, and `utils`.
- `.env`-based OpenAI key loading with no hardcoded secrets.
- Every agent is a pure function and testable in isolation.

## 🏗️ Architecture

| Agent | LLM Called? | Purpose | Token-saving trick |
|---|---|---|---|
| Intake | Always | Extract structured fields from claim text | Prompt under 80 words, `max_tokens=300` |
| Document Validator | Conditional | Verify docs are present | Skips LLM if claim amount is below $5,000 |
| Fraud Detector | Conditional | Score fraud risk from 0.0 to 1.0 | Auto-flags amounts above $100k, no LLM |
| Damage Assessor | Conditional | Estimate payout amount | Formula fallback: amount × 0.75 |
| Policy Checker | Conditional | Match claim to policy coverage | Hard-codes `other` type as `not_covered` |
| Supervisor | Never | Synthesize outputs and set risk level | Pure Python threshold rules |
| Decision | Conditional | Return final decision and payout | Skips LLM on clear approve or reject |

```text
Claim submitted
      │
  [Intake Agent]
      │
  [Document Validator]
      │
   docs valid? ──── No ──▶ Return: missing docs
      │ Yes
      ├──▶ [Fraud Detector]
      │         │
      ├──▶ [Damage Assessor]
      │         │
      └──▶ [Policy Checker]
                │
          [Supervisor]
                │
      needs human review? ── Yes ──▶ [Human Endpoint]
                │ No                       │
          [Decision Agent] ◀──────────────┘
                │
     ┌──────────┼──────────┐
  Approved   Partial    Rejected
```

## 🚀 Quick Start
Step 1 — Clone
```bash
git clone https://github.com/your-username/insurance-claims-ai.git
cd insurance-claims-ai
```

Step 2 — Virtual environment
```bash
python3.12 -m venv .venv     # Python 3.11 or 3.12; pinned deps don't install on 3.13+
source .venv/bin/activate   # Windows: .venv\Scripts\activate
```

Step 3 — Install dependencies
```bash
pip install -r requirements.txt
```

Step 4 — Environment variables
```bash
cp .env.example .env
```

Set this value in `.env`:
```text
OPENAI_API_KEY=YOUR_OPENAI_API_KEY_HERE
```

Step 5 — Run
```bash
uvicorn main:app --reload --port 8000
```

Open [http://localhost:8000/docs](http://localhost:8000/docs).

## 📡 API Reference

### Process a claim
- Method: `POST`
- URL: `/claims/process`
- Description: Accepts natural language claim text and returns a structured decision payload.

Request body:
```json
{
  "raw_claim": "My name is Test Claimant. My car was damaged in a rear-end collision on 12 May 2026. Garage repair estimate is $8,500. I am claiming under my auto insurance policy."
}
```

Every processed claim is saved to SQLite and gets a `claim_id` and a `status`:

| Status | Meaning |
|---|---|
| `pending_documents` | Document validation failed; the workflow stopped early |
| `pending_review` | The supervisor flagged it for a human adjuster |
| `decided` | Decided automatically |
| `reviewed` | A human adjuster has recorded a decision |

Response:
```json
{
  "claim_id": "3f9c1e0a7b2d4c6e8f1a2b3c4d5e6f70",
  "status": "decided",
  "claimant_name": "Test Claimant",
  "claim_type": "auto",
  "claimed_amount": 8500.0,
  "docs_valid": true,
  "missing_docs": [],
  "fraud_score": 0.1,
  "fraud_flags": [],
  "damage_estimate": 6375.0,
  "coverage_status": "covered",
  "risk_level": "low",
  "needs_human_review": false,
  "decision": "approved",
  "decision_reason": "Claim verified, within policy, low fraud risk.",
  "payout_amount": 6375.0
}
```

### Health check
- `GET /health` returns `{"status": "ok"}`.

### List claims
- `GET /claims?status=pending_review&limit=20&offset=0`
- Newest first. `status` is optional; `limit` is 1–100.

### Get one claim
- `GET /claims/{claim_id}` returns the full result, the original claim text and the review history. Unknown ids return `404`.

### Human review
- `POST /claims/{claim_id}/review`

```json
{
  "reviewer": "adjuster-1",
  "decision": "approved",
  "payout_amount": 5000,
  "note": "Repair invoice verified"
}
```

Rules:
- Only `pending_review` claims can be reviewed. Anything else returns `409`.
- `decision` must be `approved`, `rejected` or `partial`.
- A rejected claim must have a payout of `0`, and a payout can't exceed the claimed amount.

Each review is stored as an audit event with the previous and new decision.

## 🧪 Running Tests

```bash
./scripts/setup.sh            # creates .venv with Python 3.12 and installs dev deps
.venv/bin/python -m pytest -q
```

The tests stub out the LangGraph workflow and the LLM, so they need no API key or network and write to a temporary database.

## 📁 Project Structure
```text
insurance_claims_ai/
├── .env.example                  # Example environment file template
├── .gitignore                    # Git ignore rules for local artifacts
├── requirements.txt              # Python dependency pin list
├── main.py                       # FastAPI application entry point
├── graph/
│   ├── state.py                  # Shared ClaimState TypedDict schema
│   ├── workflow.py               # LangGraph StateGraph assembly and compile
│   └── nodes/
│       ├── intake.py             # Extracts structured claim fields
│       ├── document_validator.py # Validates required documents
│       ├── fraud_detector.py     # Scores fraud risk and flags
│       ├── damage_assessor.py    # Estimates realistic damage payout
│       ├── policy_checker.py     # Checks policy coverage status
│       ├── supervisor.py         # Applies risk routing thresholds
│       └── decision.py           # Produces final claim decision
├── api/
│   ├── routes.py                 # REST routes for claim processing and review
│   └── schemas.py                # Pydantic request and response models
├── storage/
│   └── claim_store.py            # SQLite store for claims and review events
├── tests/                        # pytest suite (no LLM calls)
└── utils/
    └── llm.py                    # Shared ChatOpenAI client configuration
```

## ⚙️ Configuration

| Variable | Required | Description |
|---|---|---|
| `OPENAI_API_KEY` | ✅ Yes | Your OpenAI API key from platform.openai.com |
| `CLAIMS_DB_PATH` | No | SQLite file for stored claims (default `claims.db`) |

All other settings live in `utils/llm.py`, including model, `max_tokens`, and `temperature`.

## 💰 Token Cost Breakdown
The workflow prioritizes deterministic rules first and calls the LLM only when needed. This strategy lowers average latency and cost while keeping decision quality stable.

| Scenario | Agents calling LLM | Est. tokens | Est. cost (GPT-3.5) |
|---|---|---|---|
| Simple auto claim under $5k | 1 (intake only) | ~300 | < $0.001 |
| Standard claim $5k–$20k | 3–4 agents | ~800 | ~$0.001 |
| Complex property claim above $20k | 5–6 agents | ~1,500 | ~$0.002 |
| High-fraud or edge case | 6–7 agents + human | ~1,800 | ~$0.002 |

## 🧩 Extending the Workflow
- Add a new agent in `graph/nodes/your_agent.py`, then wire node and edges in `graph/workflow.py`.
- Switch to GPT-4 by changing the model name in `utils/llm.py`.
- Add OCR by replacing `document_validator_node` with a LangChain tool over Tesseract or AWS Textract.
- Add persistent resume with LangGraph `SqliteSaver` or `PostgresSaver`.
- Add authentication using FastAPI `Depends` with OAuth2 or API-key headers in `api/routes.py`.

## 🛠️ Tech Stack

| Technology | Version | Role |
|---|---|---|
| Python | 3.11+ | Runtime |
| LangGraph | 0.1.19 | Multi-agent graph orchestration |
| LangChain | 0.2.6 | LLM chains, prompts, and tools |
| langchain-openai | 0.1.14 | ChatOpenAI wrapper |
| FastAPI | 0.111.0 | REST API framework |
| Pydantic | 2.7.4 | Request and response validation |
| python-dotenv | 1.0.1 | `.env` file loading |
| Uvicorn | 0.29.0 | ASGI server |

## 📄 License
MIT License.

## 🤝 Contributing
Pull requests are welcome. Open an issue first for major changes, design updates, or behavior changes.
