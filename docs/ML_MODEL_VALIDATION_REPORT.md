# Model validation

| Module | Measured result | Interpretation |
|---|---|---|
| Recommendations | iPhone 15 and iPhone 15 Plus similarity 88.50% | Functional score verified by feature contribution and ranking tests. No relevance labels. |
| Segmentation | k=6, silhouette 0.52273, 1,196 buyers | Moderate separation in scaled RFM space. Labels are interpretations. |
| Churn | Held-out ROC-AUC 0.54265, PR-AUC 0.13172, precision 0.11921, recall 0.82234 | Limited ranking power and many false positives. The recency baseline is stronger on ROC-AUC. |
| Forecast | Product daily RMSE 5.45, 5.59, 5.68 units for 7, 14, 30 days | The 30-day LSTM RMSE is lower than the 7-day mean baseline of 6.36. This is synthetic data. |
| Reviews | Test accuracy 100% for both tasks, validation 97.56% sentiment and 96.44% rating | Synthetic sentence-generation vocabulary is shared. This does not establish field accuracy. |

Standalone churn, forecast and review evaluation commands ran against the bundled weights. No retraining or replacement was performed. Use [churn metrics](MODEL_EVALUATION.md), [sales evaluation](SALES_FORECASTING.md) and [review confusion matrices and examples](REVIEW_MODEL_EVALUATION.md).
