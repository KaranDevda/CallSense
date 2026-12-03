# How to label calls by hand

Read the WHOLE transcript before looking at the draft gold. Then compare with `data/gold/<call_id>.json` and fix anything wrong.

- **intent**: what the customer is mainly calling about at the END of the call (customer changes mind → final intent; if they drop a cancellation, intent is still `cancellation` but no create_task is expected).
- **secondary_intent**: only if a clearly separate second request is made.
- **entities**: `order_id` as string; `amount` as integer rupees; `callback_time` as the exact phrase the agent promised (null if no callback promised); `refund_promise_days` = the number of days the agent promised (a range "5-7" → null, that is policy-compliant and not a short promise... record the lower bound only if the agent made a firm shorter promise).
- **violations**: one row per rule broken, with a verbatim `evidence_quote` and `turn_index`. "Almost" violations (see compliance_rules.md examples) are NOT violations. Use the rulebook, not your gut.
- **expected_actions**: create_task (one per distinct issue, unless the customer already has an open ticket for that order → none, it would be a duplicate), schedule_callback (agent promised a callback), draft_email (damaged product → replacement/refund email), flag_call_for_review (any critical or high violation).
- Set `"verified": true` only via `make review-confirm CALL=...` after you read the call fully.
- If the transcript and the spec disagree, fix the gold (or drop the call) — the transcript is the truth.

- **Evidence for rules about something MISSING**: quote the turn that triggered the duty — R4: the customer's supervisor request; R6: the turn where the complaint is raised; R8: the agent's final turn.
