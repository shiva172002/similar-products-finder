"""Shared English normalization and label preparation for reviews."""

import re
import unicodedata
from html import unescape

import pandas as pd

from backend.config import BACKEND_DIR

DATA = BACKEND_DIR / "data/reviews.csv"
MODELS = BACKEND_DIR / "models/reviews"
LABELS = ["Negative", "Neutral", "Positive"]
STARS = ["1", "2", "3", "4", "5"]
SEED = 42
LIMIT = 128
EMOJI = {
    "😍": "love",
    "😊": "happy",
    "👍": "good",
    "😡": "angry",
    "👎": "bad",
    "😞": "disappointed",
    "❤️": "love",
    "🔥": "hot",
    "😢": "sad",
}


def strip_markup(text):
    text = unicodedata.normalize("NFKC", unescape(text)).lower().replace("’", "'")
    text = re.sub(r"(?s)<(script|style)\b[^>]*>.*?</\1>|<[^>]*>", " ", text)
    return re.sub(r"https?://\S+|www\.\S+|\S+@\S+\.\S+", " ", text)


def expand(text):
    for a, b in [
        ("can't", "cannot"),
        ("won't", "will not"),
        ("n't", " not"),
        ("'ve", " have"),
        ("'re", " are"),
        ("'s", " is"),
        ("'m", " am"),
    ]:
        text = text.replace(a, b)
    for symbol, word in EMOJI.items():
        text = text.replace(symbol, f" {word} ")
    return text


def clean(text):
    """Keep negation and contractions. Non-English scripts stay visible as OOV."""
    if not isinstance(text, str):
        return ""
    text = expand(strip_markup(text))
    text = re.sub(r"([a-z])\1{2,}", r"\1\1", text)
    return re.sub(r"[\W_]+", " ", text).strip()


def load(path=DATA):
    df = pd.read_csv(path)
    required = {
        "review_id",
        "customer_id",
        "product_id",
        "product_name",
        "category",
        "brand",
        "review_title",
        "review_text",
        "actual_rating",
        "review_date",
        "verified_purchase",
        "helpful_votes",
        "template_id",
    }
    if not required <= set(df):
        raise ValueError("Missing review columns")
    audit = {"rows": len(df), "missing": int(df.isna().sum().sum())}
    df["review_title"] = df.review_title.fillna("")
    df["actual_rating"] = pd.to_numeric(df.actual_rating, errors="coerce")
    audit["invalid_ratings"] = int((~df.actual_rating.isin(range(1, 6))).sum())
    df = df.dropna(subset=list(required)).copy()
    df = df[df.actual_rating.isin(range(1, 6))].copy()
    df["original_review"] = df.review_text
    df["cleaned_review"] = df.review_text.apply(clean)
    df = df[df.cleaned_review.str.contains("[a-z]")].copy()
    audit["duplicates"] = int(df.cleaned_review.duplicated().sum())
    df = df.drop_duplicates("cleaned_review").drop_duplicates("review_id").copy()
    df["rating_encoded"] = df.actual_rating.astype(int) - 1
    derived = df.rating_encoded.map([0, 0, 1, 2, 2].__getitem__).map(LABELS.__getitem__)
    if "sentiment_label" not in df:
        df["sentiment_label"] = derived
    df = df[df.sentiment_label.isin(LABELS)].copy()
    df["sentiment_encoded"] = df.sentiment_label.map(LABELS.index)
    df["length"] = df.cleaned_review.str.split().str.len()
    df["split"] = df.template_id.apply(
        lambda i: "train" if i < 14 else "validation" if i < 17 else "test"
    )
    audit["removed"] = audit["rows"] - len(df)
    return df.reset_index(drop=True), audit
