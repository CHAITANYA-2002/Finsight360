# Model Card — Recurring Expense & Subscription Detection

**Version** 1.0.0 · **Kind** Deterministic statistical heuristic ·
**Implementation** `backend/app/services/recurring_service.py`

## Intended use
Identify recurring payment relationships (rent, EMIs, subscriptions,
utility autopay) from imported debits, to power the subscription-waste
insight, upcoming-bills projection, and the recurring-load health pillar.

## Method
Group debits by (merchant, category). A group is **recurring** when:
1. ≥ 3 occurrences,
2. median inter-payment gap falls in a known cadence window —
   weekly 6–8d, monthly 25–35d, quarterly 80–100d,
3. amount coefficient of variation < 0.25.

A recurring group is a **subscription** when its category is
subscription-like (subscriptions/utilities/insurance/rent/emi_payment) or
amounts are near-identical (CV < 0.05). Monthly committed load =
Σ avg_amount × 30 / median_gap.

## Why a heuristic and not a model
Recurrence is a property with a crisp, auditable definition. A supervised
model would add opacity without accuracy on the V1 data volume. The
definition doubles as the explanation shown to users.

## Evaluation
Property-based expectations enforced in the API test suite (grouping,
cadence, dedup interplay with imports). On the deterministic demo dataset
the detector recovers all 8 planted recurring relationships with no false
positives among one-off spends.

## Limitations
- Variable-amount recurring spends (e.g. petrol every ~30d with high
  variance) are missed by design (CV guard).
- Annual subscriptions need ≥ 3 years of history to qualify — effectively
  undetected at V1.
- Merchant-name instability (same payee, different narration) splits groups;
  mitigated by merchant extraction normalization.
