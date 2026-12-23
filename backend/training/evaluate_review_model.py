"""Evaluate the frozen review model against unseen sentence frames."""

import json

import numpy as np
from sklearn.metrics import classification_report, confusion_matrix

from backend.services.review_model import predict, restore
from backend.services.review_text import LABELS, STARS, load


def evaluate(frame, probabilities):
    result = {}
    for task, names in [("sentiment", LABELS), ("rating", STARS)]:
        truth = frame[task + "_encoded"].to_numpy()
        p = probabilities[task]
        guesses, confidence = p.argmax(1), p.max(1)
        labels = list(range(len(names)))
        report = classification_report(
            truth,
            guesses,
            labels=labels,
            target_names=names,
            output_dict=True,
            zero_division=0,
        )
        report["matrix"] = confusion_matrix(truth, guesses, labels=labels).tolist()
        # Reliability compares the winning probability with empirical correctness.
        report["calibration"] = []
        for bucket in np.array_split(np.argsort(confidence), 5):
            report["calibration"].append(
                [
                    float(confidence[bucket].mean()),
                    float((guesses[bucket] == truth[bucket]).mean()),
                ]
            )
        if task == "rating":
            diff = np.abs(truth - guesses)
            report.update(
                mae=float(diff.mean()),
                rmse=float(np.sqrt(np.mean(diff**2))),
                within_one=float((diff <= 1).mean()),
            )
        result[task] = report
    return result


if __name__ == "__main__":
    model, vector, meta = restore()
    test = load()[0].query("split == 'test'")
    print(
        json.dumps(
            evaluate(test, predict(model, vector(test.cleaned_review.tolist()))),
            indent=2,
        )
    )
