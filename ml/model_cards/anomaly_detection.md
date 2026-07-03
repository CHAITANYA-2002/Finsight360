# Model Card — Spending Anomaly Detection

**Version** 1.0.0 · **Kind** Robust z-score (median/MAD) ·
**Implementation** `backend/app/services/transaction_service.py::detect_anomalies`

## Intended use
Flag individual debit transactions that are extreme for their category, to
power the spending-anomaly insight ("verify this — possible billing error
or fraud").

## Method
Per category with ≥ 5 debits:
- robust z = 0.6745 × (amount − median) / MAD
- flag when z > 3.5 **and** amount > 1% of average monthly outflow
  (materiality floor — a ₹90 coffee that is 5σ for its category is noise).
- lookback window 120 days; top 20 by severity.

Median/MAD instead of mean/σ so one huge outlier cannot mask itself by
inflating the baseline.

## Why not IsolationForest
Evaluated qualitatively during design: tree-based novelty scores are
uninterpretable to end users and require artifact management for marginal
gain at V1 volumes. The z-score's explanation ("your typical grocery spend
is ₹850, this was ₹14,200 — 6.1σ") *is* the product feature. Revisit when
multi-dimensional anomalies (time-of-day, merchant-first-seen, velocity)
are added.

## Evaluation
On the deterministic demo dataset the planted anomaly (₹1,48,000
electronics purchase vs ₹900–4,200 typical shopping) is detected at
z ≈ 30+ with zero false positives among ~250 routine transactions.

## Limitations
- Univariate: only the amount within a category is considered.
- New categories with < 5 transactions are exempt (cold start).
- A gradual spending drift never trips a point-anomaly detector.
