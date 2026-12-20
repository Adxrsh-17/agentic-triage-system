# IMPROVEMENT_PLAN.md — Smart Triage AI (agentic-triage-system)

> **How to use this file:** Put it in the repo root and give it to a coding agent (Claude Code, Cursor, Copilot agent, etc.) with this prompt:
> *"Read IMPROVEMENT_PLAN.md fully, then execute every phase in order. Commit after each phase. Do not skip the evaluation phase. Report any deviation."*

---

## 0. Context and goal

**Repo:** a Streamlit healthcare triage assistant built on a LangGraph `StateGraph`:
`Supervisor → Intake → Risk → Safety → (Human Review | Finish)`, with Pinecone-ready patient memory.

**Problems to fix (from review):**

| # | Problem | Fixed in |
|---|---------|----------|
| 1 | Graph nodes are deterministic/rule-based, so there is little real AI/ML | Phase 1 |
| 2 | "Embedding" is a fake 64-dim deterministic hash, so memory is decorative | Phase 2 |
| 3 | No evaluation, metrics, or baseline comparison | Phase 3 |
| 4 | No automated tests or CI | Phase 4 |
| 5 | Thin repo: no description, topics, demo, screenshots, limitations | Phase 5 |
| 6 | Unsupported medical-safety implications | Phase 6 |

**Goal:** a B.Tech final-year AI/ML portfolio project that survives technical interview questioning. Every claim in the README must be backed by code or measured numbers.

**Hard rules**
- Never claim clinical validity. This is an educational prototype, not a medical device.
- Never invent metrics. Every number in the README must come from running `eval/run_eval.py`.
- Safety invariant: **the system may escalate risk but must never de-escalate risk below what the rule-based red-flag check says.**
- Keep the app runnable with **no API keys** (offline fallback mode). Keys only enable better modes.
- Commit after each phase with a clear message (`phase-1: ...`).

---

## Phase 0 — Audit (do first, 10 minutes)

1. Read `app.py`, `agent/multi_agent.py`, `sitecustomize.py`, `scripts/`, `requirements.txt`, `.env.example`.
2. Write `docs/audit.md` (short) listing: what each node actually does, where Groq/Pinecone are used, dead or legacy code (e.g. old ReAct path), and anything in `sitecustomize.py` that is a hack.
3. Remove or clearly isolate dead code. If the legacy ReAct path stays, move it to `agent/legacy/` and mark it deprecated.
4. Restructure (only if it does not break things) into:

```
agent/
  __init__.py
  graph.py            # StateGraph wiring only
  state.py            # TypedDict / Pydantic state
  schemas.py          # Pydantic models (IntakeResult, RiskResult, SafetyResult)
  llm.py              # LLM client factory + retry + JSON-mode helpers
  rules.py            # deterministic red-flag rules (the safety floor)
  nodes/
    supervisor.py
    intake.py
    risk.py
    safety.py
    human_review.py
  memory/
    embeddings.py
    store.py          # PatientMemory interface + Pinecone + local impls
eval/
  cases.jsonl
  run_eval.py
  results/            # generated reports
tests/
docs/
.github/workflows/ci.yml
```

---

## Phase 1 — Make Intake and Risk genuinely LLM-driven (hybrid design)

**Design principle:** LLM for understanding, rules as a safety floor.

### 1.1 Pydantic schemas (`agent/schemas.py`)

```python
from enum import Enum
from pydantic import BaseModel, Field
from typing import List, Optional

class RiskLevel(str, Enum):
    ROUTINE = "routine"      # self-care / GP in days
    URGENT = "urgent"        # see doctor within 24h
    EMERGENCY = "emergency"  # immediate care

class IntakeResult(BaseModel):
    symptoms: List[str]
    duration: Optional[str] = None
    severity_hint: Optional[str] = None
    age: Optional[int] = None
    conditions: List[str] = Field(default_factory=list)
    medications: List[str] = Field(default_factory=list)
    missing_info: List[str] = Field(default_factory=list)

class RiskResult(BaseModel):
    level: RiskLevel
    score: float = Field(ge=0, le=1)
    red_flags: List[str] = Field(default_factory=list)
    rationale: str
    source: str  # "llm" | "rules" | "hybrid"
```

### 1.2 LLM client (`agent/llm.py`)

- Use `langchain-groq` (`ChatGroq`) with `.with_structured_output(<PydanticModel>)`.
- Model name from env `LLM_MODEL` (default a current Groq-hosted model; do not hardcode in logic).
- `temperature=0`, timeout, and 2 retries with exponential backoff.
- On any failure (no key, network, parse error) → return `None` so callers fall back to rules.
- Wrap calls so the node records `source` and latency in state for later display and eval.

