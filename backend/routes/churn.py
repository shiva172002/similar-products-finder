"""Read-only analytics and ephemeral simulations for the local demonstration."""

import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute

from backend.churn_schemas import Batch, CustomerID, Existing, Simulation
from backend.services.churn_prediction import UNAVAILABLE, explain
from backend.services.retention_recommendations import suggest


class ChurnRoute(APIRoute):
    """Never echo supplied records or non-JSON floating point values in errors."""

    def get_route_handler(self):
        handler = super().get_route_handler()

        async def validated(request):
            try:
                return await handler(request)
            except RequestValidationError as exc:
                errors = [
                    {"loc": e["loc"], "msg": e["msg"], "type": e["type"]}
                    for e in exc.errors()
                ]
                if len(errors) > 1:
                    # Union validation can report an unrelated branch first.
                    errors.sort(key=lambda e: "Existing" in e["loc"])
                raise HTTPException(422, errors) from exc

        return validated


router = APIRouter(prefix="/churn", tags=["Customer churn"], route_class=ChurnRoute)


def current(request: Request):
    state = request.app.state
    return state.churn.ensure(state)


def guarded(fn, *args):
    try:
        return fn(*args)
    except HTTPException:
        raise
    except Exception as exc:
        logging.getLogger("uvicorn.error").exception("Churn inference failed")
        raise HTTPException(503, UNAVAILABLE) from exc


@router.get("/summary")
def summary(data=Depends(current)):
    return data.summary


@router.post("/refresh")
def refresh(request: Request):
    if request.headers.get("X-Requested-With") != "XMLHttpRequest":
        raise HTTPException(403, "Use Refresh predictions in the dashboard.")
    return request.app.state.churn.ensure(request.app.state, True).summary


@router.get("/analytics")
def analytics(data=Depends(current)):
    return data.analytics


@router.get("/model-metrics")
def metrics(data=Depends(current)):
    return data.report


@router.get("/feature-importance")
def importance(data=Depends(current)):
    return dict(
        method="Mean validation ROC-AUC drop over five permutations",
        features=data.report["importance"],
    )


@router.get("/customer/{customer_id}")
def customer(customer_id: CustomerID, data=Depends(current)):
    return guarded(data.detail, customer_id)


@router.get("/retention/{customer_id}")
def retention(customer_id: CustomerID, data=Depends(current)):
    row = customer(customer_id, data)
    return {
        k: row[k]
        for k in [
            "customer_id",
            "status",
            "customer_segment",
            "risk_category",
            "product_id",
            "retention_recommendations",
        ]
    }


@router.post("/predict")
def predict(payload: Existing | Simulation, data=Depends(current)):
    if isinstance(payload, Existing):
        return customer(payload.customer_id, data)
    values = payload.features.model_dump()
    row = guarded(explain, data.bundle, values)
    row.update(
        hypothetical=True,
        declining=2 * values["orders_last_30_days"] < values["orders_last_60_days"],
        spending_decline=values["spending_change_percentage"] < 0,
    )
    return dict(**row, retention_recommendations=suggest(row))


@router.post("/predict-batch")
def batch(payload: Batch, data=Depends(current)):
    # Scores are already materialized by one vectorized pass over the snapshot.
    return {"predictions": [data.get(key) for key in payload.customer_ids]}


@router.get("/customers")
def customers(
    search: str = Query("", max_length=80),
    segment: str = "",
    risk: str = "",
    status: str = "",
    min_probability: float = Query(0, ge=0, le=1),
    max_probability: float = Query(1, ge=0, le=1),
    min_spending: float = Query(0, ge=0, allow_inf_nan=False),
    max_spending: float = Query(1e18, ge=0, allow_inf_nan=False),
    min_recency: int = Query(0, ge=0),
    max_recency: int = Query(100000, ge=0),
    declining: bool = False,
    sort: Literal[
        "churn_probability", "monetary", "recency", "frequency"
    ] = "churn_probability",
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=200),
    data=Depends(current),
):
    if (
        min_probability > max_probability
        or min_spending > max_spending
        or min_recency > max_recency
    ):
        raise HTTPException(422, "Minimum cannot exceed maximum.")
    rows = []
    for r in data.rows.values():
        if (
            search.strip().casefold()
            not in (r["customer_id"] + " " + r["customer_name"]).casefold()
        ):
            continue
        if segment and segment not in [r["segment_id"], r["customer_segment"]]:
            continue
        if risk and risk != r["risk_category"] or status and status != r["status"]:
            continue
        if declining and not r["declining"]:
            continue
        if not min_spending <= r["monetary"] <= max_spending:
            continue
        if r["recency"] is None:
            if min_recency or max_recency < 100000:
                continue
        elif not min_recency <= r["recency"] <= max_recency:
            continue
        if r["churn_probability"] is None:
            if min_probability or max_probability < 1:
                continue
        elif not min_probability <= r["churn_probability"] <= max_probability:
            continue
        rows.append(r)
    rows.sort(key=lambda r: (r[sort] is not None, r[sort]), reverse=True)
    start = (page - 1) * page_size
    return dict(
        customers=rows[start : start + page_size],
        total=len(rows),
        page=page,
        page_size=page_size,
    )
