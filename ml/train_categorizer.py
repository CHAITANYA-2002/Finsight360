"""Expense categorizer training pipeline.

Trains a Multinomial Naive Bayes classifier on Indian bank transaction
narrations and exports it as a pure-JSON artifact so the API performs
inference without a scikit-learn runtime dependency (and without the
artifact/version-drift problems binary pickles cause).

Reproducibility: the training corpus is generated deterministically
(seed 7) from narration templates; retraining always yields the same
artifact. Metrics are written next to the artifact.

Run:  python ml/train_categorizer.py
"""

import json
import random
import re
from pathlib import Path

from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB

SEED = 7
ARTIFACT_DIR = Path(__file__).parent / "artifacts"
VERSION = "1.0.0"

# narration templates per category: (template, weight)
TEMPLATES: dict[str, list[str]] = {
    "food_dining": [
        "UPI-SWIGGY-{n}@ybl-AXIS BANK", "UPI-ZOMATO-ORDER{n}@paytm", "POS {n} DOMINOS PIZZA",
        "UPI-EATSURE-{n}@ok", "POS {n} MCDONALDS", "UPI-KFC INDIA-{n}@hdfc",
        "UPI-BARBEQUE NATION-{n}@icici", "POS {n} CAFE COFFEE DAY",
    ],
    "groceries": [
        "UPI-BIGBASKET-{n}@ok-HDFC", "UPI-BLINKIT-GROCERY@ok", "UPI-ZEPTO-{n}@ybl",
        "POS {n} DMART AVENUE", "UPI-INSTAMART-{n}@paytm", "POS {n} RELIANCE FRESH",
        "UPI-NATURE BASKET-{n}@axl",
    ],
    "transport": [
        "UPI-UBER-TRIP@paytm", "UPI-OLACABS-{n}@ok", "UPI-RAPIDO BIKE-{n}@ybl",
        "POS {n} DELHI METRO", "UPI-BMTC BUS PASS-{n}@sbi",
    ],
    "fuel": [
        "UPI-HPCL FUEL-PUMP@sbi", "POS {n} INDIAN OIL PETROL", "UPI-BPCL-{n}@hdfc",
        "POS {n} SHELL PETROL PUMP", "UPI-IOCL FUEL-{n}@paytm",
    ],
    "shopping": [
        "POS {n} AMAZON RETAIL", "UPI-FLIPKART-{n}@axl", "UPI-MYNTRA-ORDER{n}@ybl",
        "POS {n} CROMA ELECTRONICS", "UPI-AJIO-{n}@ok", "UPI-MEESHO-{n}@paytm",
        "POS {n} DECATHLON SPORTS", "UPI-NYKAA-{n}@hdfc",
    ],
    "entertainment": [
        "UPI-BOOKMYSHOW-{n}@ybl", "POS {n} PVR CINEMAS", "UPI-INOX MOVIES-{n}@paytm",
        "UPI-STEAM GAMES-{n}@ok",
    ],
    "utilities": [
        "UPI-AIRTEL-POSTPAID@axl", "ACH-D-BESCOM ELECTRICITY-{n}", "UPI-JIO RECHARGE-{n}@ybl",
        "UPI-TATA POWER-{n}@ok", "ACH-D-ACT FIBERNET-{n}", "UPI-INDANE GAS CYLINDER-{n}@sbi",
        "NEFT-N{n}-MSEDCL POWER BILL",
    ],
    "rent": [
        "UPI-NOBROKER RENT PAYMENT-{n}@ybl", "NEFT-N{n}-LANDLORD RENT-JUL",
        "IMPS-P2A-HOUSE RENT-{n}", "UPI-RENT TRANSFER-{n}@ok",
    ],
    "emi_payment": [
        "ACH-D-BAJAJ FIN EMI-{n}", "ACH-D-HDFC LTD HOME LOAN EMI-{n}",
        "NACH-D-LIC HOUSING EMI-{n}", "ACH-D-PERSONAL LOAN EMI-{n}",
    ],
    "insurance": [
        "ACH-D-LIC PREMIUM-{n}", "UPI-POLICYBAZAAR-{n}@ybl", "ACH-D-HDFC ERGO INSURANCE-{n}",
        "NACH-D-STAR HEALTH PREMIUM-{n}", "ACH-D-ICICI PRU LIFE-{n}",
    ],
    "medical": [
        "UPI-APOLLO PHARMACY@ybl", "UPI-PHARMEASY-{n}@ok", "POS {n} 1MG HEALTHCARE",
        "UPI-NETMEDS-{n}@paytm", "POS {n} MANIPAL HOSPITAL", "UPI-DR LAL DIAGNOSTIC-{n}@hdfc",
    ],
    "education": [
        "UPI-UDEMY COURSE-{n}@ybl", "NEFT-N{n}-SCHOOL FEE TERM", "UPI-COURSERA-{n}@ok",
        "POS {n} CROSSWORD BOOKS", "UPI-TUITION FEE-{n}@paytm",
    ],
    "travel": [
        "UPI-IRCTC TICKET-{n}@sbi", "UPI-MAKEMYTRIP-{n}@ybl", "POS {n} INDIGO AIRLINES",
        "UPI-REDBUS-{n}@paytm", "UPI-OYO ROOMS-{n}@ok", "POS {n} AIRBNB STAY",
    ],
    "subscriptions": [
        "UPI-NETFLIX-AUTOPAY@icici", "UPI-SPOTIFY-AUTOPAY@hdfc", "UPI-HOTSTAR-{n}@ybl",
        "UPI-YOUTUBE PREMIUM-{n}@ok", "POS {n} ADOBE SYSTEMS", "UPI-GOOGLE ONE-{n}@axl",
        "UPI-MICROSOFT 365-{n}@paytm", "UPI-PRIME VIDEO-{n}@icici",
    ],
    "investments": [
        "ACH-D-GROWW SIP NIFTY INDEX", "UPI-ZERODHA-{n}@ybl", "ACH-D-SIP MUTUAL FUND-{n}",
        "NEFT-N{n}-PPF DEPOSIT", "UPI-UPSTOX-{n}@ok", "ACH-D-NPS CONTRIBUTION-{n}",
        "UPI-ETMONEY SIP-{n}@hdfc",
    ],
    "transfers": [
        "IMPS-P2A-SELF TRANSFER-{n}", "UPI-SELF ACCOUNT-{n}@ybl", "NEFT-N{n}-OWN ACCOUNT TRANSFER",
        "IMPS-P2P-FAMILY TRANSFER-{n}",
    ],
    "salary": [
        "NEFT-N{n}-PIXELWORKS MEDIA SALARY", "NEFT-N{n}-ACME CORP SALARY-MAR",
        "IMPS-P2A-MONTHLY PAYROLL-{n}", "NEFT-N{n}-TCS SALARY CREDIT",
    ],
    "business_income": [
        "IMPS-P2A-CLIENT PAYMENT-BRANDCRAFT INVOICE", "NEFT-N{n}-CONSULTING FEE Q2",
        "IMPS-P2A-INVOICE SETTLEMENT-{n}", "NEFT-N{n}-FREELANCE PROJECT PAYMENT",
    ],
    "fees_charges": [
        "ATM ANNUAL FEE-{n}", "NEFT CHARGE-{n}", "POS {n} GST PAYMENT",
        "ACH RETURN PENALTY-{n}", "DEBIT CARD AMC-{n}",
    ],
    "cash_withdrawal": [
        "ATM-WDL-{n} MG ROAD", "ATM CASH WDL {n}", "ATM-CASH-{n} KORAMANGALA",
    ],
}

