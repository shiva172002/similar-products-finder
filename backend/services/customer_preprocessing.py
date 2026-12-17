"""Validate synthetic CSV records before any purchase can affect an RFM score."""

import logging
from datetime import date

import numpy as np
import pandas as pd

logger = logging.getLogger("uvicorn.error")

CUSTOMER_COLUMNS = [
    "customer_id",
    "customer_name",
    "email",
    "city",
    "state",
    "registration_date",
]
MONEY_COLUMNS = ["unit_price", "discount_amount", "total_amount", "refund_amount"]
ORDER_COLUMNS = [
    "order_id",
    "customer_id",
    "product_id",
    "order_date",
    "quantity",
    *MONEY_COLUMNS,
    "order_status",
    "payment_method",
]
STATUSES = {
    "completed": "Completed",
    "cancelled": "Cancelled",
    "canceled": "Cancelled",
    "refunded": "Refunded",
    "fully refunded": "Refunded",
    "partially refunded": "Partially Refunded",
}


def clean_fields(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Validate the file layout and remove extra spaces, keeping blank cells blank."""
    missing = set(columns).difference(frame.columns)
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")
    result = frame[columns].astype("string").fillna("")
    for column in columns:
        result[column] = result[column].str.strip()
    return result.drop_duplicates().reset_index(drop=True)


def clean_customers(frame: pd.DataFrame, reference_date: date) -> pd.DataFrame:
    """Reject non-demo addresses and prevent ambiguous account joins."""
    people = clean_fields(frame, CUSTOMER_COLUMNS)
    # Fail closed. This sample has no authentication and must never publish a
    # mailing list. Reserved domains are a guardrail, not an access-control system.
    demo_mail = people["email"].str.fullmatch(
        r"[^@\s]+@example\.(?:com|org|net)", case=False
    )
    if (people["email"].ne("") & ~demo_mail).any():
        raise ValueError(
            "The demo only accepts synthetic profiles with example domains."
        )

    people["registration_date"] = pd.to_datetime(
        people["registration_date"], format="%Y-%m-%d", errors="coerce"
    )
    valid = (
        people["customer_id"].str.fullmatch(r"CUST[0-9]{4,}")
        & people["customer_name"].ne("")
        & demo_mail
        & people["registration_date"].le(pd.Timestamp(reference_date))
    )
    people = people.loc[valid].copy()
    if people.empty or people["customer_id"].duplicated().any():
        raise ValueError("Provide at least one valid profile with unique customer IDs.")
    for field in ("city", "state"):
        people[field] = people[field].replace("", "Unknown")
    if len(people) < len(frame):
        logger.warning(
            "Skipped %d duplicate or invalid profiles", len(frame) - len(people)
        )
    return people.reset_index(drop=True)


def valid_amounts(lines: pd.DataFrame) -> pd.Series:
    """Validate quantity, currency precision and the balance on each product line."""
    # Zero is a legitimate discount. A missing amount is unknown and must not
    # be filled with zero, as that could overstate the customer's actual spend.
    values = lines[MONEY_COLUMNS]
    paise = (values * 100).round()
    precise = ((values * 100 - paise).abs() < 0.00001).all(axis=1)
    quantity = lines["quantity"]
    expected = quantity * paise["unit_price"] - paise["discount_amount"]
    return (
        quantity.gt(0)
        & (quantity % 1).eq(0)
        & np.isfinite(values).all(axis=1)
        & values.ge(0).all(axis=1)
        & precise
        & paise["total_amount"].eq(expected)
        & paise["refund_amount"].le(paise["total_amount"])
    )


def clean_transactions(
    frame: pd.DataFrame,
    customers: pd.DataFrame,
    products: pd.DataFrame,
    reference_date: date,
    start_date: date,
) -> pd.DataFrame:
    """Return all valid lines, including non-qualifying orders for the history UI."""
    lines = clean_fields(frame, ORDER_COLUMNS)
    lines["order_date"] = pd.to_datetime(
        lines["order_date"], format="%Y-%m-%d", errors="coerce"
    )
    for column in ["product_id", "quantity", *MONEY_COLUMNS]:
        lines[column] = pd.to_numeric(lines[column], errors="coerce").astype(float)
    lines["order_status"] = lines["order_status"].str.lower().map(STATUSES)
    lines["payment_method"] = lines["payment_method"].replace("", "Unknown")

    # Lookups also identify foreign keys that do not exist in the parent CSVs.
    joined = customers.set_index("customer_id")["registration_date"]
    registered = lines["customer_id"].map(joined)
    names = products.set_index("product_id")["product_name"]
    lines["product_name"] = lines["product_id"].map(names)
    unknown = lines["product_name"].isna()
    if unknown.any():
        logger.warning("%d lines reference unknown products", unknown.sum())

    # Multiple products may share an order ID. They must belong to one shopper
    # on one date, with one line per product (use quantity for repeated items).
    same_order = lines.groupby("order_id")
    coherent = (
        same_order["customer_id"].transform("nunique").eq(1)
        & same_order["order_date"].transform("nunique").eq(1)
        & ~lines.duplicated(["order_id", "product_id"], keep=False)
    )
    valid = (
        lines["order_id"].str.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*")
        & coherent
        & ~unknown
        & lines["order_date"].ge(registered)
        & lines["order_date"].between(
            pd.Timestamp(start_date), pd.Timestamp(reference_date)
        )
        & valid_amounts(lines)
        & lines["order_status"].notna()
        & (
            ~lines["order_status"].isin(["Refunded", "Partially Refunded"])
            | lines["refund_amount"].gt(0)
        )
    )
    # Dropping an entire inconsistent order avoids counting an incomplete bill.
    invalid_orders = lines.loc[~valid, "order_id"]
    lines = lines[~lines["order_id"].isin(invalid_orders)].copy()
    if len(lines) != len(frame):
        logger.warning("Skipped %d duplicate or invalid lines", len(frame) - len(lines))
    for column in ("quantity", "product_id"):
        lines[column] = lines[column].astype("int64")

    # total_amount is already discounted. Refunds come off exactly once.
    cancelled = lines["order_status"].eq("Cancelled")
    net = (lines["total_amount"] - lines["refund_amount"]).round(2)
    lines["net_amount"] = net.mask(cancelled, 0.0)
    lines["qualifying"] = lines["net_amount"].gt(0)
    # Some exports mark a partial refund as Completed or Refunded. The
    # reconciled refund amount determines the distinction in the history.
    credit = lines["refund_amount"].gt(0) & ~cancelled
    lines.loc[credit & net.gt(0), "order_status"] = "Partially Refunded"
    lines.loc[credit & net.eq(0), "order_status"] = "Refunded"
    return lines.reset_index(drop=True)
