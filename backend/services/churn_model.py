"""Keep TensorFlow out of the storefront startup path."""

import hashlib
import json
import os
from functools import lru_cache

import numpy as np
import pandas as pd

from backend.churn_config import BANDS, FEATURES, HORIZON, RISKS, VERSION
from backend.services.churn_preprocessing import scale


@lru_cache(maxsize=1)
def tensorflow():
    os.environ.setdefault("TF_NUM_INTRAOP_THREADS", "2")
    os.environ.setdefault("TF_NUM_INTEROP_THREADS", "1")
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
    import tensorflow as tf

    return tf


def build():
    tf = tensorflow()
    tf.keras.utils.set_random_seed(42)
    tf.config.experimental.enable_op_determinism()
    layers = tf.keras.layers
    model = tf.keras.Sequential(
        [
            layers.Input((len(FEATURES),)),
            layers.Dense(64, activation="relu"),
            layers.Dropout(0.30),
            layers.Dense(32, activation="relu"),
            layers.Dropout(0.20),
            layers.Dense(16, activation="relu"),
            layers.Dense(1, activation="sigmoid"),
        ]
    )
    m = tf.keras.metrics
    model.compile(
        optimizer=tf.keras.optimizers.Adam(0.001),
        loss="binary_crossentropy",
        metrics=[
            m.BinaryAccuracy(name="accuracy"),
            m.Precision(name="precision"),
            m.Recall(name="recall"),
            m.AUC(name="roc_auc"),
            m.AUC(name="pr_auc", curve="PR"),
        ],
    )
    return model


def predict(model, x):
    p = model(x, training=False).numpy().reshape(-1).astype(float)
    if len(p) != len(x) or not ((p >= 0) & (p <= 1)).all():
        raise ValueError("Invalid network output")
    return p


def risk(p):
    return RISKS[sum(p >= cut for cut in BANDS)]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    def read(name):
        return json.loads((path / f"churn_{name}.json").read_text(encoding="utf8"))

    meta = read("metadata")
    if meta["model_version"] != VERSION or meta["prediction_horizon_days"] != HORIZON:
        raise ValueError("Model version or horizon changed. Retrain.")
    for name in (
        "model.keras",
        "scaler.npz",
        "features.json",
        "metrics.json",
        "training_history.json",
    ):
        if digest(path / ("churn_" + name)) != meta["sha256"][name]:
            raise ValueError("Mismatched model bundle")
    if (
        meta["feature_count"] != len(FEATURES)
        or not 0 <= meta["classification_threshold"] <= 1
    ):
        raise ValueError("Incompatible model metadata")
    if list(read("features")) != list(FEATURES):
        raise ValueError("Incompatible features")
    with np.load(path / "churn_scaler.npz", allow_pickle=False) as source:
        params = dict(source)
    probe = scale(pd.DataFrame([params["median"]], columns=list(FEATURES)), params)
    tf = tensorflow()
    if tf.__version__.split(".")[:2] != meta["tensorflow_version"].split(".")[:2]:
        raise ValueError("Incompatible TensorFlow release")
    model = tf.keras.models.load_model(path / "churn_model.keras", compile=False)
    predict(model, probe)
    return (
        model,
        params,
        dict(**meta, **read("metrics"), history=read("training_history")),
    )
