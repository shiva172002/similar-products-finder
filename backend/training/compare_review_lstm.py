"""Optional slower benchmark. This does not replace the deployed encoder."""

from time import perf_counter

from backend.services.review_model import predict, read
from backend.training.evaluate_review_model import evaluate
from backend.training.train_review_model import SEED, load, save, targets, tensorflow


def compare():
    tf = tensorflow()
    k = tf.keras
    k.utils.set_random_seed(SEED)
    df, _ = load()
    train, val, test = [df[df.split == s] for s in ["train", "validation", "test"]]
    start = perf_counter()
    vec = k.layers.TextVectorization(standardize=None, output_sequence_length=32)
    vec.adapt(tf.constant(train.cleaned_review.tolist()))
    encode = lambda part: vec(tf.constant(part.cleaned_review.tolist())).numpy()
    inputs = k.Input((32,), dtype="int32")
    x = k.layers.Embedding(vec.vocabulary_size(), 64, mask_zero=True)(inputs)
    x = k.layers.Bidirectional(k.layers.LSTM(24))(x)
    x = k.layers.Dense(64, activation="relu")(x)
    x = k.layers.Dropout(0.3)(x)
    out = {
        key: k.layers.Dense(n, activation="softmax", name=key)(x)
        for key, n in [("sentiment", 3), ("rating", 5)]
    }
    model = k.Model(inputs, out)
    model.compile(
        optimizer="adam", loss={key: "sparse_categorical_crossentropy" for key in out}
    )
    model.fit(
        encode(train),
        targets(train),
        batch_size=64,
        epochs=20,
        verbose=2,
        validation_data=(encode(val), targets(val)),
        callbacks=[k.callbacks.EarlyStopping(patience=4, restore_best_weights=True)],
    )
    duration = perf_counter() - start
    validation = evaluate(val, predict(model, encode(val)))
    start = perf_counter()
    p = predict(model, encode(test))
    elapsed = perf_counter() - start
    report = read("metrics")
    report["comparison"]["BiLSTM"] = dict(
        train_seconds=duration,
        ms_per_review=elapsed * 1000 / len(test),
        validation=validation,
        **evaluate(test, p),
    )
    save("metrics", report)


if __name__ == "__main__":
    compare()
