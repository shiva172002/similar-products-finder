"""Clean catalog rows while keeping readable text for the product page."""

import logging
import re

import numpy as np
import pandas as pd

from backend.config import FALLBACK_IMAGE

logger = logging.getLogger(__name__)

REQUIRED = {"product_id", "price", "product_name", "category", "brand"}
TEXT_FIELDS = ["product_name", "description", "tags", "specifications"]
STOCK_LABELS = ("In stock", "Low stock", "Out of stock")


def clean_text(text: str) -> str:
    """Ignore punctuation and case when matching terms such as 'USB-C'."""
    return re.sub(r"[\W_]+", " ", text.lower()).strip()


def standardize_labels(labels: pd.Series) -> pd.Series:
    """Group case variants and keep the first spelling, preserving names like HP."""
    return labels.groupby(labels.str.casefold(), sort=False).transform("first")


def parse_prices(prices: pd.Series) -> pd.Series:
    """Allow numeric amounts and Indian rupee grouping such as ₹1,24,999."""
    amounts = prices.str.replace(r"^₹\s*", "", regex=True)
    valid = amounts.str.fullmatch(r"(?:\d+|\d{1,3}(?:,\d{2,3})*,\d{3})(?:\.\d+)?")
    amounts = amounts.where(valid).str.replace(",", "", regex=False)
    return pd.to_numeric(amounts, errors="coerce")


def valid_rows(frame: pd.DataFrame) -> pd.DataFrame:
    """Keep the first usable row per ID so every lookup has one answer."""
    ids = pd.to_numeric(frame["product_id"], errors="coerce")
    prices = parse_prices(frame["price"])
    # JavaScript receives these IDs as numbers, so keep exact, positive integers.
    valid_id = ids.between(1, 2**53 - 1) & frame["product_id"].str.fullmatch(
        r"\d+(?:\.0+)?"
    )
    valid_price = np.isfinite(prices) & (prices >= 0)
    has_labels = frame[["product_name", "category", "brand"]].ne("").all(axis=1)
    rows = frame.loc[valid_id & valid_price & has_labels].copy()
    rows["product_id"] = ids.loc[rows.index].astype("int64")
    rows["price"] = prices.loc[rows.index].astype(float)
    return rows.drop_duplicates("product_id").reset_index(drop=True)


def preprocess_products(frame: pd.DataFrame) -> pd.DataFrame:
    """Validate identifiers, standardize display fields and compose TF-IDF input."""
    missing = REQUIRED.difference(frame.columns)
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")

    # Use empty strings instead of treating missing text as the word 'nan'.
    rows = frame.reset_index(drop=True).copy()
    optional = (*TEXT_FIELDS[1:], "image_url", "rating", "stock_status")
    for column in optional:
        if column not in rows:
            rows[column] = ""
    for column in rows.columns:
        rows[column] = (
            rows[column]
            .astype("string")
            .fillna("")
            .str.strip()
            .str.replace(r"\s+", " ", regex=True)
        )

    rows = valid_rows(rows)
    if rows.empty:
        raise ValueError("The catalog contains no valid products.")
    if len(rows) != len(frame):
        logger.warning("Skipped %d invalid or duplicate rows", len(frame) - len(rows))

    for column in ("category", "brand"):
        rows[column] = standardize_labels(rows[column])

    ratings = pd.to_numeric(rows["rating"], errors="coerce")
    rows["rating"] = ratings.where(ratings.between(0, 5), 0).fillna(0).astype(float)
    stock = {label.lower(): label for label in STOCK_LABELS}
    rows["stock_status"] = rows["stock_status"].str.lower().map(stock).fillna("Unknown")
    images = rows["image_url"]
    rows["image_url"] = images.where(
        images.str.startswith(("/assets/", "https://")), FALLBACK_IMAGE
    )

    # Text is cleaned separately so customers still see the original punctuation.
    rows["combined_text"] = rows[TEXT_FIELDS].agg(" ".join, axis=1).map(clean_text)
    # Search also includes brand, category and model names without hyphens.
    # These extra search terms should not affect the recommendation vectors.
    labels = rows["brand"] + " " + rows["category"]
    models = rows["product_name"].str.replace("-", "", regex=False)
    search_terms = (labels + " " + models).map(clean_text)
    rows["search_text"] = search_terms + " " + rows["combined_text"]
    return rows
