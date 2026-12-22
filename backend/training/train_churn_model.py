"""Run manually from the repository root. Never imported by the web server."""

import json
import platform
from datetime import UTC, datetime

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from backend.churn_config import BANDS, FEATURES, HORIZON, MODELS, RISKS, VERSION
from backend.config import CUSTOMERS_PATH, DATA_PATH, TRANSACTIONS_PATH
from backend.services.churn_features import splits
from backend.services.churn_model import build, digest, predict, risk, tensorflow
from backend.services.churn_preprocessing import fit, scale
from backend.training.evaluate_churn_model import curves, scores, threshold


def describe(frame):
    return dict(
        start=str(frame.reference.min().date()),
        end=str(frame.reference.max().date()),
        examples=len(frame),
        customers=frame.customer_id.nunique(),
        churned=int(frame.churn.sum()),
        retained=int((1 - frame.churn).sum()),
        rate=frame.churn.mean(),
    )


def importance(model, x, y, p):
    rng = np.random.default_rng(42)
    base = roc_auc_score(y, p)
    results = []
    for i, (name, description) in enumerate(FEATURES.items()):
        shuffled = x.copy()
        losses = []
        for _ in range(5):
            shuffled[:, i] = rng.permutation(x[:, i])
            losses.append(base - roc_auc_score(y, predict(model, shuffled)))
        results.append(
            dict(feature=name, description=description, importance=np.mean(losses))
        )
    return [
        dict(rank=i + 1, **item)
        for i, item in enumerate(sorted(results, key=lambda a: -a["importance"]))
    ]


def train():
    MODELS.mkdir(exist_ok=True)
    train, val, test = splits()
    params = fit(train)
    x, v = scale(train, params), scale(val, params)
    y, vy, ty = [f.churn.to_numpy(dtype="float32") for f in (train, val, test)]
    model = build()
    tf = tensorflow()
    cb = tf.keras.callbacks
    path = MODELS / "churn_model.keras"
    # Preserve the natural prevalence for probability estimation. Monitor both PR and ROC.
    history = model.fit(
        x,
        y,
        validation_data=(v, vy),
        epochs=100,
        batch_size=32,
        verbose=2,
        callbacks=[
            cb.EarlyStopping(patience=10, restore_best_weights=True),
            cb.ModelCheckpoint(str(path), save_best_only=True),
            cb.ReduceLROnPlateau(patience=4, factor=0.5, min_lr=1e-5),
        ],
    ).history
    vp = predict(model, v)
    cut = threshold(vy, vp)
    ranks = importance(model, v, vy, vp)
    bands = np.array([risk(p) for p in vp])
    validation_bands = {
        k: dict(
            count=int(sum(bands == k)),
            observed=float(vy[bands == k].mean()) if (bands == k).any() else None,
        )
        for k in RISKS
    }
    # Freeze all choices before scoring the newest period.
    t = scale(test, params)
    p = predict(model, t)
    baselines = {"Majority": scores(ty, np.full(len(ty), float(y.mean())), 0.5)}
    for name, n in [("Logistic regression", len(FEATURES)), ("Recency logistic", 1)]:
        logit = LogisticRegression(max_iter=500).fit(x[:, :n], y)
        baseline_cut = threshold(vy, logit.predict_proba(v[:, :n])[:, 1])
        baselines[name] = scores(ty, logit.predict_proba(t[:, :n])[:, 1], baseline_cut)
    report = scores(ty, p, cut)
    print(report, baselines, validation_bands)
    report.update(
        validation=scores(vy, vp, cut),
        validation_bands=validation_bands,
        importance=ranks,
        baselines=baselines,
        curves=curves(ty, p),
        trends=[
            dict(
                date=str(day.date()),
                rate=group.churn.mean(),
                count=len(group),
                churned=int(group.churn.sum()),
            )
            for part in [train, val, test]
            for day, group in part.groupby("reference")
        ],
    )
    meta = dict(
        model_version=VERSION,
        training_date=datetime.now(UTC).isoformat(),
        dataset_version={
            file.name: digest(file)
            for file in (CUSTOMERS_PATH, TRANSACTIONS_PATH, DATA_PATH)
        },
        python_version=platform.python_version(),
        tensorflow_version=tf.__version__,
        prediction_horizon_days=HORIZON,
        feature_count=len(FEATURES),
        epochs=len(history["loss"]),
        best_epoch=int(np.argmin(history["val_loss"])) + 1,
        classification_threshold=cut,
        risk_thresholds=BANDS,
        training=describe(train),
        validation_set=describe(val),
        testing=describe(test),
        unique_customers=len(
            set(train.customer_id) | set(val.customer_id) | set(test.customer_id)
        ),
    )

    def save(key, obj):
        (MODELS / f"churn_{key}.json").write_text(
            json.dumps(obj, indent=2, allow_nan=False), encoding="utf8"
        )

    np.savez(MODELS / "churn_scaler.npz", **params)
    save("features", FEATURES)
    save("metrics", report)
    save("training_history", history)
    meta["sha256"] = {
        k: digest(MODELS / ("churn_" + k))
        for k in (
            "model.keras",
            "scaler.npz",
            "features.json",
            "metrics.json",
            "training_history.json",
        )
    }
    save("metadata", meta)
    (MODELS / "MODEL.md").write_text(
        f"# Keras {VERSION}\n\nNo qualifying order in {HORIZON} days. "
        f"Trained {meta['training_date']} on {len(train)} synthetic examples. "
        f"Test ROC AUC {report['roc_auc']:.4f}. See ../../docs/MODEL_EVALUATION.md for limitations.\n",
        encoding="utf8",
    )


if __name__ == "__main__":
    train()
