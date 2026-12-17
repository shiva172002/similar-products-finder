"""Rank products using manual NumPy cosine similarity and explain the result."""

import numpy as np
import pandas as pd

from backend.config import WEIGHTS
from backend.schemas import (
    Contributions,
    Product,
    ProductComparison,
    Recommendation,
    SimilarProducts,
)
from backend.services.feature_engineering import weighted_groups


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float | np.ndarray:
    """Compare one vector (or a whole matrix of rows) to a selected vector."""
    numerators = np.dot(a, b)
    denominators = np.linalg.norm(a, axis=-1) * np.linalg.norm(b)
    # np.divide leaves zeros in the output wherever a length is zero.
    scores = np.divide(
        numerators,
        denominators,
        out=np.zeros_like(numerators, dtype=float),
        where=denominators != 0,
    )
    # Floating-point arithmetic can put identical rows just above one.
    scores = np.clip(scores, -1, 1)
    return float(scores) if scores.ndim == 0 else scores


def to_product(row: dict) -> Product:
    """Convert the CSV's compact list fields into structured JSON data."""
    tags = [tag.strip() for tag in row["tags"].split("|") if tag.strip()]
    specs = {}
    for field in row["specifications"].split("|"):
        key, _, value = field.partition(":")
        if key.strip() and value.strip():
            specs[key.strip()] = value.strip()
    return Product.model_validate({**row, "tags": tags, "specifications": specs})


def common_tags(a: Product, b: Product) -> list[str]:
    """Match complete tags, keeping the spelling and order from product A."""
    other = {tag.casefold() for tag in b.tags}
    return [tag for tag in a.tags if tag.casefold() in other]


def match_reasons(a: Product, b: Product, parts: Contributions) -> list[str]:
    """Only mention matches supported by actual, nonzero feature contributions."""
    reasons = []
    if parts.category:
        reasons.append(f"Same category ({a.category})")
    if parts.brand:
        reasons.append(f"Same brand ({a.brand})")
    if parts.price:
        if abs(a.price - b.price) <= 0.15 * max(a.price, b.price):
            reasons.append("Similar price range")
        else:
            reasons.append("Overlapping price bands")
    if parts.text:
        tags = common_tags(a, b)
        if tags:
            reasons.append(f"Shared tags ({', '.join(tags[:3])})")
        for key, value in a.specifications.items():
            if b.specifications.get(key) == value:
                reasons.append(f"Matching {key} ({value})")
                break
        if not reasons:
            reasons.append("Shared words in the product information")
    return reasons or ["No overlap in the weighted features"]


class ProductNotFound(KeyError):
    """The requested ID was not present in the loaded catalog."""


class SimilarityEngine:
    """Build the feature matrix once and reuse it across HTTP requests."""

    def __init__(
        self, products: pd.DataFrame, weights: dict[str, float] = WEIGHTS
    ) -> None:
        self.products = products.reset_index(drop=True)
        self.ids = self.products["product_id"].to_numpy()
        self._index = {int(key): i for i, key in enumerate(self.ids)}
        self._items = [to_product(row) for row in self.products.to_dict("records")]

        # Keep each weighted group for the side-by-side score breakdown.
        self.groups = weighted_groups(self.products, weights)
        self.features = np.concatenate(list(self.groups.values()), axis=1)
        self._lengths = np.linalg.norm(self.features, axis=1)

    def _position(self, product_id: int) -> int:
        """Look up an ID without relying on CSV order or consecutive IDs."""
        if product_id not in self._index:
            raise ProductNotFound(product_id)
        return self._index[product_id]

    def get_product(self, product_id: int) -> Product:
        return self._items[self._position(product_id)]

    def _contributions(self, i: int, j: int) -> Contributions:
        """Use the *whole-row* denominator for every group, in percentage points."""
        denominator = self._lengths[i] * self._lengths[j]
        parts = {}
        for name, block in self.groups.items():
            numerator = np.dot(block[i], block[j])
            parts[name] = 100 * numerator / denominator if denominator else 0.0
        return Contributions(**parts)

    def recommend(self, product_id: int, top_n: int = 5) -> SimilarProducts:
        """Return the closest other products, breaking equal scores by ID."""
        if not 1 <= top_n <= 20:
            raise ValueError("Choose between 1 and 20 recommendations.")
        i = self._position(product_id)
        source = self._items[i]
        scores = cosine_similarity(self.features, self.features[i])
        # lexsort uses the LAST key first. Ignore tiny rounding errors in ties.
        order = np.lexsort((self.ids, -scores.round(14)))
        matches = []
        for j in order[order != i][:top_n]:
            item = self._items[j]
            score = float(scores[j])
            matches.append(
                Recommendation(
                    **item.model_dump(),
                    similarity_score=score,
                    similarity_percentage=round(100 * score, 2),
                    reasons=match_reasons(source, item, self._contributions(i, j)),
                    price_difference=round(item.price - source.price, 2),
                )
            )
        return SimilarProducts(selected_product=source, recommendations=matches)

    def compare(self, product_id: int, other_product_id: int) -> ProductComparison:
        """Report the same score as the ranking, with one part per feature group."""
        i, j = self._position(product_id), self._position(other_product_id)
        a, b = self._items[i], self._items[j]
        score = cosine_similarity(self.features[i], self.features[j])
        return ProductComparison(
            product_a=a,
            product_b=b,
            similarity_score=score,
            similarity_percentage=round(100 * score, 2),
            contributions=self._contributions(i, j),
            price_difference=round(abs(a.price - b.price), 2),
            common_tags=common_tags(a, b),
        )
