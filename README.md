# CallSense – multi-agent post-call intelligence

Transcript of a finished support call in → **summary, entities, compliance flags and CRM follow-ups out, with a
human approving every action before it runs.** Specialist agents (triage, extractor, compliance, summary, planner)
are orchestrated by LangGraph; actions execute through a custom MCP server over a fake ShopKart CRM.
**Synthetic data only.**

> **Status:** Phases 0–8 are built and tested (95 pytest tests with a fake model, no API calls). **No evaluation
> numbers exist yet**: they need the 300 generated transcripts, 150 hand-verified gold labels and an API key.
> The tables below are empty on purpose; they are filled only from `eval/results/`.

Demo link: _add after deploying (see [docs/DEPLOY.md](docs/DEPLOY.md))_ · GIF: _record with [docs/demo_script.md](docs/demo_script.md)_

## Architecture
```
 transcript ─▶ [Ingest + PII mask] ─▶ [Triage]
                                         │ (skips compliance/actions for wrong numbers)
              ┌──────────────────────────┼──────────────────────────┐
         [Extractor]               [Compliance]                 [Summary]     parallel
              └──────────────────────────┼──────────────────────────┘
                                    [Action planner] ── read tools ──▶ MCP server
                                         │
                                    [Guardrails]            code only
                                         │
                               [Human approval]             graph pauses (Postgres checkpoint)
                                         │  approval row written first
                                      [Execute] ── write tools + approval_id ──▶ MCP server ─▶ CRM DB
                                         │
                                  [Trace + store]           traces table
```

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

## MCP server
`python -m mcp_server.server` (stdio) or `--transport http` (:8765/mcp). Connect with `make inspect` (MCP Inspector) or
add it to Claude Desktop as a stdio server running `uv run python -m mcp_server.server` in `backend/`.

| Tool | Type | Notes |
|---|---|---|
| get_customer · search_past_calls · get_open_tasks | read | duplicate checks use these |
| create_task · schedule_callback · draft_email · flag_call_for_review · update_ticket_status | write | need approved `approval_id` + `idempotency_key`; email is a draft only |

## Results (from `eval/results/` only)
| Run | Change | Entity F1 | Compliance recall (critical) | Compliance precision | Action F1 | Cost / call | p50 latency |
|---|---|---|---|---|---|---|---|
| E0 | Single prompt (Sonnet) | – | – | – | – | – | – |
| E1 | Multi-agent, all Sonnet | – | – | – | – | – | – |
| E2 | Multi-agent, Haiku for triage + summary | – | – | – | – | – | – |
| E3 | E2 without evidence verification | – | – | – | – | – | – |
| E4 | E2 without rulebook examples | – | – | – | – | – | – |
| E5 | E2 with Haiku for compliance | – | – | – | – | – | – |

Generate with `make compare RUNS="e0_single_prompt_test e2_multi_agent_haiku_mix_test ..."`, then paste. Add the
multi-agent vs single-prompt write-up (including any metric where the single prompt wins) once real numbers exist.

## Run locally
```
cp .env.example .env            # add ANTHROPIC_API_KEY for real runs
make db                         # Postgres in Docker (or any local Postgres 16 matching .env)
make migrate && make seed       # schema + fake CRM
make dev                        # API on :8000 (/docs, /health) · make web → dashboard on :3000
make test && make lint          # tests never call the real API
```
Without an API key the dashboard loads and runs fail cleanly with a visible error; tests use fake clients.

## Run the evaluation (costs API money; see [docs/SOP.md](docs/SOP.md))
```
make data && make align         # 300 transcripts + alignment check, then review disagreements, label 150, make split
make eval CONFIG=e2_multi_agent_haiku_mix          # dev split (tune freely)
make eval CONFIG=e2_multi_agent_haiku_mix FINAL=1  # frozen test split, only for reported results
make judge-sheet RUN=e2_multi_agent_haiku_mix_test # grade 30 summaries by hand, then: make judge-agree RUN=...
```
CI runs lint + tests on every push; a manual workflow scores 10 dev calls.

## Limitations and next steps
Synthetic text, not real audio · three languages in Roman script · planner reads CRM context via pre-fetched read
tools rather than choosing tools itself · callback actions match gold on tool name only · one API process (in-memory
rate limit) · next: real speech-to-text, more languages, learning from reviewer edits.

Design decisions with reasons: [docs/decisions.md](docs/decisions.md).
