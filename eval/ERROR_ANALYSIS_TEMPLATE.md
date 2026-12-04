# Error analysis – <run name>

Fill this in AFTER a real run on the test split. Do not write numbers from memory: copy them from
`eval/results/<run>/summary.json` (`error_tag_counts`) and `per_call.csv` (`tags` column).

Auto-tags are in per_call.csv. Add these two by hand while reading failed calls:
`judge_error` (the judge was wrong about a summary) and `bad_gold_label` (the gold was wrong).

| Tag | Calls |
|---|---|
| extraction_miss | |
| wrong_intent | |
| missed_violation | |
| false_violation | |
| wrong_action | |
| guardrail_over_blocking | |
| judge_error | |
| bad_gold_label | |

## What I would fix next (5–10 sentences, with one example call_id per point)
