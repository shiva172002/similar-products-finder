"""Compute as-of behaviour before looking at any future orders."""

import pandas as pd

from backend.churn_config import HORIZON
from backend.config import (
    ANALYSIS_START,
    CUSTOMERS_PATH,
    DATA_PATH,
    REFERENCE_DATE,
    TRANSACTIONS_PATH,
)
from backend.services.customer_data_loader import load_customer_data
from backend.services.data_loader import load_products
from backend.services.rfm_analysis import calculate_rfm


def prepare():
    products = load_products(DATA_PATH)
    people, lines = load_customer_data(
        CUSTOMERS_PATH, TRANSACTIONS_PATH, products, REFERENCE_DATE, ANALYSIS_START
    )
    return people, lines, products


def change(current, previous):
    # No percentage exists for growth from zero. Preserve that distinction for display.
    return (current - previous).div(previous.where(previous > 0)) * 100


def features(people, lines, products, reference):
    ref = pd.Timestamp(reference)
    history = lines.loc[
        lines.order_date.between(ref - pd.Timedelta(days=179), ref)
    ].copy()
    buyers = people.loc[
        people.registration_date <= ref, ["customer_id", "registration_date"]
    ]
    f = calculate_rfm(buyers, history, ref).set_index("customer_id")
    f = f.loc[f.recency < 60].copy()
    if f.empty:
        return f
    history["cancel"] = history.order_status.eq("Cancelled")
    history["gross"] = history.unit_price * history.quantity
    attempts = (
        history.groupby(["customer_id", "order_id"])
        .agg(cancelled=("cancel", "all"), refund=("refund_amount", "sum"))
        .reset_index()
    )
    attempts["credited"] = attempts.refund.gt(0)
    summary = attempts.groupby("customer_id")
    f["cancelled_order_ratio"] = summary.cancelled.mean()
    f["refund_ratio"] = summary.credited.mean()
    f["total_refunded_amount"] = summary.refund.sum()

    items = history.loc[history.qualifying].copy()
    items["category"] = items.product_id.map(products.set_index("product_id").category)
    basket = items.groupby("customer_id")
    f["unique_products_purchased"] = basket.product_id.nunique()
    f["unique_categories_purchased"] = basket.category.nunique()
    f["repeat_product_purchase_rate"] = 1 - f.unique_products_purchased / basket.size()
    orders = (
        items.groupby(["customer_id", "order_id", "order_date"], as_index=False)[
            ["net_amount", "discount_amount", "gross"]
        ]
        .sum()
        .sort_values(["order_date", "order_id"])
    )
    orders["age"] = (ref - orders.order_date).dt.days
    orders["month"] = orders.order_date.dt.to_period("M")
    orders["discounted"] = orders.discount_amount.gt(0)
    orders["discount_pct"] = orders.discount_amount / orders.gross * 100
    group = orders.groupby("customer_id")
    orders["gap"] = group.order_date.diff().dt.days
    f["days_since_previous_order"] = (
        orders[group.cumcount(ascending=False) == 1].set_index("customer_id").age
    )
    f["days_since_first_order"] = group.age.max()
    f["days_since_last_order"] = f.recency.astype(int)
    f["customer_tenure_days"] = f.customer_tenure
    f["total_orders"] = f.frequency.astype(int)
    f["average_order_value"] = f.monetary / f.total_orders
    f["total_spend"] = f.monetary
    f["average_orders_per_month"] = f.total_orders / 6
    f["average_monthly_spending"] = f.monetary / 6
    f["repeat_purchase_count"] = f.total_orders - 1
    f["active_purchase_months"] = group.month.nunique()
    f["average_days_between_orders"] = group.gap.mean().fillna(0)
    f["maximum_order_gap"] = group.gap.max()
    f["minimum_order_gap"] = group.gap.min()
    f["purchase_gap_variation"] = group.gap.std(ddof=0)
    f["maximum_order_value"] = group.net_amount.max()
    f["minimum_order_value"] = group.net_amount.min()
    f["total_discount_received"] = group.discount_amount.sum()
    f["average_discount_percentage"] = group.discount_pct.mean()
    f["discounted_order_ratio"] = group.discounted.mean()
    for days in (7, 30, 60, 90, 180):
        recent = orders[orders.age < days].groupby("customer_id")
        f[f"orders_last_{days}_days"] = recent.size().reindex(f.index, fill_value=0)
        f[f"spend_last_{days}_days"] = (
            recent.net_amount.sum().reindex(f.index, fill_value=0).round(2)
        )
    n, s = f.orders_last_30_days, f.spend_last_30_days
    old_n, old_s = f.orders_last_60_days - n, (f.spend_last_60_days - s).round(2)
    f["no_prior_month"] = old_n.eq(0)
    f["purchase_frequency_change"] = change(n, old_n)
    f["spending_change_percentage"] = change(s, old_s).fillna(0)
    f["order_value_change_percentage"] = change(
        s / n.where(n > 0), old_s / old_n.where(old_n > 0)
    )
    prior_age = orders[orders.age >= 30].groupby("customer_id").age.min() - 30
    f["inactivity_change_days"] = f.recency - prior_age
    return f.drop(
        columns=[
            "registration_date",
            "first_purchase_date",
            "last_purchase_date",
            "rfm_code",
        ]
    )


def labeled(people, lines, products, reference, end, horizon=HORIZON):
    ref = pd.Timestamp(reference)
    until = ref + pd.Timedelta(days=horizon)
    if until > pd.Timestamp(end):
        return pd.DataFrame()
    frame = features(people, lines, products, ref)
    future = lines.loc[
        lines.qualifying & (lines.order_date > ref) & (lines.order_date <= until)
    ]
    frame["churn"] = (~frame.index.isin(future.customer_id)).astype(int)
    frame["reference"] = ref
    return frame.reset_index()


def splits(horizon=HORIZON):
    if horizon not in (60, 90):
        raise ValueError("Choose a 60 or 90 day horizon")
    data = prepare()
    dates = pd.date_range(
        pd.Timestamp(ANALYSIS_START) + pd.Timedelta(days=179),
        pd.Timestamp(REFERENCE_DATE) - pd.Timedelta(days=horizon),
        freq="10D",
    )
    # Drop boundary snapshots whose outcomes would cross into the next split.
    purge = horizon // 10 - 1
    count = len(dates) - 2 * purge
    size = round(count * 0.15)
    cut = count - 2 * size
    for refs in [dates[:cut], dates[cut + purge : cut + purge + size], dates[-size:]]:
        if size < 1 or not len(refs):
            raise ValueError("Insufficient observable history")
        frame = pd.concat(
            [labeled(*data, d, REFERENCE_DATE, horizon) for d in refs],
            ignore_index=True,
        )
        if len(frame) < 100 or frame.churn.nunique() != 2:
            raise ValueError(
                "Each period needs at least 100 eligible snapshots and both outcomes"
            )
        yield frame


if __name__ == "__main__":
    for part in splits():
        print(
            part.reference.min(),
            part.reference.max(),
            len(part),
            part.churn.value_counts(),
        )
