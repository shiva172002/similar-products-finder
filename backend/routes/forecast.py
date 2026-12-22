"""Serving the fixed historical demo. Only offline commands can fit weights."""

import logging
from datetime import date, timedelta
from threading import Lock
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.services.forecast_features import (
    MODELS,
    SALES,
    inputs,
    panel,
    periods,
    windows,
)
from backend.services.forecast_model import metrics, predict, restore

router = APIRouter(prefix="/forecast", tags=["Sales demand"])
Horizon = Literal[7, 14, 30]
# HTTP query parameters arrive as strings, JSON request bodies use integers.
QueryHorizon = Literal["7", "14", "30"]


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    product_id: int | None = Field(None, strict=True, gt=0)
    category: str | None = Field(None, min_length=1, max_length=100)
    horizon_days: Horizon

    @model_validator(mode="after")
    def one_series(self):
        if (self.product_id is None) == (self.category is None):
            raise ValueError("Choose one product or one category.")
        return self


class Observation(BaseModel):
    date: date
    quantity_sold: int


class Estimate(BaseModel):
    date: date
    predicted_quantity: float = Field(ge=0, allow_inf_nan=False)
    actual_quantity: int | None = None


class Forecast(BaseModel):
    product_id: int | None
    product_name: str | None
    category: str
    horizon_days: Horizon
    forecast_reference_date: date
    forecast_start_date: date
    forecast_end_date: date
    model_type: str = "LSTM"
    model_version: str
    synthetic: bool = True
    total_predicted_quantity: float
    average_daily_demand: float
    previous_quantity: int
    demand_change_percentage: float | None
    history: list[Observation]
    forecast: list[Estimate]
    errors: dict | None


class ForecastSnapshot:
    def __init__(self, products, path):
        self.sales = panel(products)
        self.products = products.set_index("product_id").loc[self.sales.columns]
        model, scale, self.report = restore(path, self.sales)
        self.origins = list(periods(len(self.sales))[-1]) + [len(self.sales)]
        # One vectorized forward pass covers all supported requests on this fixed snapshot.
        self.predictions = predict(
            model, windows(inputs(self.sales, scale), self.origins), scale
        )
        self.categories = sorted(set(self.products.category))
        self.references = [self.sales.index[i - 1].date() for i in self.origins]

    def forecast(self, q, origin=-1):
        n = q.horizon_days
        start = self.origins[origin]
        ref = self.references[origin]
        name = None
        if q.product_id is not None:
            if q.product_id not in self.products.index:
                raise HTTPException(404, "Unknown product ID.")
            item = self.products.loc[q.product_id]
            category, name = item.category, item.product_name
            mask = self.products.index == q.product_id
        else:
            category = next(
                (c for c in self.categories if c.casefold() == q.category.casefold()),
                None,
            )
            if category is None:
                raise HTTPException(404, "Unknown category.")
            mask = self.products.category.to_numpy() == category
        # Sum unrounded estimates to reconcile product and category totals.
        predicted = self.predictions[origin, mask, :n].sum(axis=0)
        values = self.sales.iloc[:, mask].sum(axis=1)
        history = values.iloc[start - 90 : start]
        previous = int(history.tail(n).sum())
        actual = (
            values.iloc[start : start + n].to_numpy() if start < len(values) else None
        )
        total = float(predicted.sum())
        return Forecast(
            product_id=q.product_id,
            product_name=name,
            category=category,
            horizon_days=n,
            forecast_reference_date=ref,
            forecast_start_date=ref + timedelta(days=1),
            forecast_end_date=ref + timedelta(days=n),
            model_version=self.report["version"],
            total_predicted_quantity=total,
            average_daily_demand=total / n,
            previous_quantity=previous,
            demand_change_percentage=(total / previous - 1) * 100 if previous else None,
            history=[
                Observation(date=d.date(), quantity_sold=int(v))
                for d, v in history.items()
            ],
            forecast=[
                Estimate(
                    date=ref + timedelta(days=i + 1),
                    predicted_quantity=p,
                    actual_quantity=int(actual[i]) if actual is not None else None,
                )
                for i, p in enumerate(predicted)
            ],
            errors=metrics(actual, predicted) if actual is not None else None,
        )


class ForecastService:
    def __init__(self, path=MODELS):
        self.path = path
        self.lock = Lock()
        self.snapshot = None

    def ensure(self, engine):
        with self.lock:
            if self.snapshot is None:
                try:
                    self.snapshot = ForecastSnapshot(engine.products, self.path)
                except Exception as exc:
                    logging.getLogger("uvicorn.error").exception(
                        "Forecast initialization failed"
                    )
                    raise HTTPException(
                        503,
                        "Forecast unavailable. Check sales data, catalogue and trained model files.",
                    ) from exc
            return self.snapshot

    def health(self, engine):
        try:
            snapshot = self.ensure(engine)
        except HTTPException:
            snapshot = None
        return dict(
            status="ready" if snapshot else "unavailable",
            sales_available=SALES.is_file(),
            model_available=(self.path / "sales_forecast_model.keras").is_file(),
            scaler_available=(self.path / "sales_forecast_scaler.npz").is_file(),
            model_loaded=snapshot is not None,
            reference_date=snapshot.references[-1] if snapshot else None,
            trained=snapshot.report["trained"] if snapshot else None,
        )


def snapshot(request: Request):
    state = request.app.state
    return state.forecast.ensure(state.engine)


Data = Annotated[ForecastSnapshot, Depends(snapshot)]


@router.post("")
def forecast(selection: Selection, data: Data) -> Forecast:
    return data.forecast(selection)


@router.get("/summary")
def summary(data: Data, horizon_days: QueryHorizon = "7"):
    horizon_days = int(horizon_days)
    products = data.products[["product_name", "category", "image_url"]].copy()
    products["product_id"] = products.index
    products["predicted"] = data.predictions[-1, :, :horizon_days].sum(axis=1)
    products["previous"] = data.sales.tail(horizon_days).sum().astype(int)
    return dict(
        reference_date=data.references[-1],
        backtest_dates=data.references[:-1],
        categories=data.categories,
        products=products.to_dict("records"),
        synthetic=True,
        horizon_days=horizon_days,
        total_predicted_quantity=float(products.predicted.sum()),
    )


@router.get("/model-metrics")
def model_metrics(data: Data):
    return data.report


@router.get("/backtest")
def backtest(
    data: Data,
    horizon_days: QueryHorizon,
    reference_date: date,
    product_id: int | None = None,
    category: str | None = None,
) -> Forecast:
    if reference_date not in data.references[:-1]:
        raise HTTPException(422, "Choose a hold-out reference from /forecast/summary.")
    if (
        (product_id is None) == (category is None)
        or (product_id is not None and product_id <= 0)
        or (category is not None and not 1 <= len(category.strip()) <= 100)
    ):
        raise HTTPException(422, "Select one valid product or category.")
    selection = Selection(
        product_id=product_id, category=category, horizon_days=int(horizon_days)
    )
    return data.forecast(selection, data.references.index(reference_date))
