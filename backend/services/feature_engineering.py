"""Convert each product to a row of numbers suitable for cosine similarity."""

from collections.abc import Sequence

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from backend.config import PRICE_BANDS, WEIGHTS


def unit_rows(matrix: np.ndarray) -> np.ndarray:
    """Scale each nonempty row to length 1. An empty row stays at zero."""
    lengths = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / np.where(lengths == 0, 1, lengths)


def one_hot(labels: pd.Series) -> np.ndarray:
    """One column per distinct label, with a 1 in the matching column."""
    return pd.get_dummies(labels, dtype=float).to_numpy()


def normalize_prices(prices: Sequence[float] | np.ndarray) -> np.ndarray:
    """Map the lowest price to 0 and the highest to 1."""
    values = np.array(prices, dtype=float)
    if not np.isfinite(values).all() or np.any(values < 0):
        raise ValueError("Prices must be finite and nonnegative.")
    span = np.ptp(values)
    if span == 0:
        return np.zeros_like(values)
    return (values - values.min()) / span


def price_features(prices: Sequence[float] | np.ndarray) -> np.ndarray:
    """Split a price across neighboring bands instead of using a hard cutoff."""
    positions = normalize_prices(prices) * (PRICE_BANDS - 1)
    # For example, position 2.3 belongs 70% to band 2 and 30% to band 3.
    distances = np.abs(positions[:, None] - np.arange(PRICE_BANDS))
    return np.maximum(1 - distances, 0)


def text_features(texts: Sequence[str] | pd.Series) -> np.ndarray:
    """Weight terms by frequency in this product and rarity across the catalog."""
    if not any(text.strip() for text in texts):
        return np.zeros((len(texts), 0))
    # Keep short model names and sizes such as 'S'. The sample fits in RAM.
    vectorizer = TfidfVectorizer(token_pattern=r"(?u)\b\w+\b")
    return vectorizer.fit_transform(texts).toarray()


def weighted_groups(
    products: pd.DataFrame, weights: dict[str, float] = WEIGHTS
) -> dict[str, np.ndarray]:
    """Prepare each block independently so vocabulary size cannot dominate."""
    if set(weights) != {"category", "brand", "price", "text"}:
        raise ValueError("Specify category, brand, price and text weights.")
    if min(weights.values()) < 0 or not np.isclose(sum(weights.values()), 1):
        raise ValueError("Feature weights must be nonnegative and sum to 1.")

    blocks = {
        "category": one_hot(products["category"]),
        "text": text_features(products["combined_text"]),
        "price": price_features(products["price"].to_numpy()),
        "brand": one_hot(products["brand"]),
    }
    # Each dot product multiplies two rows: sqrt(weight)² gives exactly weight.
    return {
        name: unit_rows(block) * np.sqrt(weights[name])
        for name, block in blocks.items()
    }


def build_features(
    products: pd.DataFrame, weights: dict[str, float] = WEIGHTS
) -> np.ndarray:
    """Build the standalone matrix for experiments without starting the API."""
    groups = weighted_groups(products, weights)
    return np.concatenate(list(groups.values()), axis=1)
