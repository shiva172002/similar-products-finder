"""Evaluate saved weights without fitting another network."""

import json

import numpy as np
from sklearn import metrics as m
from sklearn.calibration import calibration_curve

from backend.churn_config import MODELS, THRESHOLD
from backend.services.churn_features import splits
from backend.services.churn_model import load, predict
from backend.services.churn_preprocessing import scale


def threshold(y, p):
    if THRESHOLD is not None:
        return THRESHOLD
    precision, recall, cuts = m.precision_recall_curve(y, p)
    f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-12)
    return float(cuts[np.argmax(f1[:-1])])


def scores(y, p, cut):
    labels = p >= cut
    tn, fp, fn, tp = m.confusion_matrix(y, labels, labels=[0, 1]).ravel().tolist()
    return dict(
        threshold=cut,
        accuracy=m.accuracy_score(y, labels),
        precision=m.precision_score(y, labels, zero_division=0),
        recall=m.recall_score(y, labels),
        f1=m.f1_score(y, labels),
        roc_auc=m.roc_auc_score(y, p),
        pr_auc=m.average_precision_score(y, p),
        brier=m.brier_score_loss(y, p),
        confusion_matrix=dict(tn=tn, fp=fp, fn=fn, tp=tp),
    )


def curves(y, p):
    def points(a, b):
        idx = np.unique(np.linspace(0, len(a) - 1, min(300, len(a)), dtype=int))
        return [dict(x=float(a[i]), y=float(b[i])) for i in idx]

    fpr, tpr, _ = m.roc_curve(y, p)
    precision, recall, _ = m.precision_recall_curve(y, p)
    observed, expected = calibration_curve(y, p, n_bins=10, strategy="uniform")
    return dict(
        roc=points(fpr, tpr),
        pr=points(recall, precision),
        calibration=points(expected, observed),
    )


if __name__ == "__main__":
    model, params, report = load(MODELS)
    _, _, test = splits()
    print(
        json.dumps(
            scores(
                test.churn, predict(model, scale(test, params)), report["threshold"]
            ),
            indent=2,
        )
    )
