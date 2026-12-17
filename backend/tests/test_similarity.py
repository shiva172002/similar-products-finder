"""Numerical checks for individual feature groups and the full ranking."""

from math import log, sqrt

import numpy as np
import pandas as pd
import pytest

from backend.config import DEMO_IDS, PRICE_BANDS, WEIGHTS
from backend.services.feature_engineering import (
    build_features,
    normalize_prices,
    one_hot,
    price_features,
    text_features,
)
from backend.services.preprocessing import preprocess_products
from backend.services.similarity_engine import SimilarityEngine, cosine_similarity


def test_one_hot() -> None:
    features = one_hot(pd.Series(["Shoes", "Laptops", "Shoes"]))
    assert features.shape == (3, 2)
    assert np.isin(features, [0, 1]).all()
    np.testing.assert_array_equal(features.sum(axis=1), [1, 1, 1])
    assert np.array_equal(features[0], features[2])
    assert np.dot(features[0], features[1]) == 0


def test_min_max_and_overlapping_bands() -> None:
    prices = np.array([100, 125, 130, 200], dtype=float)
    np.testing.assert_allclose(normalize_prices(prices), [0, 0.25, 0.30, 1])
    bands = price_features(prices)
    assert bands.shape == (4, PRICE_BANDS)
    assert np.count_nonzero(bands[1]) == 2
    assert cosine_similarity(bands[1], bands[2]) > cosine_similarity(bands[1], bands[3])


def test_equal_prices() -> None:
    prices = np.array([999, 999], dtype=float)
    assert np.isfinite(normalize_prices(prices)).all()
    a, b = price_features(prices)
    assert cosine_similarity(a, b) == pytest.approx(1)


def test_tfidf() -> None:
    a, b = text_features(pd.Series(["blue phone", "phone"]))
    # Both mention "phone", so its IDF is 1. "blue" appears just once.
    rare_word_idf = 1 + log(3 / 2)
    assert len(a) == 2
    assert cosine_similarity(a, b) == pytest.approx(1 / sqrt(1 + rare_word_idf**2))


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        ([2, 3], [2, 3], 1),
        ([1, 0], [0, 4], 0),
        ([0, 0], [1, 2], 0),
        ([2, 1], [0, 0], 0),
        ([0, 0], [0, 0], 0),
        ([3, 4], [2, 0], 0.6),
    ],
)
def test_cosine_similarity(left: list[int], right: list[int], expected: float) -> None:
    assert cosine_similarity(np.array(left), np.array(right)) == pytest.approx(expected)


def test_feature_matrix(products: pd.DataFrame, engine: SimilarityEngine) -> None:
    words = set(" ".join(products.combined_text).split())
    labels = products.category.nunique() + products.brand.nunique()
    width = labels + PRICE_BANDS + len(words)
    assert engine.features.shape == (len(products), width)
    assert np.isfinite(engine.features).all()
    np.testing.assert_allclose(np.linalg.norm(engine.features, axis=1), 1)


def test_independent_weighted_breakdown() -> None:
    # Two equally priced products in the same category but from different brands.
    frame = pd.DataFrame(
        {
            "product_id": [1, 2],
            "product_name": ["Blue phone", "Phone"],
            "brand": ["North", "South"],
            "category": ["Electronics", "Electronics"],
            "price": [100, 100],
        }
    )
    products = preprocess_products(frame)
    result = SimilarityEngine(products).compare(1, 2)
    text_cosine = 1 / sqrt(1 + (1 + log(3 / 2)) ** 2)
    expected = {
        "category": 100 * WEIGHTS["category"],
        "brand": 0,
        "price": 100 * WEIGHTS["price"],
        "text": 100 * WEIGHTS["text"] * text_cosine,
    }
    assert result.model_dump()["contributions"] == pytest.approx(expected)
    assert result.similarity_score == pytest.approx(sum(expected.values()) / 100)

    # Changing the model settings actually changes the ranking inputs.
    only_brand = {"category": 0, "brand": 1, "price": 0, "text": 0}
    a, b = build_features(products, only_brand)
    assert np.dot(a, b) == 0


def test_empty_vocabulary_with_text_only_weights() -> None:
    # A punctuation-only title can become empty during text cleaning.
    products = preprocess_products(
        pd.DataFrame(
            {
                "product_id": [1, 2],
                "product_name": ["!!!", "???"],
                "brand": ["North", "North"],
                "category": ["Electronics", "Electronics"],
                "price": [100, 100],
            }
        )
    )
    only_text = {"category": 0, "brand": 0, "price": 0, "text": 1}
    engine = SimilarityEngine(products, only_text)
    assert engine.recommend(1).recommendations[0].similarity_score == 0
    assert sum(engine.compare(1, 2).contributions.model_dump().values()) == 0


@pytest.mark.parametrize("source", DEMO_IDS)
def test_ranking_against_all_products(
    source: int, products: pd.DataFrame, engine: SimilarityEngine
) -> None:
    # Independent reference: normalize every row, then compute distances one by
    # one. For unit vectors, squared distance = 2 - 2 * cosine similarity.
    vectors = engine.features / np.linalg.norm(engine.features, axis=1, keepdims=True)
    selected = vectors[products.product_id.tolist().index(source)]
    expected = {}
    for product_id, vector in zip(products.product_id, vectors):
        if product_id != source:
            expected[product_id] = 1 - np.sum((selected - vector) ** 2) / 2
    # Treat tiny rounding errors in otherwise identical scores as a tie.
    order = sorted(expected, key=lambda item: (-round(expected[item], 14), item))

    for count in [3, 5, 10, 15, 20]:
        matches = engine.recommend(source, count).recommendations
        assert [item.product_id for item in matches] == order[:count]
        for item in matches:
            assert 0 <= item.similarity_score <= 1
            assert item.similarity_score == pytest.approx(expected[item.product_id])
            assert item.similarity_percentage == round(item.similarity_score * 100, 2)


def test_exact_ties_and_small_catalog(products: pd.DataFrame) -> None:
    # Clone a row so all scores tie. The lower ID must win regardless of CSV order.
    copies = products.iloc[[0, 0, 0]].reset_index(drop=True)
    copies["product_id"] = [17, 42, 5]
    matches = SimilarityEngine(copies).recommend(17, 5).recommendations
    assert [item.product_id for item in matches] == [5, 42]


def test_unknown_product(engine: SimilarityEngine) -> None:
    with pytest.raises(KeyError):
        engine.recommend(999999)