### 1.3 Rules module (`agent/rules.py`)

Move all deterministic logic here as the **safety floor**:
- Emergency red-flag patterns: chest pain, difficulty breathing, stroke signs (face droop, slurred speech, one-sided weakness), severe bleeding, loss of consciousness, seizure, suicidal ideation, anaphylaxis signs, etc.
- Expose `rule_risk(text, intake) -> RiskResult` and `detect_red_flags(text) -> list[str]`.
- Handle simple negation ("no chest pain") with a small negation-window check, and document its limits.
- Keep the list in a data structure (dict/YAML), not buried in if-chains, so it is easy to extend and test.

### 1.4 Intake node (`agent/nodes/intake.py`)

1. Try LLM structured extraction → `IntakeResult`.
2. If LLM unavailable/fails → regex/keyword fallback producing the same schema.
3. Store result and `source` in state.

### 1.5 Risk node (`agent/nodes/risk.py`) — hybrid logic

```
llm_result   = llm_assess(intake, memory_context)      # may be None
rule_result  = rule_risk(text, intake)                 # always computed

final_level = max_severity(llm_result.level if llm_result else ROUTINE, rule_result.level)
source      = "hybrid" if llm_result else "rules"
red_flags   = union of both
```

- `max_severity` order: routine < urgent < emergency. **Never lower than the rule result.**
- Log disagreements between LLM and rules (state field `disagreement: bool`). These are great for the eval and the interview.

### 1.6 Safety node

- If LLM available: generate the user-facing message with a strict system prompt (no diagnosis, no drug dosing, always recommend professional care when level ≥ urgent, include emergency number guidance for emergency).
- Post-validate output with a deterministic checker: must contain disclaimer, must not contain blacklisted patterns (e.g. "you have <disease>", dosage instructions). If it fails → fall back to a templated safe message.
- Emergency level **always** routes to Human Review (existing behavior; keep and test it).

### 1.7 Supervisor

Keep it simple and deterministic (routing is not where an LLM adds value). Document **why** in `docs/architecture.md` — interviewers like justified design choices.

**Acceptance for Phase 1**
- With `GROQ_API_KEY` set → Intake and Risk use the LLM (`source` shows `llm`/`hybrid`).
- With no key → app still works end-to-end via rules.
- Unit test proves LLM `routine` + rules `emergency` ⇒ final `emergency`.

---

## Phase 2 — Real embeddings and useful memory

### 2.1 Embeddings (`agent/memory/embeddings.py`)

- Use `sentence-transformers` with `all-MiniLM-L6-v2` (384-dim), lazy-loaded and cached.
- Interface: `embed(texts: list[str]) -> np.ndarray` (L2-normalized).
- Offline-safe: if the model cannot be downloaded, fall back to a TF-IDF or hashing embedding and **log a warning**. Do not silently pretend it is semantic.

### 2.2 Memory store (`agent/memory/store.py`)

Define an interface:

```python
class PatientMemory(Protocol):
    def add_encounter(self, patient_id: str, text: str, metadata: dict) -> None: ...
    def search(self, patient_id: str, query: str, k: int = 3) -> list[dict]: ...
```

Implementations:
- `LocalMemory` — in-process, cosine similarity with numpy. Default.
- `PineconeMemory` — uses namespace per patient or metadata filter by `patient_id`. Index dimension must match the embedding model (**update `.env.example`: `PINECONE_DIMENSION=384`**).
- Factory picks Pinecone only if key and index are valid, otherwise Local (log which one is active, and show it in the Streamlit sidebar).

### 2.3 Make memory actually matter

- In Risk node: retrieve top-k past encounters + stored conditions for the patient and pass them into the LLM prompt (e.g. past cardiac history + chest tightness → higher concern).
- Add a rule-side use too: known conditions (e.g. diabetes, heart disease) can **raise** the urgency of certain symptom patterns.
- Show "Relevant history used" in the UI so the effect is visible and demoable.

**Acceptance for Phase 2**
- Test: patient with stored "history of cardiac issues" + new "chest tightness on exertion" yields retrieval of that record and risk ≥ urgent.
- No remaining "deterministic 64-dim embedding" code or docs.

---

## Phase 3 — Evaluation (the most important phase for ML credibility)

### 3.1 Dataset (`eval/cases.jsonl`)

Create **at least 100 labeled cases**, one JSON per line:

