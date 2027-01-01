# CIA — Contract Intelligence Assistance: Web App Guide

**CIA (Contract Intelligence Assistance)** is the web interface for the Partner Desk contract review assistant on branch `web_app_demo`. It brings live clause Q&A, register-vs-contract reconciliation, evaluation telemetry, and privacy/citation guardrails into a single dark neumorphic and frosted-glassmorphic Streamlit application (`app.py`).

---

## Who Each Interface Is Meant For

| Interface Tab | Primary Audience | Core Purpose | Requires Live LLM API Key? |
|---|---|---|---|
| **1. Ask & Verify** | Partner Desk analysts, Commercial managers, Legal ops | Ask exit, renewal, and obligation questions and verify every quote directly in the source contract | Yes (`AZURE_FOUNDRY_*` or `OPENAI_API_KEY`) |
| **2. Register Radar** | Data Owners, Contract Operations, Audit teams | Spot contradictions between the internal contract register and executed agreements, plus unregistered/quarantined files | No (runs offline on local `results/`) |
| **3. Eval Lab** | ML / Retrieval Engineers, Project Leads, Reviewers | Compare Thin Baseline vs. Final LangGraph flows against client acceptance targets and inspect recent model call logs | No (runs offline on `results/final/` & `logs/`) |
| **4. Trust Gate** | Security Reviewers, Compliance, Engineering | Test PII redaction rules before external model calls and independently verify quotes against the immutable handover `.zip` | No (runs locally via `src/mask.py` & `src/verify.py`) |

---

## Architecture Overview

```mermaid
flowchart LR
    U["User Browser"] --> UI["app.py (4-Tab Streamlit UI)"]
    UI -->|Tab 1: Live Q&A| FLOW["src/flow.py (LangGraph)"]
    FLOW --> MASK["src/mask.py (PII Gate)"]
    FLOW --> ROUTE["src/retrieval/router.py"]
    FLOW --> RET["src/retrieval/retrieve.py (Chroma + BM25 + Cohere)"]
    FLOW --> LLM["Azure Foundry / OpenAI Chat"]
    FLOW --> VER["src/verify.py (handover zip check)"]
    UI -->|Tabs 2 & 3| DATA["webapp/data_loader.py"]
    DATA --> RES["results/ & data/clean/ & logs/"]
    UI -->|Tab 4 Sandbox| MASK
    UI -->|Tab 4 Verifier| VER
```

---

## Interface Details

### 1. Ask & Verify
**Meant for:** Partner Desk staff and commercial/legal reviewers making renewal, termination, or obligation decisions.

**What it does:**
- **Question & Agreement Routing:** Enter any natural-language question and either leave **Agreement Filter** on `Auto-Route (Metadata & Register)` (resolved locally by `src/retrieval/router.py`) or pin a specific agreement (`AGR-xxxx`).
- **Quick Sample Queries:** One-click preset buttons loaded from `client/sample_questions.jsonl` covering both answerable clauses (e.g., Purolator termination, NETGEAR auto-renewal, Fonterra governing law) and silent/absent provisions (e.g., Erchonia insurance).
- **Retrieval Telemetry Strip:** Displays top retrieval/rerank score, retrieved passage count, active mode (`Cohere v4 Pro` when `AZURE_FOUNDRY_SWEDEN_*` / `COHERE_*` keys are set, otherwise `Hybrid RRF`), and end-to-end latency.
- **Direct Answer & Supporting Quotations:** Shows either a `● GROUNDED · VERIFIED` answer with 1–3 verbatim quotes, or an `▲ HONEST REFUSAL · DECLINED` card with the gate reason when the contract is silent or verification fails.
- **Source Preview Pane:** Displays the cited cleaned contract (`data/clean/contracts/` or `data/clean/partial_contracts/`) with the verified quote highlighted in place and confirmed against `handover/partner_desk_handover.zip`.
- **Audit Export:** `Export Audit JSON` downloads `cia_contract_audit.json` containing the question, route, answer, citations, verification metadata, and latency.

**Note:** If no `AZURE_FOUNDRY_API_KEY` or `OPENAI_API_KEY` is present in the environment, Tab 1 displays a setup banner and disables `ASK` while Tabs 2–4 remain fully functional.

---

