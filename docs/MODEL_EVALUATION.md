# Model evaluation · v1.0

**Use this model for learning.** On the latest period, recency alone ranked customers better than the neural network. The network produced 2,394 false alarms. Automation or financial planning based on these estimates would require substantially better evidence.

## Chronological validation

| Reference dates, inclusive | Examples | Buyers | No order | Returned | No-order rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| Train, 15 Jun 2025 – 12 Mar 2026 | 13,551 | 792 | 2,989 | 10,562 | 22.06% |
| Validate, 11 May – 30 Jun 2026 | 3,542 | 749 | 1,075 | 2,467 | 30.35% |
| Test, 29 Aug – 18 Oct 2026 | 3,448 | 683 | 394 | 3,054 | 11.43% |

Generate one reference every ten days after 180 days of coverage. Omit snapshots without a complete future window. At each split remove five boundary dates so the last training label is observable by the first validation reference and the last validation label by the first test reference. For 90 days remove eight dates per boundary. Earlier purchases can legitimately be features for a later date. Future events never enter earlier features. Training statistics are fitted once on training rows. Customer IDs can repeat across dates, so the 20,541 examples are dependent. This tests later activity among returning customers. Performance on unrelated businesses or entirely new buyers is unknown.

Keep natural prevalence for probability estimation. Training has 2,989 positives. Weighting or oversampling changes the effective prior and would require calibration checks. Monitor minority-class PR-AUC and tune the flag threshold on validation F1. No test outcomes contributed to model or threshold selection.

## Test results

| Model | Cutoff | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC | Brier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| TensorFlow | .16984 | .2854 | .1192 | .8223 | .2082 | .5427 | .1317 | .1207 |
| Majority | .50000 | .8857 | 0 | 0 | 0 | .5000 | .1143 | .1125 |
| Logistic regression | .15668 | .2178 | .1173 | .8959 | .2075 | .6017 | .1572 | .1183 |
| Recency logistic | .20271 | .3782 | .1289 | .7716 | .2209 | .6058 | .1683 | .1109 |

The majority baseline assigns the training prevalence to everyone and always predicts return. Its high accuracy misses all churn events. Both logistic models use the same splits, preprocessing and validation F1 criterion. The recency baseline uses only days since last purchase.

| Actual outcome | Predicted return | Predicted inactivity |
| --- | ---: | ---: |
| Returned | TN 660 | FP 2,394 |
| Inactive | FN 70 | TP 324 |

- Accuracy = (TP+TN)/N, the overall correct fraction.
- Precision = TP/(TP+FP). Only 324 of 2,718 flagged examples became inactive. Precision is reported as zero when no one is flagged.
- Recall = TP/(TP+FN). The network found 324 of 394 inactivity events.
- F1 = 2 × precision × recall / (precision + recall). Maximising this on validation prioritised recall at a low threshold. Even a Low Risk customer can cross the binary cutoff.
- ROC-AUC compares churn-versus-return ranking over thresholds. A value near 0.5 indicates weak discrimination. PR-AUC here uses average precision, weighting precision by increments in recall. The prevalence reference is 0.1143. Keras training history uses its own threshold-based PR approximation and accuracy at 0.5.
- Brier = mean of (probability − outcome)². Lower is better. The calibration plot compares mean probability against observed frequency in ten equal-width bins, omitting empty bins. A point below the diagonal indicates overestimation. Brier combines discrimination and calibration effects. The network scored worse than a constant prevalence forecast.

## Reading the evidence

Validation ROC-AUC was 0.6048, average precision 0.4247 and F1 0.4777. In validation, Low had 2,838 examples with 26.36% observed churn, Medium 606 with 42.08%, High 98 with 73.47%, and Very High none. The ordering was useful there. The empty top band has no empirical support. The fall in prevalence and ranking quality on test makes these rates unreliable for future decisions.

Training stopped after 49 epochs and restored epoch 39 by minimum validation loss. Overfitting means learning details of training rows that fail to generalise. Underfitting means failing even on training examples. Here the gap between training and validation performance and weak out-of-time ranking call for checking drift, cohort composition and limited predictive signal. Dropout, early stopping and purged splits help but cannot solve distribution shifts.

Global importance is mean validation ROC-AUC loss after five shuffles per column. Average order value led at 0.0512. Correlated counts can share signal. Local sensitivity replaces one feature at a time with its training median and reports original minus perturbed risk in percentage points. Such changes may create implausible combinations. They are comparisons, not causal or additive contributions.

Next steps would be collecting time-stamped refund events, rolling validation across more seasons, comparing calibration methods on a separate period and choosing a contact threshold from measured costs. Preserve a fresh holdout for new decisions.

[Full metrics](../backend/models/churn_metrics.json) · [Epoch history](../backend/models/churn_training_history.json) · [Metadata and hashes](../backend/models/churn_metadata.json)
