# Evaluation and limitations

## What was measured

The **900 synthetic test reviews** use sentence frames 17–19. Training used frames 0–13 and validation used 14–16. Frames were assigned before fitting. The training vocabulary never adapts on validation, test or demonstration inputs. There are no duplicate normalized strings. A separate character four-gram TF-IDF audit found a maximum cross-partition cosine similarity of 0.778, below the test threshold of 0.90. Those audit features never enter the classifier.

The generator reuses rating-specific adjectives and closing phrases across partitions. Both the linear model and the neural model can exploit those strong clues. Product IDs and customers also recur across partitions. This experiment measures generalization to new synthetic sentence structures. It provides no evidence of accuracy on new stores, future dates, real writing or unseen products. The sample deliberately exposes this issue for teaching.

| Split | Reviews | Negative / neutral / positive | Actual stars 1 through 5 |
|---|---:|---|---|
| Training | 4,200 | 1,185 / 771 / 2,244 | 535 / 650 / 771 / 1,080 / 1,164 |
| Validation | 900 | 268 / 140 / 492 | 118 / 150 / 140 / 241 / 251 |
| Test | 900 | 259 / 148 / 493 | 114 / 145 / 148 / 237 / 256 |

The dense network reached 97.56% validation sentiment accuracy, 96.44% exact rating accuracy and 0.0756 stars MAE. The BiLSTM reached 95.33%, 92.67% and 0.1267 respectively. Dense pooling was retained for its higher validation accuracy and lower inference cost. The comparison run emitted Keras mask-propagation warnings at the recurrent layers. Treat its figures as specific to this recorded configuration. The deployed network uses masked averaging.

## Test results

| Method | Sentiment accuracy | Macro precision | Macro recall | Macro F1 | Exact stars | MAE | Fit seconds | Batch ms per review |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Majority | 54.78% | .183 | .333 | .236 | 28.44% | 1.582 | <.001 | <.001 |
| TF-IDF logistic | 100% | 1 | 1 | 1 | 100% | 0 | .284 | .0167 |
| Embedding + Dense | 100% | 1 | 1 | 1 | 100% | 0 | 10.008 | .0438 |
| Bidirectional LSTM | 95.33% | .927 | .965 | .941 | 84.78% | .204 | 11.082 | .2416 |

These are single-run timings on this computer, averaged over one 900-row inference batch. They exclude web requests, cold model loading and explanation probes. The linear baseline tied the deployed model on this test at lower cost. The neural network serves the requested embedding and multitask learning demonstrations.

The saved model's weighted sentiment F1 was 1.000. Every test class for both outputs had precision, recall and F1 of 1.000. Rating RMSE was 0 stars and within-one accuracy was 100%. There are no mistaken rows in this particular holdout. The [raw report](../backend/models/reviews/review_metrics.json) includes per-class support, confusion matrices and five equal-count calibration bins for each output. Mean confidence in the five sentiment groups ranged from 99.873% to 100% rounded. Each group contained 180 correct predictions. This narrow range cannot establish good calibration on difficult language.

### Confusion matrices

Rows are recorded labels. Columns are predicted labels. The sentiment order is negative, neutral, positive. The rating order is one through five.

```text
259   0   0
  0 148   0
  0   0 493

114   0   0   0   0
  0 145   0   0   0
  0   0 148   0   0
  0   0   0 237   0
  0   0   0   0 256
```

## Independent examples

The following are direct predictions from the saved model for the six **Try Demo** inputs. Confidence is rounded. The human comparison maps the mixed example to neutral for this exercise only.

| Example | Human interpretation | Prediction | Sentiment confidence | Stars | Rating confidence |
|---|---|---|---:|---:|---:|
| Love this phone | Positive | Positive | 99.9964% | 5 | 100.00% |
| Stopped working | Negative | Negative | 99.9948% | 1 | 99.90% |
| Average product | Neutral | Neutral | 99.9988% | 3 | 100.00% |
| Laptop with weak battery and speakers | Mixed | Positive | 84.5291% | 5 | 95.24% |
| Actually not bad | Positive | Positive | 94.8779% | 5 | 75.75% |
| Fantastic service, still waiting | Negative | Negative | 63.4558% | 5 | 58.87% |

The two heads can disagree. The last review contains a phrase associated with excellent ratings and an implied complaint. The network has no explicit understanding of irony. The positive laptop result also shows why a high output probability should not be treated as a guarantee.

The eight additional [test prompts](../backend/tests/test_reviews.py) produced these results in the order supplied.

| Topic | Human sentiment | Model sentiment | Stars |
|---|---|---|---:|
| Excellent camera and battery | Positive | Positive | 5 |
| Lightweight laptop | Positive | Positive | 5 |
| Works as described | Neutral | Neutral | 3 |
| Battery drains quickly | Negative | Negative | 1 |
| Worst purchase | Negative | Negative | 1 |
| Mixed phone experience | Mixed / neutral | Neutral | 3 |
| Expected bad, actually good | Positive | Negative | 2 |
| Sarcastic headphone failure | Negative | Neutral | 1 |

Use these examples for error analysis only. A stronger next experiment needs independently annotated, licensed real reviews, a time-based or product-grouped test, and fresh calibration data.

## Reading the metrics

- Accuracy divides correct labels by total cases. A majority predictor can obtain respectable accuracy by ignoring minority classes.
- Precision divides true positives by all predictions of a class. Recall divides true positives by all recorded members of that class.
- F1 is their harmonic mean. Macro F1 gives each class equal weight. Weighted F1 weights each class by the number of actual examples.
- MAE averages absolute star differences. RMSE squares errors, averages them and takes the square root. Within-one accuracy accepts differences of zero or one.
- Confidence is the winning softmax score on one input. Calibration compares such scores to observed correctness across many examples.
- Underfitting produces weak training and validation performance. Overfitting can show up when training loss continues falling while validation loss rises. Here the minimum validation loss was at epoch 5, and training ended at epoch 10. Restoring the best weights limits that effect.
- Leakage occurs when targets or information from evaluation examples influences fitting. The model consumes only token IDs. Grouped frames, training-only vocabularies, separate demo inputs and explicit checks protect the experiment. Shared synthetic wording remains a source of optimism.
