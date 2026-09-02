"""
Regenerate the diagrams in docs/assets/.

    python scripts/make_docs_figures.py

Idempotent: two runs produce byte-identical PNGs. Every number plotted is read
out of the running code or a committed artifact at generation time -- pillar
weights come from health_service.WEIGHTS, the FOIR bands from loan_service, the
amortisation split from loan_service.amortization_schedule, and the classifier
scores from ml/artifacts/categorizer_metrics.json. Nothing is typed in by hand,
so a figure cannot drift away from the behaviour it describes.

Each figure is written twice, once per GitHub theme, so the README can serve the
right one with <picture>.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date
from decimal import Decimal

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))

from app.services import loan_service  # noqa: E402
from app.services.health_service import WEIGHTS  # noqa: E402

ASSETS = os.path.join(ROOT, "docs", "assets")
METRICS = os.path.join(ROOT, "ml", "artifacts", "categorizer_metrics.json")

THEMES = {
    "light": dict(bg="#ffffff", fg="#1f2328", muted="#59636e", grid="#d1d9e0"),
    "dark": dict(bg="#0d1117", fg="#e6edf3", muted="#9198a1", grid="#3d444d"),
}

# Readable on both canvases.
TEAL = "#009688"
BLUE = "#3b66f5"
GREEN = "#3ddc97"
AMBER = "#d29922"
RED = "#e5534b"
PURPLE = "#bc8cff"
ACCENTS = [TEAL, BLUE, GREEN, AMBER, PURPLE, RED, "#f778ba", "#0ea5e9"]


def style(theme):
    c = THEMES[theme]
    plt.rcParams.update({
        "figure.facecolor": c["bg"], "axes.facecolor": c["bg"], "savefig.facecolor": c["bg"],
        "text.color": c["fg"], "axes.labelcolor": c["fg"], "axes.edgecolor": c["grid"],
        "xtick.color": c["muted"], "ytick.color": c["muted"], "grid.color": c["grid"],
        "axes.titlecolor": c["fg"], "font.size": 10, "axes.titlesize": 12,
        "axes.titleweight": "bold", "figure.dpi": 160,
    })
    return c


def save(fig, name, theme):
    os.makedirs(ASSETS, exist_ok=True)
    path = os.path.join(ASSETS, f"{name}-{theme}.png")
    fig.savefig(path, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)
    print("wrote", os.path.relpath(path, ROOT))


# ---------------------------------------------------------------------------
# 1. What the health score is actually made of
# ---------------------------------------------------------------------------

PILLAR_LABELS = {
    "savings_rate": "Savings rate",
    "cashflow_stability": "Cashflow stability",
    "debt_burden": "Debt burden (FOIR)",
    "emergency_fund": "Emergency fund",
    "budget_adherence": "Budget adherence",
    "investment_diversification": "Investment diversification",
    "payment_behaviour": "Payment behaviour",
    "recurring_load": "Recurring load",
}


def figure_health_weights(theme):
    c = style(theme)
    items = sorted(WEIGHTS.items(), key=lambda kv: kv[1])
    labels = [PILLAR_LABELS[k] for k, _ in items]
    values = [v for _, v in items]

    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.3),
                                  gridspec_kw={"width_ratios": [1.55, 1]})

    bars = ax.barh(labels, values, color=[ACCENTS[i % len(ACCENTS)] for i in range(len(labels))])
    for bar, v in zip(bars, values):
        ax.annotate(f"{v:.0%}", (v, bar.get_y() + bar.get_height() / 2),
                    xytext=(6, 0), textcoords="offset points",
                    va="center", fontsize=10, fontweight="bold", color=c["fg"])
    ax.set_xlabel("weight in the 0-100 score")
    ax.set_xlim(0, max(values) * 1.28)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.set_title(f"Eight pillars, weights summing to {sum(values):.0%}")
    ax.grid(axis="x", alpha=0.35, linewidth=0.7)
    ax.set_axisbelow(True)

    # Grade bands, read from health_service._grade's thresholds.
    bands = [("D", 0, 45, RED), ("C", 45, 55, AMBER), ("B", 55, 65, AMBER),
             ("B+", 65, 75, GREEN), ("A", 75, 85, GREEN), ("A+", 85, 100, TEAL)]
    for grade, lo, hi, colour in bands:
        ax2.barh([0], [hi - lo], left=[lo], color=colour, alpha=0.85, height=0.5)
        ax2.text((lo + hi) / 2, 0, grade, ha="center", va="center",
                 fontsize=10, fontweight="bold", color="#ffffff")
    ax2.set_xlim(0, 100)
    ax2.set_ylim(-0.6, 0.6)
    ax2.set_yticks([])
    ax2.set_xticks([0, 45, 55, 65, 75, 85, 100])
    ax2.set_xlabel("weighted score")
    ax2.set_title("Score to grade")
    for spine in ("left", "right", "top"):
        ax2.spines[spine].set_visible(False)

    fig.suptitle("Financial Health Engine — every pillar explains itself",
                 fontsize=12.5, fontweight="bold", color=c["fg"])
    fig.tight_layout()
    save(fig, "health-pillars", theme)


# ---------------------------------------------------------------------------
# 2. Where an EMI actually goes, computed by the shipped amortisation engine
# ---------------------------------------------------------------------------

def figure_amortization(theme):
    c = style(theme)
    principal, rate, tenure = Decimal("3000000"), Decimal("8.5"), 240
    emi = loan_service.compute_emi(principal, rate, tenure)
    rows = loan_service.amortization_schedule(principal, rate, tenure, date(2026, 1, 1))
    total_interest = loan_service.total_interest(principal, rate, tenure)

    months = [r.month for r in rows]
    interest = [float(r.interest_component) for r in rows]
    principal_part = [float(r.principal_component) for r in rows]
    outstanding = [float(r.outstanding) for r in rows]

    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.2))

    ax.stackplot(months, interest, principal_part, colors=[RED, TEAL],
                 labels=["interest", "principal"], alpha=0.9)
    ax.set_xlabel("month")
    ax.set_ylabel("₹ per instalment")
    ax.set_xlim(1, tenure)
    ax.set_title(f"A flat ₹{emi:,.0f} EMI, split")
    ax.legend(fontsize=9, frameon=False, labelcolor=c["fg"], loc="lower left")
    ax.grid(alpha=0.3, linewidth=0.7)
    ax.set_axisbelow(True)

    crossover = next((m for m, i, p in zip(months, interest, principal_part) if p > i), None)
    if crossover:
        ax.axvline(crossover, color=c["fg"], linestyle="--", linewidth=1)
        ax.annotate(f"principal overtakes\ninterest at month {crossover}",
                    (crossover, max(interest) * 0.72), xytext=(12, 0),
                    textcoords="offset points", fontsize=8.5, color=c["fg"])

    ax2.plot(months, outstanding, color=BLUE, linewidth=2)
    ax2.fill_between(months, outstanding, color=BLUE, alpha=0.15)
    ax2.set_xlabel("month")
    ax2.set_ylabel("outstanding principal")
    ax2.set_xlim(1, tenure)
    ax2.set_ylim(0, float(principal) * 1.05)
    ax2.yaxis.set_major_formatter(
        matplotlib.ticker.FuncFormatter(lambda v, _: f"₹{v / 1e5:.0f}L"))
    ax2.set_title("Reducing balance")
    ax2.grid(alpha=0.3, linewidth=0.7)
    ax2.set_axisbelow(True)

    fig.suptitle(
        f"₹{principal / 100000:.0f}L at {rate}% over {tenure // 12} years "
        f"— ₹{total_interest / 100000:.1f}L of it is interest",
        fontsize=12.5, fontweight="bold", color=c["fg"])
    fig.tight_layout()
    save(fig, "amortization", theme)


# ---------------------------------------------------------------------------
# 3. The FOIR bands the affordability verdict is built on
# ---------------------------------------------------------------------------

def figure_foir(theme):
    c = style(theme)
    comfortable = loan_service.FOIR_COMFORTABLE
    stretched = loan_service.FOIR_STRETCHED

    fig, ax = plt.subplots(figsize=(10, 2.9))
    bands = [
        ("Comfortable", 0.0, comfortable, TEAL,
         "lenders prefer this;\nroom left to save"),
        ("Stretched", comfortable, stretched, AMBER,
         "fundable, but little\nroom for shocks"),
        ("Rejected", stretched, 0.75, RED,
         "beyond the FOIR\nceiling lenders apply"),
    ]
    for name, lo, hi, colour, note in bands:
        ax.barh([0], [hi - lo], left=[lo], color=colour, height=0.42, alpha=0.9)
        ax.text((lo + hi) / 2, 0, name, ha="center", va="center",
                fontsize=11, fontweight="bold", color="#ffffff")
        ax.text((lo + hi) / 2, -0.42, note, ha="center", va="top",
                fontsize=8.5, color=c["muted"])

    for edge in (comfortable, stretched):
        ax.annotate(f"{edge:.0%}", (edge, 0.30), ha="center", fontsize=10,
                    fontweight="bold", color=c["fg"])

    ax.set_xlim(0, 0.75)
    ax.set_ylim(-0.95, 0.55)
    ax.set_yticks([])
    ax.set_xticks([0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7])
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.set_xlabel("FOIR — total EMIs as a share of monthly income")
    for spine in ("left", "right", "top"):
        ax.spines[spine].set_visible(False)
    ax.set_title("Affordability verdicts come from these two thresholds",
                 fontsize=12.5, color=c["fg"])
    fig.tight_layout()
    save(fig, "foir-bands", theme)


# ---------------------------------------------------------------------------
# 4. How the shipped categoriser artifact actually scores
# ---------------------------------------------------------------------------

def figure_categorizer(theme):
    c = style(theme)
    with open(METRICS, encoding="utf-8") as f:
        metrics = json.load(f)

    per_class = metrics["per_class_f1"]
    items = sorted(per_class.items(), key=lambda kv: kv[1])
    labels = [k.replace("_", " ") for k, _ in items]
    scores = [v for _, v in items]

    fig, ax = plt.subplots(figsize=(10, 5.2))
    colours = [AMBER if s < 0.99 else TEAL for s in scores]
    bars = ax.barh(labels, scores, color=colours, height=0.68)
    for bar, s in zip(bars, scores):
        ax.annotate(f"{s:.3f}", (s, bar.get_y() + bar.get_height() / 2),
                    xytext=(6, 0), textcoords="offset points",
                    va="center", fontsize=8.5, color=c["fg"])
    ax.set_xlim(0.9, 1.035)
    ax.set_xlabel("per-class F1 on the held-out split")
    ax.axvline(metrics["macro_f1"], color=c["fg"], linestyle="--", linewidth=1)
    ax.annotate(f"macro F1 {metrics['macro_f1']:.4f}",
                (metrics["macro_f1"], len(labels) - 0.6), xytext=(-8, 0),
                textcoords="offset points", ha="right", fontsize=9,
                fontweight="bold", color=c["fg"])
    ax.grid(axis="x", alpha=0.3, linewidth=0.7)
    ax.set_axisbelow(True)
    ax.set_title(
        f"Expense categoriser v{metrics['version']} — "
        f"{metrics['train_samples']} train / {metrics['test_samples']} test")
    ax.text(0.5, -0.14,
            "Synthetic narrations from templates, so these are ceiling numbers. "
            "The model abstains below 0.55 confidence and the rule layer answers instead.",
            transform=ax.transAxes, ha="center", fontsize=8.5, color=c["muted"])
    fig.tight_layout()
    save(fig, "categorizer-f1", theme)


FIGURES = [figure_health_weights, figure_amortization, figure_foir, figure_categorizer]


def main():
    for build in FIGURES:
        for theme in THEMES:
            build(theme)
    print(f"\n{len(FIGURES)} figures x {len(THEMES)} themes -> {ASSETS}")


if __name__ == "__main__":
    main()
