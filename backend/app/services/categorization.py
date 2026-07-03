"""Merchant recognition and transaction categorization.

Two layers:
1. A trained model artifact (``ml/artifacts/categorizer.json``) — multinomial
   Naive Bayes weights exported to JSON so inference is pure Python with no
   sklearn runtime dependency. See ml/train_categorizer.py and its model card.
2. A deterministic rule layer that always works, used when the model is
   absent or below its confidence threshold.

Indian bank narrations are noisy (``UPI-SWIGGY-9876@ybl-AXIS…``); merchant
extraction normalizes them before either layer runs.
"""

import json
import logging
import math
import re
from functools import lru_cache
from pathlib import Path

logger = logging.getLogger("finsight.categorization")

ARTIFACT_PATH = Path(__file__).resolve().parents[3] / "ml" / "artifacts" / "categorizer.json"
MODEL_CONFIDENCE_THRESHOLD = 0.55

# --- merchant extraction -------------------------------------------------

_CHANNEL_PATTERNS = [
    re.compile(r"^UPI[-/]([A-Za-z0-9 .&_]+?)(?:[-/@]|$)", re.IGNORECASE),
    re.compile(r"^POS[-/ ]\d*[-/ ]?([A-Za-z0-9 .&_]+)", re.IGNORECASE),
    re.compile(r"^(?:NEFT|IMPS|RTGS)[-/][A-Z0-9]+[-/]([A-Za-z0-9 .&_]+?)(?:[-/]|$)", re.IGNORECASE),
    # the D/C debit-credit marker must be followed by a separator, otherwise
    # a merchant starting with D or C would be swallowed by the marker group
    re.compile(r"^(?:ACH|NACH)[-/ ](?:[DC][-/ ])?([A-Za-z0-9 .&_]+?)(?:[-/]|$)", re.IGNORECASE),
    re.compile(r"^ATM[-/ ]?(?:WDL|CASH)?[-/ ]?([A-Za-z0-9 .&_]*)", re.IGNORECASE),
]

_NOISE = re.compile(r"\b(pvt|ltd|limited|private|india|payments?|technologies|solutions)\b", re.IGNORECASE)


