"""Calculate net purchase behaviour and descriptive scores separately from K-Means."""

from datetime import date

import numpy as np
import pandas as pd


def percentile_scores(values: pd.Series, *, lower_is_better: bool = False) -> pd.Series:
    """Map the midpoint of each tied rank group to one of five equal bands."""
    if values.empty:
        return pd.Series(index=values.index, dtype="Int64")
    ranks = values.rank(method="average", ascending=not lower_is_better)
    # A group with identical values lies at the 50th percentile and gets 3.
    percentiles = (ranks - 0.5) / len(values)
    return (1 + np.floor(5 * percentiles)).astype("Int64")


def score_rfm(buyers: pd.DataFrame) -> pd.DataFrame:
    """Score only shoppers who made qualifying purchases."""
    scored = buyers.copy()
    fields = ["recency", "frequency", "monetary"]
    for field in fields:
        scored[f"{field}_score"] = percentile_scores(
            buyers[field], lower_is_better=field == "recency"
        )
    r, f, m = [scored[f"{field}_score"] for field in fields]
    scored["rfm_code"] = r.astype("string") + f.astype("string") + m.astype("string")
    scored["total_score"] = r + f + m
    return scored


def calculate_rfm(
    customers: pd.DataFrame, transactions: pd.DataFrame, reference_date: date
) -> pd.DataFrame:
    """Build one row per account with missing RFM for non-buyers."""
    reference = pd.Timestamp(reference_date)
    purchases = transactions[transactions["qualifying"]].copy()
    # Sum integer paise, then convert back to rupees for display. Multiple
    # product lines add revenue, but their shared order ID counts only once.
    purchases["net_paise"] = (purchases["net_amount"] * 100).round().astype("int64")
    buyers = (
        purchases.groupby("customer_id")
        .agg(
            last_purchase_date=("order_date", "max"),
            first_purchase_date=("order_date", "min"),
            frequency=("order_id", "nunique"),
            monetary=("net_paise", "sum"),
        )
        .reset_index()
    )
    buyers["recency"] = (reference - buyers["last_purchase_date"]).dt.days
    buyers["monetary"] = buyers["monetary"] / 100
    buyers["average_order_value"] = (buyers["monetary"] / buyers["frequency"]).round(2)

    # The account and all-order count remain meaningful without any purchases.
    # Use a left join so these accounts stay visible without invented RFM values.
    profiles = customers.merge(score_rfm(buyers), on="customer_id", how="left")
    counts = transactions.groupby("customer_id")["order_id"].nunique()
    profiles["total_orders"] = profiles["customer_id"].map(counts).fillna(0).astype(int)
    profiles["customer_tenure"] = (reference - profiles["registration_date"]).dt.days
    return profiles.astype({"recency": "Int64", "frequency": "Int64"})
