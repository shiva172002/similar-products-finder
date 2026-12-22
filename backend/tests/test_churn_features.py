import numpy as np
import pandas as pd
import pytest

from backend.churn_config import FEATURES
from backend.services.churn_features import features, labeled, prepare, splits
from backend.services.churn_preprocessing import fit, scale

REF = pd.Timestamp("2026-06-30")


@pytest.fixture
def fixture_data(products):
    people = pd.DataFrame(
        dict(customer_id=["A", "B", "C"], registration_date=pd.Timestamp("2025-01-01"))
    )

    def order(
        age, key, amount, refund=0, discount=0, customer="A", product=1, cancel=False
    ):
        return dict(
            customer_id=customer,
            order_id=key,
            order_date=REF - pd.Timedelta(days=age),
            quantity=1,
            unit_price=amount + discount,
            product_id=product,
            discount_amount=discount,
            order_status="Cancelled" if cancel else "Completed",
            refund_amount=refund,
            qualifying=amount > refund and not cancel,
            net_amount=0 if cancel else amount - refund,
        )

    return (
        people,
        pd.DataFrame(
            [
                order(40, 1, 150, discount=50),
                order(40, 1, 50, product=2),
                order(35, 2, 200),
                order(4, 3, 150, refund=50),
                order(1, 4, 100, refund=100),
                order(0, 5, 800, cancel=True),
                order(60, 6, 90, customer="B"),
                order(-60, 7, 300),
            ]
        ),
        products,
    )


def test_aggregates(fixture_data):
    f = features(*fixture_data, REF)
    assert list(f.index) == ["A"]
    a = f.loc["A"]
    assert a.recency == 4 and a.total_orders == 3 and a.total_spend == 500
    assert a.average_order_value == pytest.approx(500 / 3)
    assert (
        a.average_days_between_orders,
        a.maximum_order_gap,
        a.minimum_order_gap,
    ) == (18, 31, 5)
    assert a.purchase_frequency_change == -50 and a.spending_change_percentage == -75
    assert (
        a.total_discount_received == 50
        and a.refund_ratio == 0.4
        and a.cancelled_order_ratio == 0.2
    )
    assert a.total_refunded_amount == 150


def test_target_boundaries(fixture_data):
    people, lines, products = fixture_data
    end = REF + pd.Timedelta(days=60)
    assert labeled(*fixture_data, REF, end).churn.tolist() == [0]
    assert labeled(*fixture_data, REF, end - pd.Timedelta(days=1)).empty
    original = features(*fixture_data, REF)
    lines.loc[lines.order_date > REF, "order_date"] = end + pd.Timedelta(days=1)
    assert labeled(*fixture_data, REF, end).churn.tolist() == [1]
    pd.testing.assert_frame_equal(original, features(*fixture_data, REF))
    lines.loc[lines.order_id == 6, "order_date"] += pd.Timedelta(days=1)
    b = features(*fixture_data, REF).loc["B"]
    assert b.days_since_last_order == 59 and b.average_days_between_orders == 0


def test_chronology_and_scaling():
    train, val, test = splits()
    for left, right in [(train, val), (val, test)]:
        assert (right.reference.min() - left.reference.max()).days >= 60
    assert not set(FEATURES) & {
        "customer_id",
        "segment",
        "cluster_id",
        "email",
        "churn",
        "reference",
    }
    params = fit(train)
    before = params["mean"].copy()
    test.loc[:4, "average_order_value"] = np.nan
    test.loc[5, "average_order_value"] = np.inf
    assert np.isfinite(scale(test, params)).all()
    np.testing.assert_array_equal(before, params["mean"])
    np.testing.assert_allclose(scale(train, params).mean(axis=0), 0, atol=1e-5)
    params["names"] = params["names"][::-1]
    with pytest.raises(ValueError):
        scale(test, params)


def test_empty_future(fixture_data):
    people, lines, products = fixture_data
    assert features(people, lines.iloc[:0], products, REF).empty
    assert len(prepare()[0]) > 0
    with pytest.raises(ValueError):
        list(splits(30))
