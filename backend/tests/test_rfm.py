"""Check real CSV integrity and small order examples with known answers."""

import csv
from collections import defaultdict
from datetime import date
from decimal import Decimal

import pandas as pd
import pytest

from backend.config import DATA_PATH
from backend.services.customer_data_loader import load_customer_data
from backend.services.customer_preprocessing import clean_customers, clean_transactions
from backend.services.rfm_analysis import calculate_rfm, percentile_scores, score_rfm

START = date(2024, 12, 18)
TODAY = date(2026, 12, 17)
CUSTOMERS = DATA_PATH.with_name("customers.csv")
TRANSACTIONS = DATA_PATH.with_name("transactions.csv")


@pytest.fixture
def accounts() -> pd.DataFrame:
    """Three synthetic accounts, including a recent signup."""
    people = pd.read_csv(CUSTOMERS, nrows=3)
    people["registration_date"] = ["2025-12-17", "2024-11-03", "2026-11-01"]
    return clean_customers(people, TODAY)


def line(order: str, **changes: object) -> dict:
    """A single product line worth ₹50, with optional substitutions."""
    values = {
        "order_id": order,
        "customer_id": "CUST0001",
        "product_id": 1,
        "quantity": 1,
        "order_date": "2026-12-12",
        "unit_price": 50,
        "discount_amount": 0,
        "total_amount": 50,
        "refund_amount": 0,
        "order_status": "Completed",
        "payment_method": "UPI",
    }
    return {**values, **changes}


def test_distinct_orders_discounts_and_refunds(
    accounts: pd.DataFrame, products: pd.DataFrame
) -> None:
    # Order A has two products, one partially refunded. Duplicate exports
    # of B cannot add another purchase or change the revenue.
    first = line(
        "A",
        quantity=2,
        unit_price=123.45,
        discount_amount=6.78,
        total_amount=240.12,
        refund_amount=10.12,
        order_date="2026-01-03",
        order_status="Partially Refunded",
    )
    second = line(
        "A", product_id=2, unit_price=20.50, total_amount=20.50, order_date="2026-01-03"
    )
    rows = [
        first,
        second,
        line("B"),
        line("B"),
        line("C", order_status="Cancelled", order_date="2026-12-16"),
        line("D", order_status="Refunded", refund_amount=50),
        line("E", total_amount=0, discount_amount=50),
        line("F", customer_id="CUST0002", order_status="Completed", refund_amount=50),
    ]
    orders = clean_transactions(pd.DataFrame(rows), accounts, products, TODAY, START)
    assert len(orders) == 7
    assert orders.qualifying.sum() == 3
    assert orders.net_amount.tolist() == [230, 20.5, 50, 0, 0, 0, 0]
    assert orders.iloc[-1].order_status == "Refunded"
    result = calculate_rfm(accounts, orders, TODAY)
    buyer = result.iloc[0]
    assert buyer.first_purchase_date == pd.Timestamp("2026-01-03")
    assert buyer.last_purchase_date == pd.Timestamp("2026-12-12")
    assert buyer.customer_tenure == 365
    assert buyer.recency == 5
    assert buyer.total_orders == 5
    assert buyer.frequency == 2
    assert buyer.monetary == 300.5
    assert buyer.average_order_value == 150.25
    assert result.iloc[1].total_orders == 1
    assert result.iloc[2].total_orders == 0
    for field in ("recency", "frequency", "monetary", "rfm_code", "total_score"):
        assert result.iloc[1:][field].isna().all()


def test_invalid_transactions_and_window(
    accounts: pd.DataFrame, products: pd.DataFrame, caplog: pytest.LogCaptureFixture
) -> None:
    bad_fields = [
        {"product_id": 99999},
        {"customer_id": "CUST9000"},
        {"order_date": "2026-12-18"},
        {"order_date": "2026-09-31"},
        {"order_date": "2025-12-16"},  # before registration
        {"order_date": "2024-12-17", "customer_id": "CUST0002"},
        {"quantity": -1},
        {"quantity": 0.5, "total_amount": 25},
        {"order_status": "Pending"},
        {"total_amount": ""},
        {"refund_amount": None},
        {"refund_amount": -1},
        {"refund_amount": 50.01},
        {"refund_amount": 23.005},
        {"total_amount": 49.99},
        {"unit_price": float("inf")},
        {"order_id": ""},
    ]
    rows = [line(f"BAD{k}", **fields) for k, fields in enumerate(bad_fields)]
    rows.extend(
        [
            line("START", customer_id="CUST0002", order_date=START),
            line("END", order_date=TODAY, order_status="Refunded", refund_amount=5),
        ]
    )
    cleaned = clean_transactions(pd.DataFrame(rows), accounts, products, TODAY, START)
    assert "unknown products" in caplog.text
    assert cleaned.order_id.tolist() == ["START", "END"]
    assert cleaned.net_amount.tolist() == [50, 45]
    assert cleaned.iloc[-1].order_status == "Partially Refunded"
    assert calculate_rfm(accounts, cleaned, TODAY).iloc[0].recency == 0


