"""Build the five README charts (purple/navy, 1600x900) from validation/results.json."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
R = json.loads((ROOT / "validation/results.json").read_text())
PURPLE, NAVY, LIGHT, GREY, TEAL = "#5B2CB4", "#14213D", "#9D6BFF", "#8A8FA3", "#1B998B"
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#CCCCCC",
                     "axes.labelcolor": NAVY, "text.color": NAVY, "xtick.color": NAVY, "ytick.color": NAVY})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(ROOT / "images" / name, dpi=100, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(name)


def style(ax, title, subtitle=None):
    ax.set_title(title, fontsize=17, fontweight="bold", loc="left", color=NAVY, pad=30)
    if subtitle:
        ax.text(0, 1.015, subtitle, transform=ax.transAxes, fontsize=11, color=GREY)
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    ax.grid(axis="x", color="#E8E8F0", linewidth=0.8)
    ax.set_axisbelow(True)


# 1 — Funnel
f = R["funnel"]
fig, ax = plt.subplots(figsize=(16, 9))
labels = [r["label"] for r in f][::-1]
vals = [r["users"] for r in f][::-1]
pct = [r["pct_of_signups"] for r in f][::-1]
colors = [GREY, LIGHT, PURPLE, PURPLE, NAVY, NAVY][::-1]
ax.barh(labels, vals, color=colors, height=0.62)
for i, (v, p) in enumerate(zip(vals, pct)):
    ax.text(v + 350, i, f"{v:,}  ({p:.1f}%)", va="center", fontsize=12, fontweight="bold")
ax.set_xlim(0, max(vals) * 1.22)
ax.set_xlabel("Users reaching step (Jan–Jun 2026 signups, paid within 14 days)")
style(ax, "Product funnel: only 1 in 10 signups becomes a paying customer",
      "Biggest single drop: signup → email verified. Onboarding is the next leak.")
save(fig, "01-funnel.png")

# 2 — Channel & device paid conversion
fig, axes = plt.subplots(1, 2, figsize=(16, 9), gridspec_kw={"width_ratios": [1.6, 1]})
ch = sorted(R["by_channel"], key=lambda r: r["paid_rate_pct"])
axes[0].barh([r["channel"] for r in ch], [r["paid_rate_pct"] for r in ch], color=PURPLE, height=0.6)
for i, r in enumerate(ch):
    axes[0].text(r["paid_rate_pct"] + 0.25, i, f"{r['paid_rate_pct']:.1f}%  (n={r['signups']:,})", va="center", fontsize=11)
axes[0].set_xlim(0, max(r["paid_rate_pct"] for r in ch) * 1.45)
axes[0].set_xlabel("Paid conversion rate (% of signups)")
style(axes[0], "Referral & Partner convert best;\nSocial Ads converts worst")
dv = sorted(R["by_device"], key=lambda r: r["paid_rate_pct"])
axes[1].barh([r["device"] for r in dv], [r["paid_rate_pct"] for r in dv], color=NAVY, height=0.55)
for i, r in enumerate(dv):
    axes[1].text(r["paid_rate_pct"] + 0.25, i, f"{r['paid_rate_pct']:.1f}%", va="center", fontsize=11, fontweight="bold")
axes[1].set_xlim(0, max(r["paid_rate_pct"] for r in dv) * 1.35)
axes[1].set_xlabel("Paid conversion rate (% of signups)")
style(axes[1], "Mobile lags desktop")
fig.suptitle("Conversion quality depends heavily on where users come from", fontsize=17,
             fontweight="bold", color=NAVY, x=0.02, ha="left")
save(fig, "02-conversion-by-channel-device.png")

# 3 — A/B conversion with CI
p = R["experiment_primary_paid_conversion"]
fig, ax = plt.subplots(figsize=(16, 9))
rates = [p["a_rate"] * 100, p["b_rate"] * 100]
# Wilson-style approx CI per arm for display
import math
cis = []
for rate, n in [(p["a_rate"], p["a_n"]), (p["b_rate"], p["b_n"])]:
    se = math.sqrt(rate * (1 - rate) / n) * 100
    cis.append(1.96 * se)
ax.bar(["A — Control\n(existing onboarding)", "B — Treatment\n(redesigned onboarding)"],
       rates, color=[GREY, PURPLE], width=0.45, yerr=cis, capsize=8, error_kw={"elinewidth": 2})
for i, (r, n, c) in enumerate(zip(rates, [p["a_n"], p["b_n"]], [p["a_conversions"], p["b_conversions"]])):
    ax.text(i, r + cis[i] + 0.35, f"{r:.2f}%\n{c:,} / {n:,}", ha="center", fontsize=13, fontweight="bold")
ax.set_ylim(0, max(rates) * 1.35)
ax.set_ylabel("Paid conversion within 14 days (%)")
ax.grid(axis="y", color="#E8E8F0")
ax.annotate(f"Lift {p['abs_lift_pp']:+.2f} pp ({p['rel_lift_pct']:+.1f}% relative)\n"
            f"95% CI [{p['ci_abs_pp'][0]:+.2f}, {p['ci_abs_pp'][1]:+.2f}] pp · p = {p['p_value']:.4f}",
            xy=(0.5, max(rates) * 1.22), ha="center", fontsize=13, color=PURPLE, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.5", fc="#F1EAFE", ec=LIGHT))
style(ax, "A/B test: redesigned onboarding lifts paid conversion", "Error bars: 95% confidence interval per arm")
ax.grid(axis="x", visible=False)
save(fig, "03-ab-test-conversion-ci.png")

# 4 — Daily trend (7-day rolling)
daily = pd.DataFrame(R["daily_trend"])
daily["signup_day"] = pd.to_datetime(daily.signup_day)
fig, ax = plt.subplots(figsize=(16, 9))
for variant, color in [("A", GREY), ("B", PURPLE)]:
    d = daily[daily.variant == variant].sort_values("signup_day")
    roll = d.set_index("signup_day")[["n", "paid"]].rolling("14D").sum().iloc[13:]
    ax.plot(roll.index, roll.paid / roll.n * 100, color=color, linewidth=2.6,
            label=f"Variant {variant}")
ax.set_ylabel("Paid conversion rate, 14-day rolling (%)")
ax.set_xlabel("Signup date (experiment period)")
ax.legend(frameon=False, fontsize=12)
ax.grid(color="#E8E8F0")
for s in ["top", "right"]:
    ax.spines[s].set_visible(False)
ax.set_title("Treatment ahead on most days — no early novelty spike that fades",
             fontsize=17, fontweight="bold", loc="left", color=NAVY)
save(fig, "04-daily-conversion-trend.png")

# 5 — Guardrails / revenue per user
g = R["guardrails"]
fig, axes = plt.subplots(1, 3, figsize=(16, 9))
panels = [
    ("Revenue per user (14d, net)", [g["A"]["revenue_per_user_usd"], g["B"]["revenue_per_user_usd"]], "${:.2f}"),
    ("Refund rate (paid users)", [g["A"]["refund_rate_paid_pct"], g["B"]["refund_rate_paid_pct"]], "{:.1f}%"),
    ("Median hours to activate", [g["A"]["median_time_to_activate_hours"], g["B"]["median_time_to_activate_hours"]], "{:.0f}h"),
]
for ax, (title, vals, fmt) in zip(axes, panels):
    ax.bar(["A", "B"], vals, color=[GREY, PURPLE], width=0.5)
    for i, v in enumerate(vals):
        ax.text(i, v * 1.03, fmt.format(v), ha="center", fontsize=13, fontweight="bold")
    ax.set_ylim(0, max(vals) * 1.3)
    ax.set_title(title, fontsize=13, fontweight="bold", color=NAVY)
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="#E8E8F0")
fig.suptitle("Guardrails: more revenue per user, no refund increase, faster activation",
             fontsize=17, fontweight="bold", color=NAVY, x=0.02, ha="left")
save(fig, "05-revenue-and-guardrails.png")
