# Two-minute demo (record after real results exist)

1. (0:00) Pitch in one sentence: transcript in, reviewed CRM actions out, nothing written without a human.
2. (0:10) Open `sample_01` (Hinglish, agent asks for an OTP). Press **Run agents**; narrate the graph: ingest + PII
   mask, triage, three specialists in parallel, planner, guardrails.
3. (0:40) Compliance card: click the **R1 critical** flag → the exact quote highlights in the transcript.
   Mention evidence-or-nothing: flags whose quote isn't in the cited turn are dropped.
4. (1:00) Guardrails panel: show a blocked action and its reason code. Say "code, not another prompt".
5. (1:10) Approve the callback, reject one action, submit. Show the CRM rows and `approval #` ids; then the 409 if you
   submit twice.
6. (1:30) Trace page: per-step prompt version, tokens, cost, latency.
7. (1:45) Evaluation page: show the E0 vs E2 table **from your real test run** and say what surprised you.
8. (1:55) Close: safety design (approval checked in the tool server, idempotency, guardrails, masking).
