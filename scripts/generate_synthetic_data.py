"""Generate a seeded, synthetic product funnel + A/B test dataset.

Story: a B2B SaaS product. New users move through
signup -> email verified -> onboarding completed -> activated ->
trial started -> paid conversion (within 14 days of signup).

From 1 Apr 2026, eligible new signups were randomised 50/50 into:
  A (control)   - existing onboarding flow
  B (treatment) - redesigned onboarding checklist + guided first action

The treatment was designed to lift onboarding completion and activation.
All analysis in this repo recomputes the effect from the generated data;
nothing in the README is hard-coded from the parameters below.

Outputs messy raw tables (data/raw/) and clean analysis tables (data/clean/).
Synthetic data only - no real users.
"""
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 7
N_USERS = 22_000
START = pd.Timestamp("2026-01-01")
SIGNUP_END = pd.Timestamp("2026-06-16")  # allows a full 14-day window to 30 Jun
EXPERIMENT_START = pd.Timestamp("2026-04-01")

ROOT = Path(__file__).resolve().parents[1]
rng = np.random.default_rng(SEED)

CHANNELS = ["Organic Search", "Paid Search", "Social Ads", "Referral", "Partner", "Direct"]
CHANNEL_W = [0.24, 0.22, 0.20, 0.12, 0.08, 0.14]
# Multiplicative quality on each conditional step probability
CHANNEL_Q = {
    "Organic Search": 1.02, "Paid Search": 0.99, "Social Ads": 0.93,
    "Referral": 1.07, "Partner": 1.09, "Direct": 1.00,
}
DEVICES = ["Desktop", "Mobile", "Tablet"]
DEVICE_W = [0.52, 0.41, 0.07]
DEVICE_Q = {"Desktop": 1.02, "Mobile": 0.95, "Tablet": 0.99}
COUNTRIES = ["United States", "Nigeria", "United Kingdom", "India", "Germany", "Brazil", "Canada", "Australia"]
COUNTRY_W = [0.30, 0.14, 0.12, 0.14, 0.08, 0.08, 0.07, 0.07]
SEGMENTS = ["Individual", "SMB", "Mid-Market"]
SEGMENT_W = [0.45, 0.40, 0.15]
SEGMENT_Q = {"Individual": 0.98, "SMB": 1.01, "Mid-Market": 1.03}

STEPS = ["signup", "email_verified", "onboarding_completed", "activated", "trial_started", "paid_conversion"]
# Baseline conditional probabilities for steps 2..6 (control)
BASE_P = {"email_verified": 0.82, "onboarding_completed": 0.68, "activated": 0.72,
          "trial_started": 0.55, "paid_conversion": 0.38}
# Treatment effect on conditional probabilities (absolute points)
TREATMENT_LIFT = {"email_verified": 0.00, "onboarding_completed": 0.05, "activated": 0.04,
                  "trial_started": 0.01, "paid_conversion": 0.00}

PLAN_BY_SEGMENT = {
    "Individual": (["Starter", "Growth"], [0.85, 0.15]),
    "SMB": (["Starter", "Growth", "Enterprise"], [0.35, 0.55, 0.10]),
    "Mid-Market": (["Growth", "Enterprise"], [0.55, 0.45]),
}
PLAN_PRICE = {"Starter": 29, "Growth": 79, "Enterprise": 249}


def clip(p):
    return float(np.clip(p, 0.01, 0.98))


