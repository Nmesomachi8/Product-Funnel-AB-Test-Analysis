"""Recompute every headline number in the README from the clean CSVs.

Run:  python scripts/analysis.py
Writes validation/results.json and prints a summary + validation checks.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
STEPS = ["signup", "email_verified", "onboarding_completed", "activated", "trial_started", "paid_conversion"]
STEP_LABELS = ["Signup", "Email verified", "Onboarding completed", "Activated", "Trial started", "Paid conversion"]


def two_proportion(a_conv, a_n, b_conv, b_n):
    pa, pb = a_conv / a_n, b_conv / b_n
    diff = pb - pa
    pooled = (a_conv + b_conv) / (a_n + b_n)
    se_pooled = math.sqrt(pooled * (1 - pooled) * (1 / a_n + 1 / b_n))
    z = diff / se_pooled
    p_value = 2 * (1 - stats.norm.cdf(abs(z)))
    se_diff = math.sqrt(pa * (1 - pa) / a_n + pb * (1 - pb) / b_n)
    ci = (diff - 1.96 * se_diff, diff + 1.96 * se_diff)
    # Relative lift CI via log risk-ratio
    rr = pb / pa
    se_log_rr = math.sqrt((1 - pa) / (a_n * pa) + (1 - pb) / (b_n * pb))
    rr_ci = (math.exp(math.log(rr) - 1.96 * se_log_rr), math.exp(math.log(rr) + 1.96 * se_log_rr))
    chi2, chi2_p, _, _ = stats.chi2_contingency(
        [[a_conv, a_n - a_conv], [b_conv, b_n - b_conv]], correction=False)
    return {
        "a_n": int(a_n), "a_conversions": int(a_conv), "a_rate": pa,
        "b_n": int(b_n), "b_conversions": int(b_conv), "b_rate": pb,
        "abs_lift_pp": diff * 100, "rel_lift_pct": (rr - 1) * 100,
        "ci_abs_pp": [ci[0] * 100, ci[1] * 100],
        "ci_rel_pct": [(rr_ci[0] - 1) * 100, (rr_ci[1] - 1) * 100],
        "z": z, "p_value": p_value, "chi2": chi2, "chi2_p": chi2_p,
    }


def sample_size_per_arm(baseline, mde_abs, alpha=0.05, power=0.80):
    z_a, z_b = stats.norm.ppf(1 - alpha / 2), stats.norm.ppf(power)
    p1, p2 = baseline, baseline + mde_abs
    pbar = (p1 + p2) / 2
    n = (z_a * math.sqrt(2 * pbar * (1 - pbar)) + z_b * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2 / mde_abs ** 2
    return math.ceil(n)


def main():
    funnel = pd.read_csv(ROOT / "data/clean/funnel_user_level.csv", parse_dates=["signup_date"])
    raw_users = pd.read_csv(ROOT / "data/raw/raw_users.csv")
    raw_events = pd.read_csv(ROOT / "data/raw/raw_events.csv")
    events = pd.read_csv(ROOT / "data/clean/events.csv")

    # --- cleaning demonstration on raw tables ---
    cleaned_users = raw_users.drop_duplicates(subset="user_id").copy()
    cleaned_users["channel"] = cleaned_users["channel"].str.strip().str.title().replace(
        {"Organic Search": "Organic Search", "Social Ads": "Social Ads"})
    cleaned_events = raw_events.drop_duplicates(subset=["user_id", "event_name"])

    # --- funnel ---
    counts = [int(funnel[f"reached_{s}"].sum()) for s in STEPS]
    funnel_rows = []
    for i, (step, label) in enumerate(zip(STEPS, STEP_LABELS)):
        funnel_rows.append({
            "step": step, "label": label, "users": counts[i],
            "pct_of_signups": counts[i] / counts[0] * 100,
            "step_conversion_pct": (counts[i] / counts[i - 1] * 100) if i else 100.0,
            "drop_off_users": (counts[i - 1] - counts[i]) if i else 0,
        })
    biggest_drop = max(funnel_rows[1:], key=lambda r: r["drop_off_users"])

    def segment_table(col):
        g = funnel.groupby(col).agg(
            signups=("user_id", "count"), activated=("reached_activated", "sum"),
            paid=("reached_paid_conversion", "sum"), revenue=("revenue_net_14d_usd", "sum"))
        g["activation_rate_pct"] = g.activated / g.signups * 100
        g["paid_rate_pct"] = g.paid / g.signups * 100
        g["revenue_per_signup"] = g.revenue / g.signups
        return g.reset_index().to_dict("records")

    by_channel = segment_table("channel")
    by_device = segment_table("device")

    # --- monthly cohorts ---
    funnel["cohort_month"] = funnel.signup_date.dt.to_period("M").astype(str)
    cohort = funnel.groupby("cohort_month").agg(
        signups=("user_id", "count"), activated=("reached_activated", "sum"),
        paid=("reached_paid_conversion", "sum")).reset_index()
    cohort["activation_rate_pct"] = cohort.activated / cohort.signups * 100
    cohort["paid_rate_pct"] = cohort.paid / cohort.signups * 100

    # --- experiment ---
    exp = funnel[funnel.variant.isin(["A", "B"])].copy()
    a, b = exp[exp.variant == "A"], exp[exp.variant == "B"]
    primary = two_proportion(a.reached_paid_conversion.sum(), len(a),
                             b.reached_paid_conversion.sum(), len(b))
    # Sample ratio mismatch check (expected 50/50)
    srm_chi2, srm_p = stats.chisquare([len(a), len(b)])
    # Secondary: activation
    activation = two_proportion(a.reached_activated.sum(), len(a),
                                b.reached_activated.sum(), len(b))
    # Power: n/arm needed to detect +1.0pp and the observed lift at 80% power
    primary["n_per_arm_for_1pp_mde"] = sample_size_per_arm(primary["a_rate"], 0.01)
    primary["n_per_arm_for_observed_lift"] = sample_size_per_arm(
        primary["a_rate"], primary["abs_lift_pp"] / 100)
    # Incremental impact if shipped to a similar monthly signup volume
    exp_months = 2.5  # 1 Apr - 16 Jun
    monthly_signups = len(exp) / exp_months
    primary["est_extra_paid_per_month"] = monthly_signups * primary["abs_lift_pp"] / 100
    primary["est_extra_revenue_per_month"] = (
        b.revenue_net_14d_usd.mean() - a.revenue_net_14d_usd.mean()) * monthly_signups

    # --- segment checks within experiment (exploratory) ---
    seg_checks = {}
    for col in ["device", "channel"]:
        rows = []
        for value, grp in exp.groupby(col):
            ga, gb = grp[grp.variant == "A"], grp[grp.variant == "B"]
            if len(ga) > 100 and len(gb) > 100:
                r = two_proportion(ga.reached_paid_conversion.sum(), len(ga),
                                   gb.reached_paid_conversion.sum(), len(gb))
                rows.append({"segment": value, "a_n": r["a_n"], "b_n": r["b_n"],
                             "a_rate_pct": r["a_rate"] * 100, "b_rate_pct": r["b_rate"] * 100,
                             "abs_lift_pp": r["abs_lift_pp"], "p_value": r["p_value"]})
        seg_checks[col] = rows

    # --- guardrails ---
    def guardrail(df):
        paid = df[df.reached_paid_conversion == 1]
        return {
            "refund_rate_paid_pct": paid.refund_14d.mean() * 100 if len(paid) else None,
            "revenue_per_user_usd": df.revenue_net_14d_usd.mean(),
            "median_time_to_activate_hours": df.time_to_activate_hours.median(),
            "mean_time_to_activate_hours": df.time_to_activate_hours.mean(),
        }
    guardrails = {"A": guardrail(a), "B": guardrail(b)}
    # refund difference test
    refund_test = two_proportion(a.loc[a.reached_paid_conversion == 1, "refund_14d"].sum(),
                                 int(a.reached_paid_conversion.sum()),
                                 b.loc[b.reached_paid_conversion == 1, "refund_14d"].sum(),
                                 int(b.reached_paid_conversion.sum()))
    # time-to-activate Mann-Whitney
    mw = stats.mannwhitneyu(a.time_to_activate_hours.dropna(),
                            b.time_to_activate_hours.dropna(), alternative="two-sided")

    # --- daily experiment trend ---
    exp["signup_day"] = exp.signup_date.dt.date.astype(str)
    daily = exp.groupby(["signup_day", "variant"]).agg(
        n=("user_id", "count"), paid=("reached_paid_conversion", "sum")).reset_index()
    daily["rate_pct"] = daily.paid / daily.n * 100

    checks = {
        "raw_users_dedupe_to_clean": len(cleaned_users) == len(funnel),
        "raw_events_dedupe_to_clean": len(cleaned_events) == len(events),
        "funnel_monotonic_decreasing": all(counts[i] <= counts[i - 1] for i in range(1, len(counts))),
        "paid_equals_event_count": counts[-1] == int((events.event_name == "paid_conversion").sum()),
        "experiment_arms_sum_to_eligible": len(a) + len(b) == int(funnel.experiment_eligible.sum()),
        "no_user_in_both_arms": exp.user_id.is_unique,
        "revenue_only_for_paid": bool((funnel.loc[funnel.reached_paid_conversion == 0, "revenue_14d_usd"] == 0).all()),
    }

    results = {
        "dataset": {"users": len(funnel), "events": len(events),
                    "signup_start": str(funnel.signup_date.min().date()),
                    "signup_end": str(funnel.signup_date.max().date()),
                    "experiment_start": "2026-04-01", "experiment_n": len(exp)},
        "funnel": funnel_rows, "biggest_drop_step": biggest_drop["label"],
        "by_channel": by_channel, "by_device": by_device,
        "cohorts": cohort.to_dict("records"),
        "experiment_primary_paid_conversion": primary,
        "experiment_secondary_activation": activation,
        "srm": {"chi2": float(srm_chi2), "p_value": float(srm_p)},
        "segment_checks": seg_checks,
        "guardrails": guardrails,
        "refund_test": {"abs_diff_pp": refund_test["abs_lift_pp"], "p_value": refund_test["p_value"]},
        "time_to_activate_mannwhitney_p": float(mw.pvalue),
        "daily_trend": daily.to_dict("records"),
        "validation_checks": checks,
    }
    out = ROOT / "validation/results.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(results, indent=2, default=float))

    p = primary
    print(f"Users {len(funnel):,} | events {len(events):,} | experiment n {len(exp):,}")
    for r in funnel_rows:
        print(f"  {r['label']:<22} {r['users']:>7,}  {r['pct_of_signups']:5.1f}% of signups  step conv {r['step_conversion_pct']:.1f}%")
    print(f"A paid {p['a_conversions']:,}/{p['a_n']:,} = {p['a_rate']:.2%} | "
          f"B paid {p['b_conversions']:,}/{p['b_n']:,} = {p['b_rate']:.2%}")
    print(f"Lift {p['abs_lift_pp']:+.2f} pp ({p['rel_lift_pct']:+.1f}% relative), "
          f"95% CI [{p['ci_abs_pp'][0]:+.2f}, {p['ci_abs_pp'][1]:+.2f}] pp, z={p['z']:.2f}, p={p['p_value']:.2e}")
    print(f"SRM p={srm_p:.3f} | refund diff {refund_test['abs_lift_pp']:+.2f} pp p={refund_test['p_value']:.3f} | "
          f"revenue/user A ${guardrails['A']['revenue_per_user_usd']:.2f} B ${guardrails['B']['revenue_per_user_usd']:.2f}")
    print("CHECKS:", checks)
    assert all(checks.values()), "validation check failed"
    print("ALL CHECKS PASS ->", out)


if __name__ == "__main__":
    main()
