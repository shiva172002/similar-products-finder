"""A prediction cache belongs to exactly one immutable segmentation snapshot."""

import logging
from datetime import UTC, datetime
from importlib.util import find_spec
from threading import Lock

import numpy as np
import pandas as pd
from fastapi import HTTPException

from backend.churn_config import BANDS, FEATURES, HORIZON, MODELS, RISKS, VERSION
from backend.services.churn_features import features
from backend.services.churn_model import load, predict, risk
from backend.services.churn_preprocessing import scale
from backend.services.retention_recommendations import suggest

logger = logging.getLogger("uvicorn.error")
UNAVAILABLE = "Churn unavailable. Check the customer data, TensorFlow installation and model bundle, then retry."


def result(p, report):
    return dict(
        churn_probability=p,
        churn_percentage=round(100 * p, 2) if p is not None else None,
        risk_category=risk(p) if p is not None else None,
        predicted_churn=p >= report["threshold"] if p is not None else None,
        prediction_horizon_days=HORIZON,
        model_version=VERSION,
    )


def explain(bundle, values):
    """Score the original and each one-feature replacement together."""
    model, params, report = bundle
    x = scale(pd.DataFrame([values]), params)
    median = params["median"].copy()
    reference = scale(pd.DataFrame([median], columns=list(FEATURES)), params)
    probes = np.repeat(x, len(FEATURES) + 1, axis=0)
    np.fill_diagonal(probes[1:], reference[0])
    p = predict(model, probes)
    impacts = [
        dict(
            feature=k,
            description=label,
            value=values[k],
            median=float(median[i]),
            delta_pp=float(100 * (p[0] - p[i + 1])),
        )
        for i, (k, label) in enumerate(FEATURES.items())
    ]
    return dict(
        **result(float(p[0]), report),
        customer_features=values,
        sensitivity=sorted(impacts, key=lambda a: -abs(a["delta_pp"])),
    )


def observations(f):
    lines = [f"{f['days_since_last_order']} days since the last purchase."]
    for label, key, trend in [
        ("Orders", "orders", "purchase_frequency_change"),
        ("Net spend (₹)", "spend", "spending_change_percentage"),
    ]:
        current = f[key + "_last_30_days"]
        prior = round(f[key + "_last_60_days"] - current, 2)
        diff = f"{f[trend]:+.1f}%" if prior else "no prior baseline"
        lines.append(
            f"{label}, previous → latest 30 days · {prior:,} → {current:,} ({diff})."
        )
    if f["total_orders"] > 1:
        lines.append(
            f"Average gap over 180 days · {f['average_days_between_orders']:.1f} days."
        )
    return lines