```json
{"id": "c001", "text": "I have severe chest pain spreading to my left arm since this morning", "label": "emergency", "category": "cardiac", "tags": ["red_flag"]}
```

Requirements:
- Roughly balanced: ~35 routine, ~35 urgent, ~30 emergency.
- Include **hard cases**: negations ("no chest pain, just a cold"), vague wording, typos, Hinglish/Indian-English phrasing, mixed symptoms, chronic-condition context, minimization ("it's probably nothing but I can't feel my left arm").
- Include a `category` field (cardiac, respiratory, neuro, GI, injury, mental health, infection, other).
- **Write or review labels yourself.** If an LLM helps draft cases, you must manually verify every label. Add a note in `eval/README.md` that the data is **synthetic, author-labeled, not clinically validated**, and that LLM-drafted cases risk circularity.
- Split: `dev` (used while tuning) and `test` (frozen, never tuned on). Use a `split` field, ~60/40.

### 3.2 Runner (`eval/run_eval.py`)

CLI: `python -m eval.run_eval --mode {rules,llm,hybrid} --split test`

- Run each case through the real graph with `mode` forced (add a config switch; do not duplicate logic).
- Store predictions to `eval/results/<mode>_<split>.jsonl`.
- Compute and print/save:
  - Overall accuracy, macro-F1
  - **Per-class precision/recall, with emergency recall highlighted** (primary safety metric)
  - Confusion matrix (save PNG with matplotlib)
  - **Under-triage rate** (predicted less severe than label) vs **over-triage rate**
  - Per-category breakdown
  - Latency p50/p95 (LLM modes)
  - LLM-vs-rules disagreement rate
- Write `eval/results/summary.md` with a comparison table across the three modes.
- If `GROQ_API_KEY` is missing, run `rules` only and say so clearly. Do **not** fabricate LLM results.

### 3.3 Error analysis

Create `docs/error_analysis.md` after running: list the top misclassified cases (especially under-triage), the likely cause of each, and one concrete improvement made or proposed. This file is gold in interviews.

**Acceptance for Phase 3**
- `make eval` (or documented command) reproduces the table.
- README results table is copied from `eval/results/summary.md`, not hand-written.

---

## Phase 4 — Tests and CI

### 4.1 Tests (`tests/`, pytest)

- `test_rules.py`: each red-flag pattern, negation handling, and edge cases.
- `test_risk_hybrid.py`: safety invariant (never below rules), disagreement flag, fallback with LLM mocked to fail.
- `test_graph_routing.py`: low-risk path ends at Finish with no approval prompt; high-risk path reaches Human Review (matches the README manual checks).
- `test_safety_validator.py`: blocked phrases, disclaimer presence, templated fallback.
- `test_memory.py`: add/search roundtrip for `LocalMemory`; Pinecone tests skipped without credentials (`pytest.mark.skipif`).
- Mock all network/LLM calls; tests must pass offline with **no keys**.

### 4.2 CI (`.github/workflows/ci.yml`)

- Trigger on push and PR.
- Python 3.11, cache pip, install requirements, run `ruff check .` and `pytest -q`.
- Add `ruff` config in `pyproject.toml`, and add `requirements-dev.txt` (pytest, ruff, matplotlib, scikit-learn).
- Add a CI status badge to the README.

---

## Phase 5 — Repo polish and demo

1. **GitHub metadata:** set description and topics: `langgraph`, `multi-agent`, `healthcare-ai`, `streamlit`, `pinecone`, `llm`, `rag`, `triage`, `human-in-the-loop`. (If you cannot set these via CLI, list them in the final report for manual setup.)
2. **README.md rewrite**, in this order:
   1. One-line pitch + CI badge + demo link/GIF
   2. Problem statement and why triage
   3. Architecture diagram (Mermaid in README + generated PNG from `scripts/generate_architecture_diagram.py`)
   4. Key design decisions (hybrid LLM + rules safety floor; human-in-the-loop; why a deterministic supervisor)
   5. Results table from Phase 3 (with dataset caveats)
   6. Quickstart (works without keys) and full-mode setup with keys
   7. Project structure
   8. **Limitations and ethics** (Phase 6)
   9. Future work
3. **Docs:** update `docs/architecture.md` to match the real final code; add a sequence of the two example flows.
4. **Streamlit UI improvements:**
   - Sidebar showing mode (LLM/rules), memory backend (Pinecone/Local), and model name
   - Per-run "trace" expander: each node's output, `source`, latency, red flags, disagreement flag
   - Persistent disclaimer banner
