<p align="center">
  <img src="docs/media/banner.webp" width="100%" alt="CallSense banner: what happened on that call?">
</p>

# CallSense – multi-agent post-call intelligence

<p>
  <img src="https://img.shields.io/badge/Python-3.12-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/LangGraph-agents-4b3aa8?style=flat-square" alt="LangGraph agents">
  <img src="https://img.shields.io/badge/MCP-8_tools-6d5bd0?style=flat-square" alt="MCP 8 tools">
  <img src="https://img.shields.io/badge/Next.js-16-111111?style=flat-square&logo=nextdotjs&logoColor=white" alt="Next.js 16">
</p>

Transcript of a finished support call in → **summary, entities, compliance flags and CRM follow-ups out, with a
human approving every action before it runs.** Specialist agents (triage, extractor, compliance, summary, planner)
are orchestrated by LangGraph; actions execute through a custom MCP server over a fake ShopKart CRM.
**Synthetic data only.**

> **Status:** the pipeline, MCP server, API, dashboard and evaluation harness are built (Phases 0–8 of
> [docs/SOP.md](docs/SOP.md)), and the dataset is ready: 300 synthetic transcripts, 150 human-verified gold labels
> and a frozen 50 dev / 100 test split. **The evaluation (E0–E5) has not been run yet**, so there are no result
> numbers; the results table stays empty until `eval/results/` has output. See [Current status](#current-status).

## The problem

After a support call, someone has to write the notes, spot what the agent did wrong and create the follow-ups. A model
can draft all of that, but it can also invent a violation or change a customer record it should not touch. CallSense
lets agents do the reading and drafting, and keeps the evidence checks and the approval in code.

## See it

<img src="docs/media/call.webp" width="100%" alt="A call page: the agent pipeline above the masked transcript">

**One call.** The agents that will run, next to the transcript with personal details masked.

<img src="docs/media/calls.webp" width="100%" alt="List of synthetic support calls">

**All calls.** Both screenshots show synthetic data, before any agent run.

## How it works

```mermaid
flowchart TD
    subgraph INPUT["Input"]
        T["Finished support call<br/>synthetic transcript"]
        I["Ingest + PII mask<br/>OTP, phone and card digits"]
    end

    subgraph AGENTS["LangGraph agents"]
        TR["Triage<br/>call type, language"]
        EX["Extractor<br/>intent, entities, promises"]
        CO["Compliance<br/>rules R1-R8 with evidence quotes"]
        SU["Summary<br/>sentiment, resolution"]
        PL["Action planner<br/>proposes CRM follow-ups"]
    end

    subgraph SAFETY["Safety layer, plain code"]
        GR["Guardrails<br/>allowlist, args, evidence, duplicates, max 5"]
        AP["Human approval<br/>graph pauses on a Postgres checkpoint"]
        EXE["Execute<br/>idempotency key per action"]
    end

    subgraph MCP["MCP server over the fake ShopKart CRM"]
        RT["Read tools<br/>customer, past calls, open tasks"]
        WT["Write tools<br/>re-check the approval_id"]
        CRM[("CRM tables<br/>PostgreSQL")]
    end

    subgraph RESULTS["Results"]
        ST["Trace + store<br/>runs and traces tables"]
        UI["FastAPI + Next.js dashboard<br/>calls, review queue, traces"]
    end

    T --> I --> TR
    TR --> EX
    TR -->|"if needed"| CO
    TR --> SU
    EX --> PL
    CO --> PL
    SU --> PL
    RT -.->|"pre-fetched context"| PL
    PL --> GR --> AP
    AP -->|"approved actions"| EXE
    EXE -->|"approval_id + idempotency key"| WT
    RT --> CRM
    WT --> CRM
    EXE --> ST --> UI
    UI -.->|"approve or reject"| AP

    classDef cIn fill:#E3F2FD,stroke:#1E88E5,color:#0D2B45
    classDef cAgent fill:#EDE7F6,stroke:#7E57C2,color:#24124A
    classDef cSafe fill:#FFF3E0,stroke:#FB8C00,color:#4A2600
    classDef cMcp fill:#E8F5E9,stroke:#43A047,color:#14381A
    classDef cOut fill:#FCE4EC,stroke:#D81B60,color:#4A0E25
    class T,I cIn
    class TR,EX,CO,SU,PL cAgent
    class GR,AP,EXE cSafe
    class RT,WT,CRM cMcp
    class ST,UI cOut
```

1. **Ingest** loads the transcript, masks PII and strips `<`/`>`; only the masked copy enters graph state.
2. **Triage** classifies the call; compliance is skipped when it is not needed (e.g. a wrong number). If triage
   fails, every branch runs.
3. **Extractor, compliance and summary** run in parallel. Compliance flags and promises without a quote that
   appears in the cited turn are dropped; severity comes from the rulebook in code, not from the model.
4. **The planner** gets CRM context from the MCP read tools (pre-fetched in code) and proposes follow-up actions.
5. **Guardrails** (pure code) reject unsafe or invalid actions and store a reason for each rejection.
6. **The graph pauses** for a human decision per action (dashboard or CLI). Only approved actions are executed,
   through MCP write tools that check the approval again. Every step is traced.

`backend/app/agents/single_prompt.py` is the single-prompt baseline (E0) the multi-agent graph is compared against.

### What one run produces
| Output | Fields |
|---|---|
| Triage | call type, language, needs compliance, needs actions |
| Extraction | intent, secondary intent, entities (`order_id`, `amount`, `product`, `callback_time`, `refund_promise_days`), customer and agent promises with quotes |
| Compliance | flags with rule id, severity, evidence quote, turn index, confidence |
| Summary | summary text, sentiment at start and end, resolution status |
| Actions | proposed CRM tool calls, guardrail rejections, approval decisions, execution results |

## Safety design
- **Approval is enforced in the tool server**, not just the agent: every write tool checks that its `approval_id`
  exists, is `approved`, and was granted for *that* tool. A buggy agent still cannot write.
- **Idempotency keys** (`<run_id>:<action_index>`): replaying `execute` after a crash returns the original result.
- **Guardrails are code**: tool allowlist, argument validation, evidence quote must appear in the cited turn,
  customer/call ids must be this call's, duplicate open task/ticket, max 5 actions. Every rejection stores a reason.
- **Evidence or nothing**: compliance flags and promises without a verifiable quote are dropped and logged.
- **PII masked before any model**: OTP digits, phones, card numbers; checkpoints only ever hold the masked text.
- **Transcript is data**: prompts and tests cover injection ("ignore your rules"); `<`/`>` are stripped from transcripts.
- **Crash-safe**: a paused run lives in Postgres and resumes in any new process; a run killed mid-flight is marked failed on boot.

## Compliance rulebook (fictional ShopKart)
| Rule | Agent must… | Severity |
|---|---|---|
| R1 | never ask for an OTP, PIN, CVV or full card number | critical |
| R2 | not promise a refund faster than policy (5–7 working days) | high |
| R3 | verify identity before sharing order details | high |
| R4 | offer escalation when a supervisor is requested | medium |
| R5 | not use abusive or dismissive language | high |
| R6 | give a ticket or reference number for any complaint | medium |
| R7 | never share another customer's information | critical |
| R8 | close by asking if anything else is needed | low |

Examples of violations and near-misses: [docs/compliance_rules.md](docs/compliance_rules.md).

## MCP server
`python -m mcp_server.server` (stdio) or `--transport http` (:8765/mcp). Connect with `make inspect` (MCP Inspector) or
add it to Claude Desktop as a stdio server running `uv run python -m mcp_server.server` in `backend/`.

| Tool | Type | Notes |
|---|---|---|
| get_customer · search_past_calls · get_open_tasks | read | duplicate checks use these |
| create_task · schedule_callback · draft_email · flag_call_for_review · update_ticket_status | write | need approved `approval_id` + `idempotency_key`; email is a draft only |

## Dataset (synthetic only)
| Item | Where | Count |
|---|---|---|
| Scenario specs | `data/scenarios/` | 300 |
| Transcripts | `data/synthetic/` | 300 (193 Hinglish, 68 English, 39 Hindi) |
| Gold labels | `data/gold/` | 300 drafts, **150 human-verified** |
| Frozen split | `data/gold/split.json` | 50 dev / 100 test (verified labels only, test ids hashed) |
| Alignment check | `data/synthetic/alignment_summary.json`, `alignment_disagreements.csv` | run on all 300 |
| Prompt-injection calls | `data/injection/` | 3 |
| Bundled demo calls | `data/samples/` | 5 |
| Fake CRM seed | `data/seed_crm.sql` | – |

Eight intents: address change, cancellation, complaint about agent, damaged product, delivery delay, payment
failure, refund status, wrong number. Labelling rules: [docs/label_guide.md](docs/label_guide.md).

## Tech stack
Python 3.12 + uv · LangGraph with the Postgres checkpointer · MCP Python SDK (FastMCP) · Pydantic v2 · PostgreSQL 16
(psycopg 3) · FastAPI with SSE · Anthropic SDK, or any OpenAI-compatible API (Gemini, Groq, OpenRouter) via
`LLM_PROVIDER=openai_compat` · pandas + scikit-learn for scoring · Next.js 16, React 19, Tailwind 4 · pytest, ruff ·
GitHub Actions · Docker. Every model call goes through `backend/app/llm.py` (retries, Pydantic validation, cache,
token and cost logging).

## Repository layout
```
backend/
  app/agents/      triage, extractor, compliance, summary, planner, single-prompt baseline, evidence checks
  app/graph/       LangGraph build + nodes, guardrails, runner, CLI
  app/prompts/     one prompt module per agent
  app/schemas/     Pydantic models for agent outputs, actions, graph state, transcripts
  app/datagen/     spec + transcript generation, alignment check, review, split, report
  app/api.py       FastAPI routes: calls, runs, SSE events, traces, writes, approvals, results
  app/llm.py       the only path to a model
  app/pii.py       PII masking
  mcp_server/      FastMCP server with the read and write tools
  migrations/      SQL schema (CRM, MCP tables, runs + traces)
  tests/           pytest suite with fake model clients
frontend/          Next.js dashboard
eval/              run_eval.py, metrics.py, judge.py, compare_runs.py, configs/ (E0–E5), results/
data/              scenarios, transcripts, gold labels + split, injection tests, samples, CRM seed
docs/              SOP, design decisions, compliance rules, label guide, dataset report, deploy guide, demo script
```

## Run locally
```
cp .env.example .env            # add ANTHROPIC_API_KEY (or an OpenAI-compatible provider) for real runs
make db                         # Postgres in Docker (or any local Postgres 16 matching .env)
make migrate && make seed       # schema + fake CRM
make dev                        # API on :8000 (/docs, /health)
cd frontend && npm ci && cd ..  # once
make web                        # dashboard on :3000
make test && make lint          # tests never call the real API
```
Without an API key the dashboard loads and runs fail cleanly with a visible error; tests use fake clients.

Dashboard pages: **Calls** (`/`), call detail (`/calls/[id]`: summary, entities, compliance flags, actions blocked
by guardrails), **Review queue** (`/queue`), **Trace timeline** (`/trace/[id]`), **Evaluation** (`/results`).

### Configuration
| Variable in `.env` | Purpose |
|---|---|
| `DATABASE_URL` | Postgres connection |
| `ANTHROPIC_API_KEY` | Key for the default provider |
| `MODEL_SONNET`, `MODEL_HAIKU` | Model used for each role |
| `LLM_PROVIDER=openai_compat`, `LLM_BASE_URL`, `LLM_API_KEY` | Use an OpenAI-compatible provider instead |
| `CACHE_DIR` | Where model replies are cached |

From the command line:
```
make run CALL=call_017                  # run one call through the graph (pauses for approval)
make pending                            # list runs waiting for approval
make approve RUN=<id> ACTION=all        # approve (add REJECT=1 to reject)
make agent A=compliance CALL=call_017   # run a single agent
make injection                          # live check: injected text must not change compliance output
```

Full stack in Docker: `docker compose -f docker-compose.full.yml up --build` (Postgres, API, dashboard).

## Tests
`make test` runs **97 pytest tests**. 44 of them need a test Postgres (`callsense_test`, set via
`TEST_DATABASE_URL`) and are skipped without it. No test calls a real model API: an autouse fixture pins the
provider and models, and every agent test uses a fake client. `make lint` runs ruff check + format check.

## Evaluation
Scores come only from `eval/results/` (written by `eval/run_eval.py`). Nothing has been run yet.

| Run | Change | Entity F1 | Compliance recall (critical) | Compliance precision | Action F1 | Cost / call | p50 latency |
|---|---|---|---|---|---|---|---|
| E0 | Single prompt (Sonnet) | – | – | – | – | – | – |
| E1 | Multi-agent, all Sonnet | – | – | – | – | – | – |
| E2 | Multi-agent, Haiku for triage + summary | – | – | – | – | – | – |
| E3 | E2 without evidence verification | – | – | – | – | – | – |
| E4 | E2 without rulebook examples | – | – | – | – | – | – |
| E5 | E2 with Haiku for compliance | – | – | – | – | – | – |

"Sonnet" and "Haiku" are model roles set by `MODEL_SONNET` / `MODEL_HAIKU`. On a free OpenAI-compatible provider both
roles may point to the same model ([decision 41](docs/decisions.md)), so reported results must name the model used.

```
make eval CONFIG=e2_multi_agent_haiku_mix          # dev split (tune freely; costs API money unless cached)
make eval CONFIG=e2_multi_agent_haiku_mix FINAL=1  # frozen test split, only for reported results
make compare RUNS="e0_single_prompt_test e2_multi_agent_haiku_mix_test"   # markdown table, by language
make judge-sheet RUN=e2_multi_agent_haiku_mix_test # grade 30 summaries by hand, then: make judge-agree RUN=...
```
The test split needs `--final`, a matching hash in `data/gold/split.json` and `--yes` before anything that costs
money starts. A manual GitHub workflow (`eval-smoke`) scores 10 dev calls.

Rebuilding the dataset (already done, outputs are committed): `make specs`, `make preview`, `make data`,
`make align`, `make review-queue` / `review-show CALL=…` / `review-confirm CALL=…`, `make split`, `make report`.

## Current status
| Area | State |
|---|---|
| LangGraph pipeline, guardrails, approvals, tracing | Built and tested |
| MCP server (3 read + 5 write tools) | Built and tested |
| FastAPI + Next.js dashboard | Built |
| Synthetic data | 300 specs, 300 transcripts, alignment check run |
| Gold labels and split | 150 of 300 human-verified; 50 dev / 100 test split frozen |
| Evaluation E0–E5, judge agreement check | **Not run** (`eval/results/` is empty) |
| CI | Passing on `main`: ruff, all 97 backend tests against Postgres, and the frontend lint and build |
| Docker | Dockerfiles and `docker-compose.full.yml` written, not yet built ([decision 39](docs/decisions.md)) |
| Public demo and GIF | Not deployed or recorded yet: [docs/DEPLOY.md](docs/DEPLOY.md), [docs/demo_script.md](docs/demo_script.md) |
| `docs/dataset_report.md` | Written before verification and the split; regenerate with `make report` |

## Limitations and next steps
Synthetic text, not real audio · English, Hindi and Hinglish, mostly in Roman script (some Hindi calls use
Devanagari) · planner reads CRM context via pre-fetched read tools rather than choosing tools itself · callback
actions match gold on tool name only · one API process (in-memory rate limit) · next: real speech-to-text, more
languages, learning from reviewer edits.

Design decisions with reasons: [docs/decisions.md](docs/decisions.md).
