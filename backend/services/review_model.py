"""Small shared text encoder with independently normalized class heads."""

import json

import numpy as np

from backend.services.churn_model import tensorflow
from backend.services.review_text import LIMIT, MODELS


def vectorizer(vocab=None):
    # Zero is padding. One is the unknown word ID. Bigrams preserve local order.
    return tensorflow().keras.layers.TextVectorization(
        standardize=None,
        max_tokens=20000,
        ngrams=2,
        output_mode="int",
        output_sequence_length=LIMIT,
        vocabulary=vocab,
    )


def build(size):
    k = tensorflow().keras
    inputs = k.Input((LIMIT,), dtype="int32", name="tokens")
    x = k.layers.Embedding(size, 128, mask_zero=True, name="embedding")(inputs)
    x = k.layers.GlobalAveragePooling1D()(x)
    for units, rate in [(128, 0.30), (64, 0.20)]:
        x = k.layers.Dense(units, activation="relu")(x)
        x = k.layers.Dropout(rate)(x)
    heads = {
        name: k.layers.Dense(n, activation="softmax", name=name)(x)
        for name, n in [("sentiment", 3), ("rating", 5)]
    }
    model = k.Model(inputs, heads)
    model.compile(
        optimizer=k.optimizers.Adam(0.001),
        loss={key: "sparse_categorical_crossentropy" for key in heads},
        metrics={key: ["accuracy"] for key in heads},
    )
    return model


def read(name, folder=MODELS):
    return json.loads((folder / f"review_{name}.json").read_text(encoding="utf8"))


def restore(folder=MODELS):
    vocab = read("vocabulary", folder)
    meta = read("metadata", folder)
    model = tensorflow().keras.models.load_model(
        folder / "review_model.keras", compile=False
    )
    if (
        meta["sequence_length"] != LIMIT
        or meta["ngrams"] != 2
        or model.input_shape[-1] != LIMIT
        or len(vocab) != meta["vocabulary_size"]
        or model.get_layer("embedding").input_dim != len(vocab)
    ):
        raise ValueError("Incompatible review model configuration")
    return model, vectorizer(vocab), meta


def predict(model, ids):
    """Convert both tensors to validated, batch-first NumPy probability matrices."""
    result = model(ids, training=False)
    out = {}
    for key, n in [("rating", 5), ("sentiment", 3)]:
        p = result[key].numpy().astype(float)
        if (
            p.shape != (len(ids), n)
            or not np.isfinite(p).all()
            or not np.allclose(p.sum(1), 1)
        ):
            raise ValueError("Invalid model output")
        out[key] = p
    return out