### 2. Register Radar
**Meant for:** Contract Operations, Data Owners, and Auditors reconciling internal spreadsheets against signed PDFs/texts.

**What it does:**
- **KPI Summary Wells:** Displays total agreements audited (`41`), total field-level checks (`168`), confirmed contradictions (`13`), and unregistered/flagged files (`5`) read from `results/reconciliation_reviewed.csv` and `results/unregistered_contracts.csv`.
- **Interactive Filtering & Search:** Filter by `All Agreements`, `Contradictions Only`, or `Missing Register Fields`, or search by Agreement ID / filename (e.g., `AGR-9075`, `doc_4893`).
- **Reconciliation Matrix:** Visual grid (`N agreements × 4 fields`: `FILE`, `DATE`, `LAW`, `PARTY`) color-coded by status:
  - Teal: `match`
  - Coral: `confirmed_contradiction` / `secondary_file_reference_error`
  - Amber: `missing_register_value` / `review_required` / `insufficient_evidence`
- **Smart Diff Inspector:** Select any agreement ID to compare `Register` vs. `Contract` values side-by-side across all four fields along with any `review_reason`.
- **Unregistered & Quarantined Corpus Radar:** Lists files excluded, quarantined, aliased, or awaiting registration (such as `doc_1697.txt`, empty `doc_3984.txt`, and `DRAFT` `doc_6887.txt`).

---

### 3. Eval Lab
**Meant for:** ML Engineers, Retrieval Owners, Evaluation Owners, and Stakeholders reviewing release readiness.

**What it does:**
- **Run Selector:** Switch between saved evaluation summaries in `results/final/*.json` (`thin`, `flow_v4_cohere_rerank_adaptive`, `flow_v5_cohere_abstention`), defaulting to the latest `v5` run.
- **Client Acceptance Gauges:** Tracks five acceptance dimensions:
  1. **Quote Grounding** (Target `≥ 98%`)
  2. **Right Clause** out of 60 (Target `≥ 60%`)
  3. **False Clause Rate** out of 40 (Target `≤ 15%`)
  4. **Contradictions Found** (Target `≥ 10`)
  5. **PII in LLM Calls** (`0`, strict zero)
- **Pipeline Comparison Chart & Table:** Compares `Grounding %`, `Right Clause %`, and `False Clause %` across all runs in `results/final/`.
- **Recent Model Call Audit Log:** Tails the latest 15 entries from `logs/llm_calls.jsonl` (`when`, `purpose`, `seconds`, `error`) without loading the full log file into memory.

---

### 4. Trust Gate
**Meant for:** Security, Privacy, and Legal/Compliance Reviewers verifying system guardrails.

**What it does:**
- **Live PII Masking Sandbox (`src/mask.py`):** Paste arbitrary text and click **Test Redaction** to inspect `contains_blocked_sensitive_data()` and `mask_text()`. High-risk bank account numbers or credentials trigger a local `BLOCKED` status; emails and phone numbers are masked to `[EMAIL]` / `[PHONE]` before any external API call.
- **Pre-Return Citation Gate (`src/verify.py`):** Enter any contract filename (e.g., `doc_2200.txt`) and quote (5–120 words) and click **Verify Against Source Archive** to run the deterministic check directly against `handover/partner_desk_handover.zip`.
- **Honest Refusal Policy:** Documents the zero-speculation guarantee—any silent clause or failed quote check results in `decline` with `0` citations.

---

## Code & Deployment Files

| File | Role |
|---|---|
| `app.py` | Main Streamlit entry point and all 4 tab renderers |
| `webapp/styles.py` | Dark cosmic neumorphism + frosted glassmorphism CSS (`THEME_CSS`) |
| `webapp/data_loader.py` | Cached data loaders for corpus manifests, reconciliation CSV, eval JSONs, source previews, and log tailing |
| `.streamlit/config.toml` | Streamlit dark theme defaults |
| `requirements-render.txt` | Slim Python dependency list for Render (omits PyTorch/`sentence-transformers` and `spacy`) |
| `start.sh` | Startup script that builds `data/index_partial` if missing and launches Streamlit on `$PORT` |
| `render.yaml` | Render Blueprint configuration for branch `web_app_demo` |
| `RENDER_DEPLOY.md` | Step-by-step Render deployment instructions |

### Run Locally
```powershell
python -m streamlit run app.py
```