def extract_merchant(description: str) -> str:
    text = description.strip()
    for pattern in _CHANNEL_PATTERNS:
        m = pattern.search(text)
        if m and m.group(1).strip():
            text = m.group(1)
            break
    text = _NOISE.sub("", text)
    text = re.sub(r"[^A-Za-z0-9 &.]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:60].title() if text else "Unknown"


# --- rule layer -----------------------------------------------------------

# keyword -> category. Checked against the full normalized description,
# so channel prefixes and merchant names both match.
RULES: list[tuple[str, str]] = [
    ("swiggy", "food_dining"), ("zomato", "food_dining"), ("dominos", "food_dining"),
    ("mcdonald", "food_dining"), ("kfc", "food_dining"), ("eatsure", "food_dining"),
    ("restaurant", "food_dining"), ("cafe", "food_dining"), ("barbeque", "food_dining"),
    ("bigbasket", "groceries"), ("blinkit", "groceries"), ("zepto", "groceries"),
    ("grofers", "groceries"), ("dmart", "groceries"), ("reliance fresh", "groceries"),
    ("instamart", "groceries"), ("kirana", "groceries"), ("supermarket", "groceries"),
    ("uber", "transport"), ("ola", "transport"), ("rapido", "transport"),
    ("irctc", "travel"), ("makemytrip", "travel"), ("goibibo", "travel"),
    ("indigo", "travel"), ("air india", "travel"), ("vistara", "travel"),
    ("oyo", "travel"), ("airbnb", "travel"), ("cleartrip", "travel"),
    ("redbus", "travel"),
    ("hpcl", "fuel"), ("bpcl", "fuel"), ("iocl", "fuel"), ("petrol", "fuel"),
    ("fuel", "fuel"), ("shell", "fuel"), ("indian oil", "fuel"),
    ("amazon", "shopping"), ("flipkart", "shopping"), ("myntra", "shopping"),
    ("ajio", "shopping"), ("meesho", "shopping"), ("nykaa", "shopping"),
    ("croma", "shopping"), ("decathlon", "shopping"), ("ikea", "shopping"),
    ("netflix", "subscriptions"), ("spotify", "subscriptions"), ("hotstar", "subscriptions"),
    ("prime video", "subscriptions"), ("youtube premium", "subscriptions"),
    ("apple.com", "subscriptions"), ("google one", "subscriptions"),
    ("adobe", "subscriptions"), ("microsoft 365", "subscriptions"), ("jiocinema", "subscriptions"),
    ("bookmyshow", "entertainment"), ("pvr", "entertainment"), ("inox", "entertainment"),
    ("gaming", "entertainment"), ("steam", "entertainment"),
    ("electricity", "utilities"), ("bescom", "utilities"), ("msedcl", "utilities"),
    ("tata power", "utilities"), ("adani electricity", "utilities"),
    ("airtel", "utilities"), ("jio", "utilities"), ("vodafone", "utilities"),
    ("broadband", "utilities"), ("act fibernet", "utilities"), ("water bill", "utilities"),
    ("gas cylinder", "utilities"), ("indane", "utilities"), ("piped gas", "utilities"),
    ("rent", "rent"), ("nobroker", "rent"), ("landlord", "rent"),
    ("emi", "emi_payment"), ("loan", "emi_payment"), ("bajaj fin", "emi_payment"),
    ("hdfc ltd", "emi_payment"), ("lic housing", "emi_payment"),
    ("lic ", "insurance"), ("policybazaar", "insurance"), ("insurance", "insurance"),
    ("icici pru", "insurance"), ("hdfc ergo", "insurance"), ("star health", "insurance"),
    ("apollo", "medical"), ("pharmacy", "medical"), ("pharmeasy", "medical"),
    ("1mg", "medical"), ("netmeds", "medical"), ("hospital", "medical"),
    ("clinic", "medical"), ("diagnostic", "medical"),
    ("school", "education"), ("college", "education"), ("udemy", "education"),
    ("coursera", "education"), ("byjus", "education"), ("tuition", "education"),
    ("zerodha", "investments"), ("groww", "investments"), ("upstox", "investments"),
    ("mutual fund", "investments"), ("sip", "investments"), ("nps", "investments"),
    ("ppf", "investments"), ("etmoney", "investments"), ("indmoney", "investments"),
    ("salary", "salary"), ("payroll", "salary"), ("stipend", "salary"),
    ("invoice", "business_income"), ("client payment", "business_income"),
    ("consulting fee", "business_income"),
    ("atm", "cash_withdrawal"), ("cash wdl", "cash_withdrawal"), ("cash withdrawal", "cash_withdrawal"),
    ("charge", "fees_charges"), ("annual fee", "fees_charges"), ("gst", "fees_charges"),
    ("penalty", "fees_charges"), ("amc", "fees_charges"),
    ("transfer", "transfers"), ("self", "transfers"),
]


def categorize_by_rules(description: str, merchant: str) -> str | None:
    haystack = f"{description} {merchant}".lower()
    for keyword, category in RULES:
        if keyword in haystack:
            return category
    return None


# --- model layer ----------------------------------------------------------

_TOKEN = re.compile(r"[a-z0-9]+")


@lru_cache(maxsize=1)
def _load_model() -> dict | None:
    if not ARTIFACT_PATH.exists():
        return None
    try:
        with open(ARTIFACT_PATH, encoding="utf-8") as fh:
            model = json.load(fh)
        assert model["kind"] == "multinomial_nb"
        logger.info("categorizer model v%s loaded (%d classes)", model.get("version"), len(model["classes"]))
        return model
    except Exception:  # noqa: BLE001 — a corrupt artifact must not break imports
        logger.exception("failed to load categorizer artifact; rule layer only")
        return None


def categorize_by_model(description: str, merchant: str) -> tuple[str, float] | None:
    model = _load_model()
    if model is None:
        return None
    tokens = _TOKEN.findall(f"{description} {merchant}".lower())
    if not tokens:
        return None
    log_probs = dict(model["class_log_prior"])
    feature_log_prob = model["feature_log_prob"]  # token -> {class: logp}
    default_log_prob = model["default_log_prob"]  # {class: logp} for unseen tokens
    for token in tokens:
        token_probs = feature_log_prob.get(token, default_log_prob)
        for cls in log_probs:
            log_probs[cls] += token_probs.get(cls, default_log_prob[cls])
    best = max(log_probs, key=log_probs.get)
    # softmax over log joint for a calibrated-ish confidence
    max_lp = log_probs[best]
    denom = sum(math.exp(lp - max_lp) for lp in log_probs.values())
    confidence = 1.0 / denom
    return best, confidence


def categorize(description: str, merchant: str, txn_type: str) -> tuple[str, str]:
    """Returns (category, source). Credits default to income-ish categories."""
    model_result = categorize_by_model(description, merchant)
    if model_result and model_result[1] >= MODEL_CONFIDENCE_THRESHOLD:
        return model_result[0], "model"
    rule_category = categorize_by_rules(description, merchant)
    if rule_category:
        return rule_category, "rule"
    if txn_type == "credit":
        return "transfers", "rule"
    return "other", "rule"
