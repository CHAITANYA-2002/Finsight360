# Model Card — Expense Categorizer

**Version** 1.0.0 · **Kind** Multinomial Naive Bayes · **Artifact** `ml/artifacts/categorizer.json`

## Intended use
Assign one of 20 spend/income categories to a normalized Indian bank
transaction narration (UPI / NEFT / IMPS / POS / ACH). Serves as the first
layer of the categorization service; a deterministic keyword rule layer is
the fallback, and users can always override (overrides are stored with
`category_source = "user"` and audited).

## Training pipeline
`ml/train_categorizer.py` — fully reproducible (seed 7):
1. Generate 1,200 labeled narrations (60/category) from 100+ templates
   modeled on real Indian bank narration formats.
2. Tokenize (`[a-z0-9]+`), CountVectorizer, MultinomialNB (α = 0.5).
3. 75/25 stratified split, evaluate, export weights to JSON.

The JSON export means **inference is pure Python** — the API has no
scikit-learn dependency and no pickle-version drift risk.

## Evaluation (held-out test set)
| Metric | Value |
|---|---|
| Accuracy | 0.9967 |
| Macro F1 | 0.9967 |

Per-class metrics: `ml/artifacts/categorizer_metrics.json`.

## Limitations — read before trusting the numbers
- **The corpus is synthetic.** Templates mimic real narration shapes, but the
  99.7% score reflects template regularity, not real-world messiness. On real
  statements expect materially lower accuracy for long-tail merchants; that is
  exactly why the rule layer and the 0.55 confidence threshold exist.
- Unknown merchants (tokens never seen in training) get near-uniform
  posteriors and fall below the threshold → routed to the rule layer →
  `other` if no rule matches. The model **prefers abstention to fabrication**.
- English/Hinglish narrations only; no regional-language support.
- Categories are fixed; retraining is required to add one.

## Explainability
Naive Bayes log-probabilities are directly inspectable per token in the
artifact. The API records which layer decided (`category_source`:
`model` / `rule` / `user`) on every transaction.

## Retraining
```
pip install -r ml/requirements.txt
python ml/train_categorizer.py   # deterministic; commit artifact + metrics
```