TOKEN = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> str:
    return " ".join(TOKEN.findall(text.lower()))


def build_corpus() -> tuple[list[str], list[str]]:
    rng = random.Random(SEED)
    texts, labels = [], []
    for category, templates in TEMPLATES.items():
        # 60 samples per category, varying reference numbers
        for _ in range(60):
            template = rng.choice(templates)
            texts.append(tokenize(template.format(n=rng.randint(1000, 999999))))
            labels.append(category)
    return texts, labels


def main() -> None:
    texts, labels = build_corpus()
    x_train, x_test, y_train, y_test = train_test_split(
        texts, labels, test_size=0.25, random_state=SEED, stratify=labels
    )

    vectorizer = CountVectorizer(token_pattern=r"[a-z0-9]+")
    model = MultinomialNB(alpha=0.5)
    model.fit(vectorizer.fit_transform(x_train), y_train)

    predictions = model.predict(vectorizer.transform(x_test))
    accuracy = accuracy_score(y_test, predictions)
    macro_f1 = f1_score(y_test, predictions, average="macro")
    report = classification_report(y_test, predictions, output_dict=True, zero_division=0)

    # export as pure-python-friendly JSON
    classes = list(model.classes_)
    vocab = vectorizer.get_feature_names_out()
    feature_log_prob = {}
    for token_index, token in enumerate(vocab):
        feature_log_prob[token] = {
            cls: float(model.feature_log_prob_[class_index][token_index])
            for class_index, cls in enumerate(classes)
        }
    # log-prob assigned to tokens never seen in training (Laplace floor per class)
    default_log_prob = {
        cls: float(min(model.feature_log_prob_[class_index]))
        for class_index, cls in enumerate(classes)
    }

    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    artifact = {
        "kind": "multinomial_nb",
        "version": VERSION,
        "seed": SEED,
        "classes": classes,
        "class_log_prior": {cls: float(model.class_log_prior_[i]) for i, cls in enumerate(classes)},
        "feature_log_prob": feature_log_prob,
        "default_log_prob": default_log_prob,
    }
    with open(ARTIFACT_DIR / "categorizer.json", "w", encoding="utf-8") as fh:
        json.dump(artifact, fh)

    metrics = {
        "version": VERSION,
        "train_samples": len(x_train),
        "test_samples": len(x_test),
        "accuracy": round(accuracy, 4),
        "macro_f1": round(macro_f1, 4),
        "per_class_f1": {cls: round(report[cls]["f1-score"], 4) for cls in classes},
    }
    with open(ARTIFACT_DIR / "categorizer_metrics.json", "w", encoding="utf-8") as fh:
        json.dump(metrics, fh, indent=2)

    print(f"accuracy={accuracy:.4f} macro_f1={macro_f1:.4f} "
          f"({len(x_train)} train / {len(x_test)} test, {len(vocab)} tokens, {len(classes)} classes)")
    print(f"artifact -> {ARTIFACT_DIR / 'categorizer.json'}")


if __name__ == "__main__":
    main()
