"""Fit candidate K-Means models once, then retain the selected partition."""

from dataclasses import dataclass, field
from math import ceil

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from threadpoolctl import threadpool_limits

from backend.services.feature_scaling import FEATURES, RFMScaler, rfm_matrix
from backend.services.segment_labeling import cluster_profiles

RANDOM_STATE = 42
TARGET_K = 6
SILHOUETTE_TOLERANCE = 0.03


@dataclass
class ClusteringResult:
    """An empty partition lets the UI still show RFM for very small cohorts."""

    metrics: dict
    assignments: dict[str, int] = field(default_factory=dict)
    profiles: list[dict] = field(default_factory=list)
    samples: list[dict] = field(default_factory=list)
    scaler: RFMScaler | None = None
    model: KMeans | None = None


def elbow_point(results: list[dict]) -> int | None:
    """Locate the largest bend below the line joining the curve's endpoints."""
    if len(results) < 3:
        return None
    ks = np.array([row["k"] for row in results])
    inertia = np.array([row["inertia"] for row in results])
    drop = inertia[0] - inertia[-1]
    if drop <= 0:
        return None
    # Normalize the axes. The difference is how much faster inertia fell
    # than it would have fallen along the straight start-to-end line.
    bend = (inertia[0] - inertia) / drop - (ks - ks[0]) / np.ptp(ks)
    return int(ks[np.argmax(bend)]) if bend.max() > 1e-8 else None


def select_k(
    results: list[dict], minimum_size: int, elbow: int | None
) -> tuple[int, str]:
    """Prefer six interpretable groups only when the data supports the target."""
    eligible = [
        row
        for row in results
        if row["min_cluster_size"] >= minimum_size and row["silhouette_score"] > 0
    ]
    if not eligible:
        return 0, "No separated partition met the minimum group size."
    best = max(row["silhouette_score"] for row in eligible)
    shortlist = [
        row
        for row in eligible
        if best - row["silhouette_score"] <= SILHOUETTE_TOLERANCE
    ]
    if elbow is None:
        winner = max(eligible, key=lambda row: row["silhouette_score"])
        reason = "Best eligible silhouette score. No clear elbow was available."
        return winner["k"], reason

    if abs(TARGET_K - elbow) <= 1 and any(row["k"] == TARGET_K for row in shortlist):
        return TARGET_K, (
            f"The target of {TARGET_K} groups is close to the elbow at K = {elbow}. "
            f"Its silhouette score is within {SILHOUETTE_TOLERANCE} of the best "
            f"eligible result and each group has at least {minimum_size} buyers."
        )
    winner = min(
        shortlist,
        key=lambda row: (abs(row["k"] - elbow), -row["silhouette_score"], row["k"]),
    )
    return winner["k"], (
        f"Closest to the elbow at {elbow} among candidates within "
        f"{SILHOUETTE_TOLERANCE} of the best eligible silhouette score."
    )


def evaluate_candidates(matrix: np.ndarray) -> tuple[dict[int, KMeans], list[dict]]:
    """Evaluate K=2..10 where distinct rows and silhouette constraints allow."""
    max_k = min(10, len(matrix) - 1, len(np.unique(matrix, axis=0)))
    models, results = {}, []
    for k in range(2, max_k + 1):
        model = KMeans(n_clusters=k, random_state=RANDOM_STATE, n_init=20, max_iter=300)
        model.fit(matrix)
        counts = np.bincount(model.labels_, minlength=k)
        if not counts.all():
            continue
        models[k] = model
        results.append(
            {
                "k": k,
                "inertia": float(model.inertia_),
                "silhouette_score": float(silhouette_score(matrix, model.labels_)),
                "min_cluster_size": int(counts.min()),
            }
        )
    return models, results


def fit_clusters(rfm: pd.DataFrame) -> ClusteringResult:
    """Fit on numerical RFM only. Scores and customer identities are not features."""
    buyers = rfm.dropna(subset=list(FEATURES)).sort_values("customer_id")
    if not buyers.customer_id.is_unique:
        raise ValueError("Expected one RFM row per customer.")
    # A one-person cluster is not enough for a marketing group. For larger
    # cohorts require at least 2% of paying customers in each cluster.
    minimum = max(2, ceil(len(buyers) * 0.02))
    metrics = {
        "selected_k": 0,
        "silhouette_score": None,
        "inertia": None,
        "cluster_sizes": [],
        "elbow_results": [],
        "elbow_k": None,
        "minimum_cluster_size": minimum,
        "scaling": {"means": [], "scales": []},
        "selection_reason": "No qualifying purchases in the analysis window.",
    }
    result = ClusteringResult(metrics)
    if buyers.empty:
        return result

    raw = rfm_matrix(buyers)
    result.scaler = RFMScaler.fit(raw)
    scaled = result.scaler.transform(raw)
    metrics["scaling"] = {
        "means": result.scaler.means.tolist(),
        "scales": result.scaler.scales.tolist(),
    }
    result.samples = [
        {"customer_id": str(key), "raw": raw[i].tolist(), "scaled": scaled[i].tolist()}
        for i, key in enumerate(buyers.customer_id.head(5))
    ]
    if len(buyers) < 2 * minimum or len(np.unique(scaled, axis=0)) < 2:
        metrics["selection_reason"] = (
            "Too few buyers or distinct RFM profiles for two groups."
        )
        return result

    # On laptops, launching many native threads for a three-column matrix
    # can be slower than using one. Restore the previous limit after fitting.
    with threadpool_limits(limits=1):
        models, results = evaluate_candidates(scaled)
        elbow = elbow_point(results)
        k, reason = select_k(results, minimum, elbow)
        metrics.update(elbow_results=results, elbow_k=elbow, selection_reason=reason)
        if k == 0:
            return result
        result.model = models[k]
        labels = result.model.predict(scaled)

    winner = next(row for row in results if row["k"] == k)
    metrics.update(
        selected_k=k,
        silhouette_score=winner["silhouette_score"],
        inertia=winner["inertia"],
        cluster_sizes=np.bincount(labels, minlength=k).tolist(),
    )
    result.assignments = dict(zip(buyers.customer_id, labels.tolist()))
    result.profiles = cluster_profiles(
        buyers, labels, scaled, result.model.cluster_centers_, result.scaler
    )
    return result
