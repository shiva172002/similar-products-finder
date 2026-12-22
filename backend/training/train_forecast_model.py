"""Offline training. No application startup or request invokes this code."""

import json
import time
from datetime import UTC, datetime

import numpy as np

from backend.services.churn_model import digest, tensorflow
from backend.services.data_loader import load_products
from backend.services.forecast_features import (
    FEATURES,
    LOOKBACK,
    MODELS,
    OUTPUT,
    SALES,
    inputs,
    panel,
    periods,
    targets,
    windows,
)
from backend.services.forecast_model import evaluate, predict


def train():
    products = load_products()
    sales = panel(products)
    train, validation, test = periods(len(sales))
    # Product-specific means use the training prefix only.
    scale = sales.iloc[: validation.start].mean().clip(lower=1).to_numpy()
    data = inputs(sales, scale)

    def samples(origins):
        y = targets(sales, origins) / scale[None, :, None]
        return windows(data, origins), y.reshape(-1, OUTPUT)

    x, y = samples(train)
    val = samples(validation)
    tf = tensorflow()
    tf.keras.utils.set_random_seed(42)
    tf.config.experimental.enable_op_determinism()
    layers = tf.keras.layers
    model = tf.keras.Sequential(
        [
            layers.Input((LOOKBACK, len(FEATURES))),
            layers.LSTM(20),
            layers.Dense(32, activation="relu"),
            layers.Dense(OUTPUT, activation="softplus"),
        ]
    )
    model.compile(
        optimizer=tf.keras.optimizers.Adam(0.003), loss="mse", metrics=["mae"]
    )
    cb = tf.keras.callbacks
    start = time.perf_counter()
    history = model.fit(
        x,
        y,
        validation_data=val,
        batch_size=256,
        epochs=35,
        verbose=2,
        callbacks=[
            cb.EarlyStopping(patience=6, restore_best_weights=True),
            cb.ReduceLROnPlateau(patience=3, factor=0.5),
        ],
    ).history
    elapsed = time.perf_counter() - start

    def summary(origins):
        return dict(
            first_target=str(sales.index[origins[0]].date()),
            last_target=str(sales.index[origins[-1] + OUTPUT - 1].date()),
            sequences=len(origins) * len(scale),
        )

    def score(origins):
        return evaluate(
            sales, products, origins, predict(model, windows(data, origins), scale)
        )

    report = dict(
        version="1.0",
        source_hash=digest(SALES),
        tensorflow=tf.__version__,
        trained=datetime.now(UTC).isoformat(),
        seconds=elapsed,
        features=FEATURES,
        lookback=LOOKBACK,
        best_epoch=int(np.argmin(history["val_loss"])) + 1,
        history=history,
        training=summary(train),
        validation=summary(validation),
        testing=summary(test),
        validation_metrics=score(validation),
        test=score(test),
    )
    MODELS.mkdir(exist_ok=True)
    model.save(MODELS / "sales_forecast_model.keras")
    np.savez(
        MODELS / "sales_forecast_scaler.npz",
        scale=scale,
        ids=sales.columns.to_numpy(dtype=int),
        features=FEATURES,
    )
    report["hashes"] = {
        k: digest(MODELS / ("sales_forecast_" + k))
        for k in ["model.keras", "scaler.npz"]
    }
    (MODELS / "sales_forecast_metrics.json").write_text(
        json.dumps(report, indent=2, allow_nan=False)
    )
    print(report["test"]["product"]["30"])


if __name__ == "__main__":
    train()
