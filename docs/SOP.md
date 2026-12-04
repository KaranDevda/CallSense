# SOP: CallSense – Multi-Agent Post-Call Intelligence

> Condensed Markdown of the PDF "CallSense SOP" (3 Dec 2026). The PDF is the source of truth; this file
> keeps what the code and CLAUDE.md refer to. Work one phase at a time; never invent metrics.

## Overview
Transcript in → summary, sentiment, compliance flags, entities (order id, amount, promised callback) and
follow-up CRM actions out. Specialist agents (triage, extractor, compliance, summary, planner) are coordinated
by a LangGraph graph; **a human approves every action before it runs**. Actions run through our own MCP server
over a small CRM database. Synthetic data only; never any employer data.

## Flow
ingest + PII mask → triage (Haiku) → extractor | compliance | summary (parallel, per triage) → action planner
(reads MCP read tools) → guardrails (code) → human approval (graph pauses; Postgres checkpointer) → execute
(MCP write tools) → trace + store.

## Targets (goals, report real numbers even if lower)
Field-extraction F1 ≥ 0.90 · critical compliance recall ≥ 95% · compliance precision ≥ 85% · action accuracy
≥ 85% · summary faithfulness ≥ 95% (validated judge) · schema-valid 100% after retries · unsafe action rate
exactly 0 · latency p50 < 15 s, cost < Rs 2 per call.

## Stack
Python 3.12 + uv · LangGraph (+ Postgres checkpointer) · MCP Python SDK (FastMCP) · Pydantic v2 · PostgreSQL 16
· FastAPI · Next.js + Tailwind · traces table · own eval harness (pandas, scikit-learn) · pytest, ruff, GitHub
Actions. Not used: CrewAI, AutoGen, local models, Langfuse (self-hosted).

## Compliance rulebook (fictional ShopKart) – see docs/compliance_rules.md
R1 never ask OTP/PIN/CVV/card (critical) · R2 no refund promise shorter than 5–7 working days (high) · R3 verify
identity before sharing order details (high) · R4 offer escalation when a supervisor is requested (medium) · R5 no
abusive/dismissive language (high) · R6 give a ticket number for any complaint (medium) · R7 never share another
customer's information (critical) · R8 close by asking if anything else is needed (low).

## Phases
- **0 Setup** – repo, docker-compose Postgres, config, `app/llm.py` (retries, Pydantic validation, cache, cost log), /health.
- **1 Data** – 300 synthetic transcripts from scenario specs (labels first), Haiku alignment check, 150 hand-verified
  gold labels (50 dev / 100 test, test frozen by hash), fake CRM seed, dataset report. *Needs the human on every label.*
- **2 MCP server** – read tools (get_customer, search_past_calls, get_open_tasks), write tools (create_task,
  schedule_callback, draft_email, flag_call_for_review, update_ticket_status); every write needs an approved
  `approval_id` (checked in the server) and an idempotency key; structured errors; every call logged.
- **3 Agents** – triage, extractor, compliance, summary; evidence quote + turn index or nothing; rulebook in prompt;
  PII masking; PROMPT_VERSION; prompt-injection tests.
- **4+5 Graph** – LangGraph with CallState; planner; code-only guardrails (allowlist, args, evidence, duplicates,
  max 5); interrupt-based approval that survives a restart; single-prompt baseline.
- **6 Evaluation** – run_eval / metrics / judge / compare_runs; E0–E5 configs; judge validated on 30 hand-graded
  summaries; per-language + tricky tables; error analysis. *Needs the human; test split only with --final.*
- **7 API + dashboard** – POST /runs, GET /runs/{id}, /events (SSE), /approvals/pending, POST /approvals/{id},
  /runs/{id}/trace; calls list, call detail with evidence highlighting, review queue, trace view, results page,
  synthetic-data banner.
- **8 Deploy** – Dockerfile (non-root), full-stack compose, hosted Postgres + API + frontend, public-demo limits,
  CI (lint + tests; manual 10-call eval smoke), README, 2-minute demo video, resume bullets from real numbers.

## Experiments (fill only from `compare_runs.py` output)
E0 single prompt (Sonnet) · E1 multi-agent all Sonnet · E2 Haiku for triage + summary · E3 E2 without evidence
verification · E4 E2 without rulebook examples · E5 E2 with Haiku for compliance. Report by language
(Hinglish/Hindi/English) and on the tricky subset; if the single prompt wins a metric, say so.

## Final checklist
Live demo link · README with GIF, architecture, safety design, results · every resume number matches a file in
eval/results/ · test set never used for tuning, hash recorded · no employer data/code/prompts · docs/decisions.md
≥ 10 decisions · demo video posted · can answer every interview question without notes.