def main():
    days = (SIGNUP_END - START).days + 1
    # Slight growth over time
    day_weights = np.linspace(0.85, 1.20, days)
    day_weights /= day_weights.sum()
    signup_day = rng.choice(days, size=N_USERS, p=day_weights)
    signup_ts = (START + pd.to_timedelta(signup_day, unit="D")
                 + pd.to_timedelta(rng.integers(0, 24 * 60, N_USERS), unit="m"))

    channel = rng.choice(CHANNELS, N_USERS, p=CHANNEL_W)
    device = rng.choice(DEVICES, N_USERS, p=DEVICE_W)
    country = rng.choice(COUNTRIES, N_USERS, p=COUNTRY_W)
    segment = rng.choice(SEGMENTS, N_USERS, p=SEGMENT_W)

    eligible = signup_ts >= EXPERIMENT_START
    variant = np.where(eligible, rng.choice(["A", "B"], N_USERS), "not_in_experiment")

    quality = np.array([CHANNEL_Q[c] for c in channel]) * np.array([DEVICE_Q[d] for d in device]) \
        * np.array([SEGMENT_Q[s] for s in segment])

    reached = {"signup": np.ones(N_USERS, dtype=bool)}
    prev = reached["signup"]
    for step in STEPS[1:]:
        p = BASE_P[step] * quality
        p = p + np.where(variant == "B", TREATMENT_LIFT[step], 0.0)
        p = np.clip(p, 0.01, 0.98)
        cur = prev & (rng.random(N_USERS) < p)
        reached[step] = cur
        prev = cur

    # Timestamps: cumulative delays, all inside the 14-day window
    delays_h = {
        "email_verified": rng.gamma(1.2, 2.0, N_USERS),
        "onboarding_completed": rng.gamma(1.5, 10.0, N_USERS),
        "activated": rng.gamma(1.4, 14.0, N_USERS) * np.where(variant == "B", 0.75, 1.0),
        "trial_started": rng.gamma(1.3, 30.0, N_USERS),
        "paid_conversion": rng.gamma(1.6, 55.0, N_USERS),
    }
    step_ts = {"signup": signup_ts}
    t = signup_ts.copy()
    for step in STEPS[1:]:
        t = t + pd.to_timedelta(delays_h[step], unit="h")
        step_ts[step] = t

    paid = reached["paid_conversion"]
    plan = np.array([None] * N_USERS, dtype=object)
    for seg, (plans, w) in PLAN_BY_SEGMENT.items():
        m = paid & (segment == seg)
        plan[m] = rng.choice(plans, m.sum(), p=w)
    revenue = np.where(paid, [PLAN_PRICE[p] if p else 0 for p in plan], 0).astype(float)
    refund = paid & (rng.random(N_USERS) < np.where(variant == "B", 0.045, 0.040))
    revenue_net = np.where(refund, 0.0, revenue)

    user_id = [f"u_{i:06d}" for i in range(1, N_USERS + 1)]
    users = pd.DataFrame({
        "user_id": user_id,
        "signup_timestamp": signup_ts,
        "signup_date": signup_ts.normalize(),
        "channel": channel, "device": device, "country": country, "segment": segment,
        "experiment_eligible": eligible, "variant": variant,
    })

    funnel = users.copy()
    for step in STEPS:
        funnel[f"reached_{step}"] = reached[step].astype(int)
        funnel[f"{step}_timestamp"] = np.where(reached[step], step_ts[step], pd.NaT)
    funnel["plan"] = plan
    funnel["revenue_14d_usd"] = revenue
    funnel["refund_14d"] = refund.astype(int)
    funnel["revenue_net_14d_usd"] = revenue_net
    funnel["time_to_activate_hours"] = np.where(
        reached["activated"],
        (step_ts["activated"] - signup_ts).total_seconds() / 3600, np.nan).round(2)

    events = []
    for step in STEPS:
        m = reached[step]
        events.append(pd.DataFrame({
            "user_id": np.array(user_id)[m], "event_name": step,
            "event_timestamp": step_ts[step][m],
            "variant": variant[m], "channel": channel[m], "device": device[m],
        }))
    events = pd.concat(events).sort_values(["event_timestamp", "user_id"]).reset_index(drop=True)

    assignments = users.loc[eligible, ["user_id", "signup_timestamp", "variant", "channel", "device"]].copy()
    assignments["experiment_name"] = "onboarding_redesign_2026q2"

    # ---- messy raw copies: duplicates, casing, whitespace, nulls ----
    raw_users = users.copy()
    raw_users["channel"] = raw_users["channel"].replace(
        {"Organic Search": "organic search", "Social Ads": "SOCIAL ADS", "Paid Search": "Paid Search "})
    raw_users.loc[rng.random(N_USERS) < 0.02, "country"] = np.nan
    raw_users["device"] = raw_users["device"].replace({"Mobile": "mobile", "Desktop": "DESKTOP"})
    raw_users = pd.concat([raw_users, raw_users.sample(110, random_state=SEED)]).sample(frac=1, random_state=SEED)

    raw_events = pd.concat([events, events.sample(400, random_state=SEED)]).sample(frac=1, random_state=SEED)
    raw_assignments = assignments.copy()
    raw_assignments["variant"] = raw_assignments["variant"].replace({"A": "a", "B": "b"})

    (ROOT / "data/raw").mkdir(parents=True, exist_ok=True)
    (ROOT / "data/clean").mkdir(parents=True, exist_ok=True)
    raw_users.to_csv(ROOT / "data/raw/raw_users.csv", index=False)
    raw_events.to_csv(ROOT / "data/raw/raw_events.csv", index=False)
    raw_assignments.to_csv(ROOT / "data/raw/raw_experiment_assignments.csv", index=False)
    users.to_csv(ROOT / "data/clean/users.csv", index=False)
    events.to_csv(ROOT / "data/clean/events.csv", index=False)
    assignments.to_csv(ROOT / "data/clean/experiment_assignments.csv", index=False)
    funnel.to_csv(ROOT / "data/clean/funnel_user_level.csv", index=False)

    print(f"users={len(users):,} events={len(events):,} experiment_n={len(assignments):,}")
    print("funnel:", {s: int(reached[s].sum()) for s in STEPS})
    for v in ["A", "B"]:
        m = variant == v
        print(v, int(m.sum()), "paid", int(paid[m].sum()), f"{paid[m].mean():.4%}")


if __name__ == "__main__":
    main()
