"""Interpret a fitted cluster in original units. Labels never affect K-Means."""

import numpy as np
import pandas as pd

from backend.services.feature_scaling import FEATURES, RFMScaler


def rupees(amount: float) -> str:
    """Group positive net spending into lakhs and crores for display."""
    whole, fraction = f"{amount:.2f}".split(".")
    groups = [whole[-3:]]
    prefix = whole[:-3]
    while prefix:
        groups.insert(0, prefix[-2:])
        prefix = prefix[:-2]
    return "₹" + ",".join(groups) + ("." + fraction if fraction != "00" else "")


# Suggestions for a human analyst. This module never contacts a customer.
PLAYBOOK = {
    "high-value": (
        "High-Value Customers",
        [
            "Offer VIP rewards and early access.",
            "Suggest premium alternatives to recent purchases.",
        ],
    ),
    "loyal": (
        "Loyal Customers",
        [
            "Offer loyalty points on repeat purchases.",
            "Invite referrals with a reward.",
        ],
    ),
    "new": (
        "New Customers",
        ["Share a short welcome guide.", "Offer a second-purchase incentive."],
    ),
    "potential-loyal": (
        "Potential Loyal Customers",
        ["Suggest a relevant product bundle.", "Explain the benefits of membership."],
    ),
    "at-risk": (
        "At-Risk Customers",
        ["Ask what stopped repeat purchases.", "Test a tailored win-back offer."],
    ),
    "inactive": (
        "Inactive Customers",
        [
            "Consider a small reactivation offer.",
            "Review preferences before further outreach.",
        ],
    ),
    "lapsed": (
        "Lapsed Buyers",
        ["Review past purchases before planning any re-engagement."],
    ),
    "occasional": (
        "Occasional Buyers",
        ["Suggest products related to a past order.", "Monitor repeat purchases."],
    ),
}


def describe_behavior(group: pd.DataFrame, buyers: pd.DataFrame) -> tuple[str, str]:
    """Compare group means to buyer-wide percentiles and business time windows."""
    days, orders, spend = group[list(FEATURES)].mean()
    typical_orders = max(3, buyers.frequency.median())
    typical_spend = buyers.monetary.median()

    # Evaluate inactivity first so historically high spending cannot mask a lapse.
    if days >= 90:
        if orders >= typical_orders and spend >= typical_spend:
            return (
                "at-risk",
                "Previously frequent buyers have gone quiet for at least 90 days on average.",
            )
        if orders < typical_orders and spend <= typical_spend:
            return (
                "inactive",
                "Few purchases and limited spend accompany a long gap since the last order.",
            )
        return (
            "lapsed",
            "The average gap has reached 90 days, with mixed past purchasing patterns.",
        )

    # The first order can be much earlier than the most recent one. Check
    # both the buying history and registration age before calling a group new.
    if orders < 3:
        if {"first_purchase_date", "last_purchase_date", "customer_tenure"} <= set(
            group
        ):
            span = pd.to_datetime(group.last_purchase_date) - pd.to_datetime(
                group.first_purchase_date
            )
            purchase_age = (span.dt.days + group.recency).mean()
            tenure = group.customer_tenure.mean()
            if purchase_age <= 60 and tenure <= 90:
                return "new", (
                    f"First purchases were {purchase_age:.0f} days ago on average, "
                    f"with an average account age of {tenure:.0f} days."
                )
        return (
            "occasional",
            "Recent activity includes fewer than three orders per buyer on average.",
        )

    if (
        days <= 45
        and orders >= buyers.frequency.quantile(0.75)
        and spend >= buyers.monetary.quantile(0.75)
        and spend > typical_spend
    ):
        return (
            "high-value",
            "Average orders and spending reach the upper quartile, with recent activity.",
        )
    if orders >= typical_orders:
        return (
            "loyal",
            "Repeat orders meet or exceed the typical buyer's frequency, with recent activity.",
        )
    return (
        "potential-loyal",
        "Buyers have returned several times but order less often than the median buyer.",
    )


def cluster_profiles(
    buyers: pd.DataFrame,
    labels: np.ndarray,
    scaled: np.ndarray,
    centers: np.ndarray,
    scaler: RFMScaler,
) -> list[dict]:
    """Summarize fitted groups and pick the buyer closest to each center for demos."""
    profiles = []
    all_revenue = buyers.monetary.sum()
    raw_centers = scaler.inverse_transform(centers)
    for cluster_id, center in enumerate(centers):
        members = labels == cluster_id
        group = buyers.loc[members]
        days, orders, spend = group[list(FEATURES)].mean()
        revenue = round(float(group.monetary.sum()), 2)
        key, reason = describe_behavior(group, buyers)
        name, actions = PLAYBOOK[key]

        # Use the same distances as the model, in three standardized dimensions.
        distances = np.linalg.norm(scaled[members] - center, axis=1)
        representative = group.iloc[np.argmin(distances)]
        profiles.append(
            {
                "cluster_id": cluster_id,
                "segment_id": key,
                "segment": name,
                "customer_count": len(group),
                "average_recency": float(days),
                "average_frequency": float(orders),
                "average_monetary": float(spend),
                "total_revenue": revenue,
                "customer_percentage": 100 * len(group) / len(buyers),
                "revenue_percentage": float(100 * revenue / all_revenue)
                if all_revenue
                else 0.0,
                "centroid": center.tolist(),
                # Undoing log1p gives a geometric center, distinct from the means above.
                "raw_centroid": raw_centers[cluster_id].tolist(),
                "representative_id": str(representative.customer_id),
                "explanation": (
                    f"{reason} This group averages {days:.1f} days since purchase, "
                    f"{orders:.1f} orders and {rupees(spend)} in net spending."
                ),
                "marketing_recommendations": list(actions),
            }
        )

    # A different dataset might yield two groups with the same behavior.
    # Distinguish them by spending rank, independent of arbitrary cluster IDs.
    for key in PLAYBOOK:
        matches = [p for p in profiles if p["segment_id"] == key]
        matches.sort(
            key=lambda p: (
                -p["average_monetary"],
                -p["average_frequency"],
                p["average_recency"],
            )
        )
        for rank, profile in enumerate(matches[1:], start=2):
            profile["segment_id"] = f"{key}-{rank}"
            profile["segment"] += f" · spend rank {rank}"
    return profiles
