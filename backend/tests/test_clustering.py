"""Numerical and business checks for segmentation, independent of the API."""

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import silhouette_score

from backend.config import (
    ANALYSIS_START,
    CUSTOMERS_PATH,
    REFERENCE_DATE,
    TRANSACTIONS_PATH,
)
from backend.services.clustering_engine import (
    ClusteringResult,
    elbow_point,
    fit_clusters,
    select_k,
)
from backend.services.customer_data_loader import load_customer_data
from backend.services.feature_scaling import FEATURES, RFMScaler, rfm_matrix
from backend.services.rfm_analysis import calculate_rfm
from backend.services.segment_labeling import cluster_profiles, describe_behavior


@pytest.fixture(scope="module")
def rfm(products: pd.DataFrame) -> pd.DataFrame:
    customers, orders = load_customer_data(
        CUSTOMERS_PATH, TRANSACTIONS_PATH, products, REFERENCE_DATE, ANALYSIS_START
    )
    return calculate_rfm(customers, orders, REFERENCE_DATE)


@pytest.fixture(scope="module")
def fitted(rfm: pd.DataFrame) -> ClusteringResult:
    return fit_clusters(rfm)


def test_scaling_and_reuse() -> None:
    # Each logged column doubles the previous step in original (x + 1) units.
    raw = np.array([[0, 1, 3], [1, 3, 7], [3, 7, 15]], dtype=float)
    scaler = RFMScaler.fit(raw)
    scaled = scaler.transform(raw)
    assert scaled.shape == (3, 3)
    assert np.isfinite(scaled).all()
    np.testing.assert_allclose(scaled.mean(axis=0), 0, atol=1e-12)
    np.testing.assert_allclose(scaled.std(axis=0), 1)
    np.testing.assert_allclose(scaler.inverse_transform(scaled), raw, atol=1e-12)
    np.testing.assert_allclose(scaler.transform(raw[:1]), -np.sqrt(1.5))


def test_constant_columns_are_zero() -> None:
    raw = np.tile([12.0, 1, 4999.95], (1200, 1))
    raw[:, 0] = np.arange(len(raw))
    scaler = RFMScaler.fit(raw)
    assert np.all(scaler.scales > 0)
    np.testing.assert_array_equal(scaler.transform(raw)[:, 1:], 0)


@pytest.mark.parametrize("bad", [-1, np.nan, np.inf, -np.inf])
def test_scaling_rejects_invalid_input(bad: float) -> None:
    with pytest.raises(ValueError):
        RFMScaler.fit(np.array([[5, 1, bad]]))


def small_cohort(values: list[tuple[int, int, int]]) -> pd.DataFrame:
    buyers = pd.DataFrame(values, columns=FEATURES)
    buyers["customer_id"] = [f"CUST{i:04d}" for i in range(len(values))]
    return buyers


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [(5, 3, 20)],
        [(1, 2, 3), (2, 1, 5), (3, 1, 2)],
        [(1, 1, 500)] * 10,
        [(1, 1, 500)] * 10 + [(5, 2, 900)],  # A singleton is too small.
    ],
)
def test_insufficient_data(rows: list[tuple[int, int, int]]) -> None:
    fit = fit_clusters(small_cohort(rows))
    assert fit.metrics["selected_k"] == 0
    assert fit.metrics["silhouette_score"] is None
    assert fit.metrics["selection_reason"]
    assert not fit.profiles and not fit.assignments


def test_only_two_distinct_profiles() -> None:
    buyers = small_cohort([(2, 10, 30000), (120, 1, 3000)] * 6)
    result = fit_clusters(buyers)
    assert result.metrics["selected_k"] == 2
    assert result.metrics["cluster_sizes"] == [6, 6]
    assert result.metrics["silhouette_score"] == pytest.approx(1.0)
    assert len(result.metrics["elbow_results"]) == 1


def test_elbow_and_business_target_are_conditional() -> None:
    scores = [
        {"k": k, "inertia": inertia, "silhouette_score": score, "min_cluster_size": 10}
        for k, inertia, score in [
            (2, 100, 0.4),
            (3, 80, 0.5),
            (4, 60, 0.54),
            (5, 40, 0.56),
            (6, 37, 0.55),
            (7, 35, 0.53),
            (8, 34, 0.49),
        ]
    ]
    elbow = elbow_point(scores)
    assert elbow == 5
    assert select_k(scores, 3, elbow)[0] == 6
    scores[4]["min_cluster_size"] = 1
    assert select_k(scores, 3, elbow)[0] == 5
    scores[0]["silhouette_score"] = 0.9
    assert select_k(scores, 3, elbow)[0] == 2


