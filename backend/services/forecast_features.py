"""One aligned product panel. Index i always denotes the first target date."""

import numpy as np
import pandas as pd

from backend.config import BACKEND_DIR, REFERENCE_DATE

SALES = BACKEND_DIR / "data" / "sales_history.csv"
MODELS = BACKEND_DIR / "models"
LOOKBACK = 28
OUTPUT = 30
HORIZONS = (7, 14, 30)
FEATURES = [
    "lag_1",
    "lag_7",
    "mean_7",
    "mean_28",
    "weekday_sin",
    "weekday_cos",
    "month_sin",
    "month_cos",
]


def panel(products, path=SALES):
    rows = pd.read_csv(path, parse_dates=["date"])
    if (
        rows.empty
        or not pd.api.types.is_datetime64_any_dtype(rows.date)
        or rows.isna().any().any()
    ):
        raise ValueError("Missing or invalid sales observations")
    if (
        rows.date.max() > pd.Timestamp(REFERENCE_DATE)
        or not rows.date.eq(rows.date.dt.normalize()).all()
    ):
        raise ValueError("Expected historical daily dates")
    units = pd.to_numeric(rows.quantity_sold, errors="raise")
    if not (np.isfinite(units) & (units >= 0) & (units % 1 == 0)).all():
        raise ValueError("Invalid sales quantities")
    sales = (
        rows.assign(quantity_sold=units)
        .pivot(index="date", columns="product_id", values="quantity_sold")
        .sort_index()
        .sort_index(axis=1)
    )
    if (
        set(sales.columns) != set(products.product_id)
        or sales.isna().any().any()
        or len(sales.asfreq("D")) != len(sales)
    ):
        raise ValueError(
            "Incomplete product calendar. Missing observations are unknown."
        )
    return sales.astype("float32")


def inputs(sales, scale):
    # Append a blank row so the last feature window can forecast tomorrow.
    dates = pd.date_range(sales.index[0], periods=len(sales) + 1)
    data = sales.reindex(dates) / scale
    past = data.shift(1)
    dow = 2 * np.pi * dates.day_of_week / 7
    month = 2 * np.pi * (dates.month - 1) / 12
    arrays = [past, data.shift(7), past.rolling(7).mean(), past.rolling(28).mean()]
    for values in [np.sin(dow), np.cos(dow), np.sin(month), np.cos(month)]:
        arrays.append(np.broadcast_to(np.asarray(values)[:, None], data.shape))
    return np.stack(arrays, axis=-1).astype("float32")


def windows(values, origins):
    # Keep each product in its own sample. Never flatten time into product.
    indices = np.asarray(origins)[:, None] + np.arange(1 - LOOKBACK, 1)
    if indices.min() < 28 or indices.max() >= len(values):
        raise ValueError("Insufficient history for window")
    x = values[indices].transpose(0, 2, 1, 3).reshape(-1, LOOKBACK, len(FEATURES))
    if not np.isfinite(x).all():
        raise ValueError("Invalid forecast features")
    return x


def targets(sales, origins):
    return np.stack([sales.iloc[i : i + OUTPUT].to_numpy().T for i in origins])


def periods(n):
    # Non-overlapping monthly validation/test blocks. Each origin may observe earlier sales.
    cut = n - 300
    if cut < 120:
        raise ValueError("Insufficient history for training and holdout")
    return (
        range(55, cut - OUTPUT + 1, 4),
        range(cut, n - 150, OUTPUT),
        range(n - 150, n, OUTPUT),
    )
