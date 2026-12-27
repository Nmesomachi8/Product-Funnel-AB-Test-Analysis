# Validation summary

`python scripts/analysis.py` recomputes every headline number from `data/clean/` and writes
`validation/results.json`. All checks pass:

| Check | Result |
|---|---|
| Raw users deduplicate to clean user count (22,110 → 22,000) | ✅ |
| Raw events deduplicate to clean event count (68,398 → 67,998) | ✅ |
| Funnel counts decrease monotonically step to step | ✅ |
| Paid users in funnel table = paid_conversion events (1,905) | ✅ |
| Experiment arms sum to eligible users (5,650 + 5,510 = 11,160) | ✅ |
| No user in both arms | ✅ |
| Revenue only recorded for paid users | ✅ |

Headline recomputation: A 469/5,650 = 8.30%, B 555/5,510 = 10.07%,
lift +1.77 pp (+21.3% relative), 95% CI [+0.70, +2.84] pp, z = 3.24, p = 0.0012.
README and notebook numbers match `validation/results.json`.