def test_cannot_infer_new_from_recency_alone() -> None:
    recent = small_cohort([(1, 1, 1000)] * 4)
    recent["last_purchase_date"] = recent["first_purchase_date"] = "2026-11-01"
    recent["customer_tenure"] = 15
    assert describe_behavior(recent, recent)[0] == "new"
    recent["customer_tenure"] = 180
    assert describe_behavior(recent, recent)[0] == "occasional"


def test_reproducible_even_if_scores_and_row_order_change(
    rfm: pd.DataFrame, fitted: ClusteringResult
) -> None:
    other = rfm.sample(frac=1, random_state=7).assign(
        recency_score=5,
        frequency_score=1,
        monetary_score=2,
        total_score=8,
        rfm_code="512",
    )
    repeated = fit_clusters(other)
    assert repeated.assignments == fitted.assignments
    assert repeated.metrics["inertia"] == pytest.approx(fitted.metrics["inertia"])
    assert len(fitted.assignments) == rfm.frequency.count()
    assert set(fitted.assignments).isdisjoint(rfm[rfm.frequency.isna()].customer_id)


def test_real_centroids_scores_and_representatives(
    rfm: pd.DataFrame, fitted: ClusteringResult
) -> None:
    buyers = rfm.dropna(subset=list(FEATURES)).sort_values("customer_id")
    matrix = rfm_matrix(buyers)
    assert matrix.shape == (len(buyers), 3)
    assert fitted.model is not None and fitted.scaler is not None
    scaled = fitted.scaler.transform(matrix)
    labels = buyers.customer_id.map(fitted.assignments).to_numpy()
    centers = fitted.model.cluster_centers_
    # Independently check the nearest center, inertia and all profile averages.
    squared = ((scaled[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
    np.testing.assert_array_equal(labels, squared.argmin(axis=1))
    assert squared.min(axis=1).sum() == pytest.approx(fitted.metrics["inertia"])
    assert fitted.metrics["silhouette_score"] == pytest.approx(
        silhouette_score(scaled, labels)
    )
    assert [row["k"] for row in fitted.metrics["elbow_results"]] == list(range(2, 11))
    for profile in fitted.profiles:
        index = profile["cluster_id"]
        members = labels == index
        assert members.sum() == profile["customer_count"]
        np.testing.assert_allclose(centers[index], scaled[members].mean(axis=0))
        np.testing.assert_allclose(
            profile["raw_centroid"], np.expm1(np.log1p(matrix[members]).mean(axis=0))
        )
        means = [profile[f"average_{field}"] for field in FEATURES]
        np.testing.assert_allclose(means, matrix[members].mean(axis=0))
        nearest = buyers.loc[members].iloc[np.argmin(squared[members, index])]
        assert nearest.customer_id == profile["representative_id"]
    assert sum(p["total_revenue"] for p in fitted.profiles) == pytest.approx(
        buyers.monetary.sum()
    )
    for field in ("customer_percentage", "revenue_percentage"):
        assert sum(p[field] for p in fitted.profiles) == pytest.approx(100)


def test_business_names_follow_profiles_when_cluster_ids_change(
    rfm: pd.DataFrame, fitted: ClusteringResult
) -> None:
    buyers = rfm.dropna(subset=list(FEATURES)).sort_values("customer_id")
    assert fitted.model is not None and fitted.scaler is not None
    # Reverse the numeric cluster IDs without changing anyone's buying history.
    old = fitted.model.labels_
    new = len(fitted.profiles) - 1 - old
    profiles = cluster_profiles(
        buyers,
        new,
        fitted.scaler.transform(rfm_matrix(buyers)),
        fitted.model.cluster_centers_[::-1],
        fitted.scaler,
    )
    assert [p["segment"] for p in profiles] == [
        p["segment"] for p in reversed(fitted.profiles)
    ]
    by_name = {p["segment_id"]: p for p in profiles}
    assert (
        by_name["high-value"]["average_monetary"] > by_name["loyal"]["average_monetary"]
    )
    assert (
        by_name["at-risk"]["average_frequency"]
        > by_name["inactive"]["average_frequency"]
    )
    assert (
        by_name["new"]["average_frequency"]
        < by_name["potential-loyal"]["average_frequency"]
    )
