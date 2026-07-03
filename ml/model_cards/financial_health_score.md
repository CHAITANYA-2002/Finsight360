# Model Card — Financial Health Score

**Version** 1.0.0 · **Kind** Weighted explainable scorecard ·
**Implementation** `backend/app/services/health_service.py`

## Intended use
One 0–100 number (with grade A+…D) summarizing overall financial
resilience, recalculated automatically on every state-changing business
event and persisted as a time series.

## Method
Eight pillars, each scored 0–100 with a human-readable detail string:

| Pillar | Weight | Full marks when |
|---|---|---|
| Savings rate | 0.20 | saving ≥ 30% of inflows (6-mo avg) |
| Cashflow stability | 0.15 | every recent month net-positive |
| Debt burden | 0.15 | FOIR → 0 (0 at ≥ 50% FOIR) |
| Emergency fund | 0.15 | liquid assets ≥ 6 months of spend |
| Budget adherence | 0.10 | all budgets on pace |
| Investment diversification | 0.10 | low HHI + ≥ 5 asset classes |
| Payment behaviour | 0.10 | no overdue invoices |
| Recurring load | 0.05 | committed outflow → 0% of income |

Score = Σ pillar × weight. Missing data yields a neutral pillar score with
an explanatory detail — absence of data is never punished as failure.

## Why a scorecard and not a learned model
There is no ground-truth label for "financial health" to learn from, and
the score's purpose is to drive user action — which requires every point
to be traceable to a pillar and every pillar to a fix. The weights encode
standard personal-finance doctrine (savings and liquidity dominate) and
are a single reviewable dict in code.

## Invariants (enforced by tests)
- Σ weights = 1.0; weighted pillar sum equals the reported score ±0.05.
- Every pillar always returns a non-empty `detail` explanation.
- Every recalculation writes an audit entry naming the triggering event.

## Limitations
- Income comes from the owner's stated monthly income; if stale, FOIR and
  recurring-load pillars drift.
- Emergency fund proxies liquidity from cash/debt holdings only (bank
  balances arrive with account linking, see ROADMAP).
