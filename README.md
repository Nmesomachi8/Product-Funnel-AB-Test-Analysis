# Product Funnel & A/B Test Analysis (SQL + Python)

**Esther Odinihu** · Data Analyst — SQL · Power BI (PL-300) · Excel · Python (learning)
[GitHub](https://github.com/Nmesomachi8) · [LinkedIn](https://www.linkedin.com/in/esther-odinihu-254719371)

> **About this project, honestly:** SQL, Power BI and Excel are my strengths. I am building my
> Python skills, and this is a guided learning project — how I'm learning pandas and
> experimentation. The notebook explains every code block in plain English and sticks to
> simple operations (`read_csv`, filtering, `groupby`, `merge`, `pivot`) that I can walk
> through line by line. See [`docs/interview-talk-track.md`](docs/interview-talk-track.md).

## Business questions

1. Where do new users drop out of the funnel — signup → email verified → onboarding
   completed → activated → trial started → paid conversion (within 14 days)?
2. Did the redesigned onboarding flow (variant **B**) beat the existing flow (variant **A**)
   on paid conversion — and should we ship it?

**Data:** synthetic, seeded and reproducible — 22,000 signups (Jan–Jun 2026), 67,998 funnel
events, experiment from 1 Apr 2026 with 11,160 randomised users. No real users.
Dictionary: [`data/data-dictionary.md`](data/data-dictionary.md).

## Headline findings

- **Only 8.7% of signups pay within 14 days** (1,905 / 22,000). Biggest leaks: signup →
  email verified (4,195 users lost) and onboarding completion (69.3% step conversion).
- **Acquisition quality varies hugely:** Partner converts at 13.9% and Referral at 11.1%,
  vs Social Ads at 5.6%. Mobile (6.8%) lags Desktop (10.3%).
- **The redesigned onboarding works — ship B.** Paid conversion rose from **8.30%**
  (469 / 5,650) to **10.07%** (555 / 5,510): **+1.77 percentage points, +21.3% relative**,
  95% CI [+0.70, +2.84] pp, p = 0.0012 (two-proportion z-test; chi-square agrees).
- **Mechanism and guardrails check out:** activation rose 39.4% → 45.5%, median time to
  activate fell 31.3h → 29.0h, revenue per user rose $6.18 → $7.70, and refunds did not
  significantly change (4.9% vs 4.3% of paid users, p = 0.66). No sample-ratio mismatch
  (p = 0.19).
- At experiment-period signup volume (~4,464/month), shipping B ≈ **79 extra paying
  customers and ~$6.8k extra first-payment revenue per month** (14-day window only).

![Product funnel](images/01-funnel.png)

![Conversion by channel and device](images/02-conversion-by-channel-device.png)

![A/B test conversion with confidence intervals](images/03-ab-test-conversion-ci.png)

![Daily conversion trend](images/04-daily-conversion-trend.png)

![Revenue and guardrails](images/05-revenue-and-guardrails.png)

## How the analysis works

| Step | What I did | Where |
|---|---|---|
| Funnel in SQL | Step conversion, drop-off, channel/device splits, monthly cohorts | [`sql/`](sql/) |
| Experiment in SQL | Conversion by variant, sample-ratio check, guardrails | [`sql/04_experiment_results.sql`](sql/04_experiment_results.sql), [`sql/05_guardrails.sql`](sql/05_guardrails.sql) |
| Python notebook | Cleaning checks, funnel, `groupby` segments, cohorts, z-test + CI, power, segment `pivot`, guardrails | [`notebooks/product_funnel_ab_test_analysis.ipynb`](notebooks/product_funnel_ab_test_analysis.ipynb) |
| Validation | Standalone script recomputes every headline number and asserts reconciliation checks | [`scripts/analysis.py`](scripts/analysis.py) → [`validation/results.json`](validation/results.json) |
| Charts | matplotlib, purple/navy theme | [`scripts/build_charts.py`](scripts/build_charts.py) |
| Data generation | Seeded synthetic data with messy raw + clean tables | [`scripts/generate_synthetic_data.py`](scripts/generate_synthetic_data.py) |

**Statistics in plain English:** the p-value (0.0012) says a gap this big would be very
surprising if the two flows were truly equal. The confidence interval [+0.70, +2.84] pp is
the range of true lifts consistent with the data — it sits entirely above zero, and even its
low end is worth shipping. Sample size was adequate for an effect this size (~4,171/arm
needed for 80% power at the observed lift; we had ~5,600/arm), though detecting a smaller
+1.0 pp lift would need ~12,599/arm.

## Recommendation

1. **Ship variant B** to all new signups; monitor paid conversion, refunds and activation
   weekly for the first month.
2. **Next test:** email verification (biggest single leak) — e.g. magic-link sign-in or
   deferred verification.
3. **Mobile onboarding** deserves its own pass (6.8% vs 10.3% paid conversion).
4. **Rebalance acquisition spend** toward Partner/Referral quality; fix Social Ads
   message-to-landing-page match before scaling it.

## Limitations

- Synthetic data — effect sizes illustrate method, not a real product.
- 14-day window: no long-term retention, LTV or churn impact measured.
- Segment slices (device/channel) are exploratory; multiple comparisons create false
  positives, so I only claim the pre-declared primary metric.
- One experiment window can't fully rule out novelty effects; post-ship monitoring matters.

## Repo structure

```
data/raw/          messy source tables (duplicates, casing, nulls)
data/clean/        users, events, experiment assignments, user-level funnel
data/data-dictionary.md
sql/               5 PostgreSQL queries (funnel, segments, cohorts, experiment, guardrails)
notebooks/         executed, beginner-friendly analysis notebook
scripts/           data generation, validation analysis, chart builder
images/            5 charts embedded above
docs/              interview talk track + validation summary
validation/        results.json (every headline number, machine-readable)
```

## How to run

```bash
pip install pandas numpy scipy matplotlib
python scripts/generate_synthetic_data.py   # optional: regenerate data (seed 7)
python scripts/analysis.py                  # recompute + validate all numbers
python scripts/build_charts.py              # rebuild charts
jupyter notebook notebooks/product_funnel_ab_test_analysis.ipynb
```

SQL files target PostgreSQL against tables named `users`, `events`,
`experiment_assignments` and `funnel_user_level` (load the clean CSVs with those names).
