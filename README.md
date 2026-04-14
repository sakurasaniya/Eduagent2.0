# EduAgent — Governed, Auditable AI Content Pipeline

A production-quality two-agent system (Part 1) extended into a fully governed, auditable four-agent pipeline (Part 2) with FastAPI backend, SQLite persistence, and mandatory test coverage.

---

## Architecture Overview

```
ai_assessment/
├── agents/           # Generator, Reviewer, Refiner, Tagger
├── api/              # FastAPI app, routes, dependency injection
├── config/           # Centralised settings + structured logging
├── db/               # SQLAlchemy ORM, session factory, repository
├── models/           # Pydantic domain schemas + API response types
├── pipeline/         # AgentPipeline orchestrator + DecisionEngine
├── prompts/          # System prompt templates (plain text)
├── services/         # DeepSeek HTTP client (retry, JSON mode)
├── tests/            # 3 mandatory tests (LLM calls mocked)
└── utils/            # JSON extractor + semantic validators
```

---

## Agent Roles

| Agent | Temperature | Purpose |
|---|---|---|
| **Generator** | 0.7 | Produces draft explanation + MCQs + teacher notes. Retries once on schema failure. |
| **Reviewer** | 0.2 | Scores content on 4 dimensions (1–5). Deterministic critique with field-level feedback. |
| **Refiner** | 0.6 | Improves specific fields flagged by the reviewer. Max 2 attempts. |
| **Tagger** | 0.1 | Classifies approved content with subject, difficulty, Bloom's level. Runs only on approved content. |

---

## Pass / Fail Criteria

Documented in both `config/config.py` and `prompts/reviewer_prompt.txt`:

```
PASS if ALL of:
  ✓ Average score across (age_appropriateness + correctness + clarity + coverage) >= 3.5
  ✓ correctness score >= 3   (factual errors are never acceptable)

FAIL otherwise → trigger Refiner (max 2 attempts) → if still failing → rejected
```

The `DecisionEngine` re-evaluates these thresholds in code after every review, overriding the LLM's own `passed` field if they disagree. This prevents LLM drift on pass/fail calibration.

---

## Pipeline Flow

```
User Input (grade, topic)
        │
        ▼
┌─────────────────┐
│   Generator     │  → draft (explanation + MCQs + teacher_notes)
│   (retry ×1)    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   Reviewer      │  → scores (1–5 each) + field-level feedback
│   temp=0.2      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ DecisionEngine  │  → pass/fail (code-enforced thresholds)
└────────┬────────┘
         │
    ┌────┴─────────────────────┐
    │ FAIL (up to 2 times)     │ PASS
    ▼                          ▼
┌──────────┐            ┌────────────┐
│ Refiner  │            │  Tagger    │
│ attempt  │            │  temp=0.1  │
│ 1 or 2   │            └─────┬──────┘
└────┬─────┘                  │
     │                        ▼
     ▼                RunArtifact (approved)
  Reviewer
     │
  ┌──┴──────────────────────┐
  │ still fail after 2 tries │
  ▼
RunArtifact (rejected)
```

---

## RunArtifact — Full Audit Trail

Every run produces:
```json
{
  "run_id": "uuid",
  "input": { "grade": 5, "topic": "Fractions" },
  "attempts": [
    {
      "attempt": 1,
      "draft": { ... },
      "review": { "scores": {...}, "passed": false, "feedback": [...] },
      "refined": { ... }
    }
  ],
  "final": {
    "status": "approved | rejected",
    "content": { ... },
    "tags": { ... }
  },
  "timestamps": {
    "started_at": "2024-01-01T10:00:00",
    "finished_at": "2024-01-01T10:00:45"
  }
}
```

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/generate` | Run full pipeline, return RunArtifact |
| `GET` | `/history?user_id=...&limit=20` | Retrieve stored artifacts |
| `GET` | `/artifact/{run_id}` | Fetch single artifact by ID |
| `GET` | `/health` | Liveness check |
| `GET` | `/docs` | Interactive Swagger UI |

---

## Setup

### Prerequisites
- Python 3.10+
- DeepSeek API key from [platform.deepseek.com](https://platform.deepseek.com)

### Install
```bash
git clone <repo>
cd ai_assessment
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Configure
```bash
cp .env.example .env
# Edit .env — set DEEPSEEK_API_KEY=sk-...
```

### Run API server
```bash
uvicorn api.main:app --reload --port 8000
```

Open **http://localhost:8000/docs** for the interactive Swagger UI.

### Run tests (no API key needed — LLM calls are mocked)
```bash
pytest tests/ -v
```

---

## Orchestration Decisions

**Why DecisionEngine overrides LLM pass/fail?**
LLMs drift on their own calibration between calls. Enforcing the threshold in code makes the pass/fail decision deterministic and auditable regardless of LLM variance.

**Why separate Refiner agent instead of re-prompting Generator?**
The Refiner uses a different prompt focused on targeted editing ("fix these specific fields") rather than fresh generation. This produces more focused improvements and preserves content that already passed review.

**Why is Tagger only called on approved content?**
Tagging malformed or rejected content wastes tokens and pollutes the taxonomy index. Tags only have value if the underlying content is trustworthy.

**Why SQLite with a JSON blob column?**
The RunArtifact schema evolves frequently. A single JSON column avoids repeated migrations while the indexed columns (run_id, user_id, status, grade) support the queries we actually need.

---

## Trade-offs

| Decision | Benefit | Cost |
|---|---|---|
| Bounded refinements (max 2) | Prevents infinite loops, predictable latency | Some content that could be fixed in 3 passes gets rejected |
| Code-side pass thresholds | Deterministic, testable | Must keep config and prompt thresholds in sync |
| JSON blob persistence | Schema-flexible, zero migrations | Not queryable by sub-fields without JSON functions |
| Single shared DeepSeek client | One connection pool, one retry config | All agents share rate limits |

---

## Future Improvements

- **Streaming responses** via DeepSeek SSE for real-time UI feedback.
- **Async pipeline** using `httpx.AsyncClient` + `asyncio.gather` for parallel reviewer + tagger calls.
- **PostgreSQL** migration with JSONB column for sub-field queries.
- **Prompt versioning** — store `prompt_hash` in RunArtifact for full reproducibility.
- **Evaluation harness** — golden-set of (grade, topic) pairs with expected tag outputs for regression testing.
- **Rate limiting** on `/generate` endpoint to prevent API cost overruns.