5. **Demo:** add `docs/demo.gif` or screenshots of both flows. Add deployment instructions for Streamlit Community Cloud or Hugging Face Spaces (secrets via platform settings, never committed).
6. **Hygiene:** add `Makefile` (`make install test lint eval run`), pin dependency versions, confirm `.env` is git-ignored and no secrets exist in history (`git log -p | grep -i api_key` sanity check).
7. Add `CONTRIBUTING.md` (short) and a `CHANGELOG.md` summarizing these phases.

---

## Phase 6 — Safety and ethics section

Add to README and `docs/safety.md`:

- Not a medical device; not for real clinical use; synthetic evaluation only.
- Known failure modes: negation errors, non-English/code-mixed input, rare presentations, LLM hallucination, anchoring on memory.
- Design mitigations: safety floor that never de-escalates, human review for emergencies, output validator, no diagnoses/dosing, always-visible disclaimer.
- Privacy: no real patient data; memory is demo-only; how you would handle PII/consent in production (encryption, minimization, audit logs).
- Metric philosophy: why emergency **recall** is prioritized over accuracy, and the cost of over-triage.

---

## Definition of done (checklist)

- [ ] App runs end-to-end with **no keys** (rules mode) and with keys (hybrid mode)
- [ ] Intake and Risk use LLM structured output with rules fallback; safety invariant tested
- [ ] Real sentence-transformer embeddings; Pinecone dimension = 384; Local fallback works
- [ ] Memory retrieval visibly influences risk and is shown in UI
- [ ] `eval/cases.jsonl` ≥ 100 cases, dev/test split, caveats documented
- [ ] `python -m eval.run_eval` reproduces results; summary table + confusion matrix saved
- [ ] `docs/error_analysis.md` written from real results
- [ ] pytest suite passes offline; CI green; badge in README
- [ ] README rewritten with diagram, results, limitations, quickstart
- [ ] Repo description + topics set; demo GIF/screenshots added
- [ ] No secrets in repo; `.env.example` updated
- [ ] No claim in README that is not backed by code or measured numbers

---

## Resume bullets (fill in ONLY with real measured numbers)

- Built a **multi-agent healthcare triage system** in **LangGraph** (supervisor, intake, risk, safety agents) combining **LLM structured extraction (Pydantic)** with a **rule-based safety floor** that guarantees no de-escalation of emergency red flags.
- Implemented **semantic patient memory** using **sentence-transformer embeddings** and **Pinecone** (local fallback), improving risk assessment for patients with relevant history.
- Designed an **evaluation harness** over **N** labeled scenarios comparing rules vs LLM vs hybrid; hybrid achieved **X% emergency recall** and **Y% macro-F1**, reducing under-triage from **A% to B%**.
- Added **human-in-the-loop** approval for high-risk cases, **pytest** suite, and **GitHub Actions CI**; deployed Streamlit demo.

---

## Interview cheat sheet (prepare answers from your real results)

1. **Why multi-agent instead of one prompt?** Separation of concerns, per-stage validation, easier testing, explicit safety gating and human handoff. Be ready to admit when a single prompt would suffice and what the extra complexity costs.
2. **Why is the supervisor deterministic?** Routing is fixed by the workflow; adding an LLM there adds latency, cost, and nondeterminism with no accuracy benefit.
3. **How do you avoid dangerous false negatives?** Hybrid max-severity with a rule floor, emergency recall as the primary metric, human review, plus error analysis of under-triage cases.
4. **What does memory add?** Show the specific test where history changes the outcome. Admit its limits (no real longitudinal data).
5. **How did you evaluate? What are the weaknesses?** Synthetic, author-labeled, small N, possible circularity, dev/test split. Say what you would do with real data (clinician-labeled, public triage datasets, inter-annotator agreement).
6. **LLM vs rules: where did each fail?** Cite specific cases from `docs/error_analysis.md`.
7. **What would you change for production?** Clinician validation, privacy/consent, audit logging, monitoring and drift, multilingual support, calibration of the risk score, regulatory considerations.
8. **Latency and cost?** Report p50/p95 from eval and discuss caching, smaller models, and rules-first short-circuiting for obvious emergencies.

---

## Final report format (agent must produce)

At the end, print:
1. Files created/changed per phase
2. Commands to run the app, tests, and eval
3. The final results table (real numbers only)
4. Anything skipped or failing, and why (e.g. no API key available so LLM mode was not evaluated)
5. Manual steps remaining for the user (GitHub topics, demo deployment, adding screenshots)
