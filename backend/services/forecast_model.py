import json

import numpy as np

from backend.services.churn_model import digest, tensorflow
from backend.services.forecast_features import (
    FEATURES,
    HORIZONS,
    LOOKBACK,
    OUTPUT,
    SALES,
    targets,
)


def predict(model, x, scale):
    # Each block contains all products in catalogue ID order.
    raw = model(x, training=False).numpy().reshape(-1, len(scale), OUTPUT)
    if not np.isfinite(raw).all():
        raise ValueError("Invalid model output")
    return np.maximum(raw.astype(float) * scale[None, :, None], 0)


def metrics(actual, forecast):
    actual = np.asarray(actual, dtype=float)
    err = np.asarray(forecast) - actual
    absolute = np.abs(err)
    mask = actual > 0
    return dict(
        mae=float(absolute.mean()),
        rmse=float(np.sqrt(np.mean(err**2))),
        mape=float(100 * (absolute[mask] / actual[mask]).mean())
        if mask.any()
        else None,
        excluded=int((~mask).sum()),
        observations=actual.size,
        wape=float(100 * absolute.sum() / actual.sum()) if mask.any() else None,
        bias=float(err.mean()),
    )


def evaluate(sales, products, origins, estimates):
    actual = targets(sales, origins)
    week = np.stack([sales.iloc[i - 7 : i].to_numpy().T for i in origins])
    predictions = {
        "LSTM": estimates,
        "Last day": np.repeat(week[:, :, -1:], OUTPUT, axis=2),
        "Seasonal naive": np.tile(week, (1, 1, 5))[:, :, :OUTPUT],
        "7-day mean": np.repeat(week.mean(axis=2, keepdims=True), OUTPUT, axis=2),
    }
    categories = (
        products.set_index("product_id").loc[sales.columns, "category"].to_numpy()
    )

    def totals(x):
        return np.stack(
            [x[:, categories == k].sum(axis=1) for k in sorted(set(categories))], axis=1
        )

    result = {}
    for level, aggregate in [("product", lambda x: x), ("category", totals)]:
        truth = aggregate(actual)
        result[level] = {
            str(h): {
                name: metrics(truth[:, :, :h], aggregate(p)[:, :, :h])
                for name, p in predictions.items()
            }
            for h in HORIZONS
        }
    return result


def restore(path, sales):
    report = json.loads((path / "sales_forecast_metrics.json").read_text())
    if report["version"] != "1.0" or report["source_hash"] != digest(SALES):
        raise ValueError("Sales data or version changed")
    for suffix in ["model.keras", "scaler.npz"]:
        if digest(path / ("sales_forecast_" + suffix)) != report["hashes"][suffix]:
            raise ValueError("Mismatched forecast bundle")
    with np.load(path / "sales_forecast_scaler.npz", allow_pickle=False) as a:
        if (
            a["features"].tolist() != FEATURES
            or a["ids"].tolist() != sales.columns.tolist()
        ):
            raise ValueError("Forecast schema mismatch")
        scale = a["scale"]
    if (
        scale.shape != (len(sales.columns),)
        or not np.isfinite(scale).all()
        or (scale <= 0).any()
    ):
        raise ValueError("Invalid product scales")
    model = tensorflow().keras.models.load_model(
        path / "sales_forecast_model.keras", compile=False
    )
    if model.input_shape[1:] != (LOOKBACK, len(FEATURES)) or model.output_shape[1:] != (
        OUTPUT,
    ):
        raise ValueError("Incompatible network")
    return model, scale, report
