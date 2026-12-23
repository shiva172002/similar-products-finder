"""Train only on explicit invocation. No model training occurs on the web server."""

import itertools
import json
from collections import Counter
from datetime import UTC, datetime
from time import perf_counter

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

from backend.services.review_model import (
    build,
    predict,
    restore,
    tensorflow,
    vectorizer,
)
from backend.services.review_text import LABELS, LIMIT, MODELS, SEED, STARS, load
from backend.training.evaluate_review_model import evaluate


def save(key, value):
    (MODELS / f"review_{key}.json").write_text(
        json.dumps(value, indent=2), encoding="utf8"
    )


def describe(df, audit):
    words = Counter(" ".join(df.cleaned_review).split())
    audit.update(
        unique_words=len(words),
        common_words=words.most_common(25),
        min_words=int(df.length.min()),
        max_words=int(df.length.max()),
        average_words=float(df.length.mean()),
        average_rating=float(df.actual_rating.mean()),
        short=int((df.length < 3).sum()),
        long=int((df.length > LIMIT).sum()),
        customers=int(df.customer_id.nunique()),
        products=int(df.product_id.nunique()),
        months=df.review_date.str[:7].value_counts().to_dict(),
    )
    for key in [
        "product_name",
        "category",
        "brand",
        "template_id",
        "sentiment_label",
        "actual_rating",
    ]:
        audit[key] = df[key].value_counts().to_dict()
    for label, part in df.groupby("sentiment_label"):
        phrases = Counter()
        for text in part.cleaned_review:
            words = text.split()
            phrases.update(a + " " + b for a, b in itertools.pairwise(words))
        audit[label] = phrases.most_common(20)
    save("eda", audit)


def targets(frame):
    return {
        task: frame[task + "_encoded"].to_numpy(dtype=np.int32)
        for task in ["rating", "sentiment"]
    }


def train():
    tf = tensorflow()
    tf.keras.utils.set_random_seed(SEED)
    MODELS.mkdir(exist_ok=True)
    df, audit = load()
    describe(df, audit)
    train, val, test = [df[df.split == s] for s in ["train", "validation", "test"]]
    splits = {
        s: dict(
            total=len(part),
            **{k: np.bincount(v).tolist() for k, v in targets(part).items()},
        )
        for s, part in df.groupby("split")
    }
    print(splits, flush=True)
    start = perf_counter()
    vec = vectorizer()
    vec.adapt(tf.constant(train.cleaned_review.tolist()))
    vocab = vec.get_vocabulary()
    save("vocabulary", vocab)
    save("label_mapping", {"sentiment": LABELS, "rating": STARS})
    encode = lambda part: (
        vec(tf.constant(part.cleaned_review.tolist())).numpy().astype("int32")
    )
    x, vx = encode(train), encode(val)
    y = targets(train)
    assert x.shape == (len(train), LIMIT) and np.all(x[:, 0] > 0)
    model = build(len(vocab))
    cb = tf.keras.callbacks
    path = MODELS / "review_model.keras"
    # Square-root inverse frequency reduces imbalance without duplicating examples.
    weights = {}
    for key, labels in y.items():
        w = 1 / np.sqrt(np.bincount(labels)[labels])
        weights[key] = w / w.mean()
    history = model.fit(
        x,
        y,
        sample_weight=weights,
        validation_data=(vx, targets(val)),
        epochs=30,
        batch_size=32,
        verbose=2,
        callbacks=[
            cb.ModelCheckpoint(path, save_best_only=True),
            cb.EarlyStopping(patience=5, restore_best_weights=True),
            cb.ReduceLROnPlateau(patience=2, factor=0.5),
        ],
    ).history
    elapsed = perf_counter() - start
    save("training_history", history)
    meta = {
        "model_version": "1.0",
        "training_date": datetime.now(UTC).isoformat(),
        "dataset": "Synthetic order-linked reviews v1",
        "tensorflow": tf.__version__,
        "splits": splits,
        "vocabulary_size": len(vocab),
        "sequence_length": LIMIT,
        "ngrams": 2,
        "embedding": 128,
        "architecture": "Embedding 128 → masked mean → ReLU 128 / dropout 30% → ReLU 64 / dropout 20% → softmax 3 + 5",
        "parameters": model.count_params(),
        "epochs": len(history["loss"]),
        "best_epoch": int(np.argmin(history["val_loss"])) + 1,
    }
    save("metadata", meta)
    saved, _, _ = restore()
    before, after = predict(model, vx), predict(saved, vx)
    for key in y:
        np.testing.assert_allclose(before[key], after[key], atol=1e-6)
    metrics = {"validation": evaluate(val, after), "comparison": {}}

    def record(name, seconds, infer):
        start = perf_counter()
        p = infer()
        timing = (perf_counter() - start) * 1000 / len(test)
        metrics["comparison"][name] = dict(
            train_seconds=seconds, ms_per_review=timing, **evaluate(test, p)
        )
        return p

    p = record("Embedding", elapsed, lambda: predict(saved, encode(test)))
    metrics["mistakes"] = []
    for i, r in enumerate(test.itertuples()):
        s = LABELS[p["sentiment"][i].argmax()]
        stars = int(p["rating"][i].argmax()) + 1
        if s != r.sentiment_label or stars != r.actual_rating:
            metrics["mistakes"].append(
                [
                    r.review_text,
                    r.sentiment_label,
                    s,
                    r.actual_rating,
                    stars,
                    float(p["sentiment"][i].max()),
                ]
            )
            if len(metrics["mistakes"]) == 10:
                break
    start = perf_counter()
    priors = {k: np.bincount(v) / len(v) for k, v in y.items()}
    record(
        "Majority",
        perf_counter() - start,
        lambda: {k: np.tile(v, (len(test), 1)) for k, v in priors.items()},
    )
    start = perf_counter()
    tfidf = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
    tx = tfidf.fit_transform(train.cleaned_review)
    with threadpool_limits(limits=1):
        linear = {k: LogisticRegression(max_iter=400).fit(tx, v) for k, v in y.items()}

        def baseline():
            matrix = tfidf.transform(test.cleaned_review)
            return {k: m.predict_proba(matrix) for k, m in linear.items()}

        record("TF-IDF logistic", perf_counter() - start, baseline)
    save("metrics", metrics)
    print(meta, flush=True)


if __name__ == "__main__":
    train()
