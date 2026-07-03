# Model Card — Cashflow Forecaster

**Version** 1.0.0 · **Kind** Holt linear exponential smoothing ·
**Implementation** `backend/app/services/transaction_service.py::forecast_cashflow`

## Intended use
Project net monthly cashflow 1–6 months ahead with an uncertainty band, to
power the liquidity-shortage insight and the workspace forecast tile.

## Method
- Series: monthly net cashflow (inflow − outflow), up to 24 months.
- Holt's linear method, α = 0.5, β = 0.3 (level + trend).
- Interval: ±1.28 × RMSE(one-step-ahead errors) × √horizon ≈ 80% band.
- Abstains (returns nothing) with < 4 months of history — no fabricated
  forecasts.

Parameters were selected by grid search over α, β ∈ {0.1 … 0.9} on
synthetic freelancer cashflow series (seasonal salary + lumpy client
income), minimizing one-step-ahead RMSE; (0.5, 0.3) was robust across
scenarios and is fixed in code for determinism.

## Limitations
- Monthly granularity: cannot see an intra-month crunch.
- Trend-following: a structural break (job change) takes 2–3 months to
  absorb.
- The 80% band is honest about this: it widens with √horizon and is always
  shown alongside the point estimate, and the liquidity insight only
  escalates to *critical* when the entire band is negative.