class Predictions:
    def __init__(self, snapshot, products, bundle):
        self.snapshot = snapshot
        self.bundle = bundle
        model, params, self.report = bundle
        ref = snapshot.summary.reference_date
        self.frame = features(snapshot.rows, snapshot.transactions, products, ref)
        self.rows = {}
        scores = {}
        if (ref - snapshot.summary.start_date).days >= 179 and not self.frame.empty:
            probabilities = predict(model, scale(self.frame, params))
            scores = dict(zip(self.frame.index, probabilities.tolist(), strict=True))
        for key, c in snapshot.customers.items():
            p = scores.get(key)
            status = (
                "Eligible"
                if p is not None
                else "No Purchase History"
                if not c.rfm
                else "Already Inactive"
                if c.rfm.recency >= 60
                else "Insufficient History"
            )
            row = dict(
                customer_id=key,
                customer_name=c.customer_name,
                segment_id=c.segment_id,
                customer_segment=c.segment,
                last_purchase_date=c.last_purchase_date,
                recency=c.rfm.recency if c.rfm else None,
                frequency=c.rfm.frequency if c.rfm else 0,
                monetary=c.rfm.monetary if c.rfm else 0,
                average_order_value=c.average_order_value,
                status=status,
                **result(p, self.report),
                declining=p is not None
                and bool(self.frame.at[key, "purchase_frequency_change"] < 0),
                spending_decline=p is not None
                and bool(self.frame.at[key, "spending_change_percentage"] < 0),
            )
            row["action"] = suggest(row)[0]
            self.rows[key] = row
        self.aggregate(ref)

    def aggregate(self, ref):
        all_rows = list(self.rows.values())
        active = sorted(
            [r for r in all_rows if r["status"] == "Eligible"],
            key=lambda r: -r["churn_probability"],
        )
        high = [r for r in active if r["churn_probability"] >= BANDS[1]]
        priority = sorted(high, key=lambda r: -r["monetary"])
        dist = {k: sum(r["risk_category"] == k for r in active) for k in RISKS}
        expected = sum(r["churn_probability"] for r in active)
        groups = []
        for key in sorted({r["segment_id"] for r in all_rows}):
            rows = [r for r in all_rows if r["segment_id"] == key]
            values = [r["churn_probability"] for r in rows if r["status"] == "Eligible"]
            groups.append(
                dict(
                    id=key,
                    name=rows[0]["customer_segment"],
                    total=len(rows),
                    eligible=len(values),
                    average=sum(values) / len(values) if values else None,
                )
            )
        self.analytics = dict(
            risk_distribution=dist,
            segments=groups,
            points=active,
            trends=self.report["trends"],
        )
        demos = []
        if active:
            declining = [
                r
                for r in active
                if r["risk_category"] == RISKS[-1]
                and r["declining"]
                and r["spending_decline"]
            ]
            repeat = [
                r
                for r in reversed(active)
                if r["frequency"] >= 3
                and r["recency"] < 30
                and r["risk_category"] == RISKS[0]
            ]
            valuable = [r for r in active if r["segment_id"] == "high-value"]
            demos = [
                (declining or active)[0],
                repeat[0] if repeat else active[-1],
                (valuable or active)[0],
            ]
        self.summary = dict(
            total_customers=len(all_rows),
            eligible_customers=len(active),
            already_inactive=sum(r["status"] == "Already Inactive" for r in all_rows),
            no_purchase_history=sum(
                r["status"] == "No Purchase History" for r in all_rows
            ),
            insufficient_history=sum(
                r["status"] == "Insufficient History" for r in all_rows
            ),
            risk_distribution=dist,
            expected_churn_count=expected,
            average_churn_probability=expected / len(active) if active else None,
            historical_exposure=round(sum(r["monetary"] for r in high), 2),
            high_value_at_risk=sum(r["segment_id"] == "high-value" for r in high),
            priority=priority[:8],
            reference_date=ref,
            last_updated=datetime.now(UTC),
            prediction_horizon_days=HORIZON,
            model_version=VERSION,
            demos=demos,
            risk_thresholds=BANDS,
            features=FEATURES,
        )

    def get(self, key):
        if key not in self.rows:
            raise HTTPException(404, "Customer not found.")
        return self.rows[key]

    def detail(self, key):
        row = self.get(key).copy()
        c = self.snapshot.customers[key]
        history = self.snapshot.history(key)
        purchases = history[history.qualifying]
        actions = suggest(row)
        if len(purchases):
            actions.append(f"Explore alternatives to {purchases.iloc[0].product_name}.")
        row.update(
            profile=self.snapshot.detail(c),
            reference_date=self.summary["reference_date"],
            retention_recommendations=actions,
            behavioural_insights=[],
            sensitivity=[],
            customer_features=None,
            product_id=int(purchases.iloc[0].product_id) if len(purchases) else None,
        )
        if row["status"] == "Eligible":
            values = {
                k: v if pd.notna(v) else None
                for k, v in self.frame.loc[[key]].to_dict("records")[0].items()
            }
            row.update(
                explain(self.bundle, values), behavioural_insights=observations(values)
            )
        return row


class ChurnService:
    def __init__(self, path=MODELS):
        self.path = path
        self.lock = Lock()
        self.bundle = self.current = None

    def ensure(self, state, refresh=False):
        with self.lock:
            try:
                snapshot = state.segmentation.snapshot
                if snapshot is None:
                    raise ValueError("Customer snapshot missing")
                if self.bundle is None:
                    self.bundle = load(self.path)
                if (
                    refresh
                    or self.current is None
                    or self.current.snapshot is not snapshot
                ):
                    self.current = Predictions(
                        snapshot, state.engine.products, self.bundle
                    )
                return self.current
            except Exception as exc:
                logger.exception("Churn service initialization failed")
                raise HTTPException(503, UNAVAILABLE) from exc

    def health(self, state):
        try:
            report = self.ensure(state).report
        except HTTPException:
            report = {}
        return dict(
            status="ready" if report else "unavailable",
            tensorflow_available=find_spec("tensorflow") is not None,
            model_available=(self.path / "churn_model.keras").is_file(),
            preprocessing_available=(self.path / "churn_scaler.npz").is_file(),
            model_loaded=self.bundle is not None,
            model_version=report.get("model_version"),
            last_training_date=report.get("training_date"),
        )