def test_conflicting_order_data(accounts: pd.DataFrame, products: pd.DataFrame) -> None:
    rows = [
        line("A"),
        line("A", customer_id="CUST0002", product_id=2),
        line("B"),
        line("B", order_date="2026-11-12", product_id=2),
        line("C"),
        line("C", unit_price=25, total_amount=25),
        line("D"),
        line("D", total_amount=25, product_id=2),
    ]
    cleaned = clean_transactions(pd.DataFrame(rows), accounts, products, TODAY, START)
    assert cleaned.empty
    result = calculate_rfm(accounts, cleaned, TODAY)
    assert len(result) == len(accounts)
    assert result.total_orders.eq(0).all()
    assert result.rfm_code.isna().all()


def test_accounts_and_demo_boundary() -> None:
    people = pd.read_csv(CUSTOMERS, nrows=4)
    people.loc[1, "customer_id"] = "wrong"
    people.loc[2, "registration_date"] = "December"
    people.loc[3, "registration_date"] = "2030-01-01"
    assert clean_customers(people, TODAY).customer_id.tolist() == ["CUST0001"]
    with pytest.raises(ValueError, match="Missing required columns"):
        clean_customers(people.drop(columns="email"), TODAY)
    people.loc[0, "email"] = "name@example.com.invalid"
    with pytest.raises(ValueError, match="synthetic"):
        clean_customers(people, TODAY)


def test_score_direction_and_ties() -> None:
    values = pd.DataFrame(
        {
            "recency": [10, 20, 30, 40, 50],
            "frequency": [1, 1, 3, 4, 5],
            "monetary": [10, 25, 50, 100, 150],
        }
    )
    scores = score_rfm(values)
    assert scores.recency_score.tolist() == [5, 4, 3, 2, 1]
    assert scores.monetary_score.tolist() == [1, 2, 3, 4, 5]
    assert scores.frequency_score[0] == scores.frequency_score[1]
    assert scores.frequency_score.is_monotonic_increasing
    assert scores.iloc[-1].rfm_code == "155"
    assert scores.iloc[-1].total_score == 11
    assert percentile_scores(pd.Series([1] * 8)).eq(3).all()


def test_all_demo_profiles_reconcile(products: pd.DataFrame) -> None:
    # Independent check with Python dates, dictionaries and Decimal. This
    # catches errors even if the same bug affects two DataFrame aggregations.
    people, lines = load_customer_data(CUSTOMERS, TRANSACTIONS, products, TODAY, START)
    profiles = calculate_rfm(people, lines, TODAY)
    assert len(profiles) == len(people) >= 1000
    assert (
        people.customer_id.is_unique and people.email.str.endswith("@example.com").all()
    )
    assert set(lines.product_id) == set(products.product_id)
    assert lines.order_id.is_unique and len(lines) >= 10000
    assert set(lines.order_status) == {
        "Completed",
        "Cancelled",
        "Refunded",
        "Partially Refunded",
    }
    assert lines.order_date.max() - lines.order_date.min() >= pd.Timedelta(days=365)

    registrations = people.set_index("customer_id").registration_date.dt.date.to_dict()
    paid = defaultdict(list)
    with TRANSACTIONS.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == len(lines)
    for row in rows:
        account = row["customer_id"]
        when = date.fromisoformat(row["order_date"])
        assert registrations[account] < when <= TODAY
        unit = Decimal(row["unit_price"])
        total = int(row["quantity"]) * unit - Decimal(row["discount_amount"])
        assert total == Decimal(row["total_amount"])
        net = total - Decimal(row["refund_amount"])
        if row["order_status"] != "Cancelled" and net > 0:
            paid[account].append((when, net))
    for customer in profiles.itertuples():
        history = paid[customer.customer_id]
        if history:
            assert customer.frequency == len(history)
            assert customer.recency == (TODAY - max(day for day, _ in history)).days
            assert Decimal(str(customer.monetary)) == sum(
                amount for _, amount in history
            )
        else:
            assert pd.isna(customer.monetary)
            assert pd.isna(customer.rfm_code)
