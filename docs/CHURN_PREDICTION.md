# Customer Churn Prediction

A buyer can look valuable in a historical report and still stop ordering. This module estimates the chance of **no qualifying purchase over the next 60 days**. Use it to explore who merits a review and what to ask them. An absence of purchases is an operational definition of churn. It does not imply a permanent departure.

## How the three questions fit together

| Question | Learning task | Evidence |
| --- | --- | --- |
| What resembles this product? | Content-based recommendation | Cosine similarity of weighted product attributes |
| Which group describes this buyer today? | Unsupervised clustering | K-Means finds neighbours in scaled RFM space without outcome labels |
| Will this active buyer stop ordering? | Supervised binary classification | A network learns from past snapshots with observed future outcomes |

### 1 · Application architecture

```mermaid
flowchart TB
  Browser[HTML and Vanilla JS] --> App[One FastAPI application]
  App --> Products[Products and comparison]
  App --> Segments[Customers and segments]
  App --> Churn[Churn router]
  CSV[Local CSV files] --> Cleaner[Pandas validation]
  Cleaner --> Products
  Cleaner --> Segments
  Segments --> Snapshot[Shared cleaned snapshot]
  Snapshot --> Churn
  Cleaner --> Offline[Offline training]
  Offline --> Bundle[Keras and NumPy artifacts]
  Bundle --> Churn
```

### 2 · Prediction workflow

```mermaid
flowchart LR
  History --> Eligible{Active in 60 days?}
  Eligible -- No --> Status[Inactive or no history]
  Eligible -- Yes --> Features[As-of features]
  Features --> Scaling --> Network --> Probability
  Probability --> Band[Risk band]
  Probability --> Flag[Validation cutoff]
  Band --> Review[Manual review]
```

## Data and timing

The original 1,248 synthetic accounts and 12,497 transaction lines span 18 December 2024 through 17 December 2026. No new customers or labels were generated. The 40 retained dates yield 20,541 eligible customer snapshots from 1,025 distinct buyers. These observations share customers and purchase windows.

Use the existing cleaner for dates, customer and product membership, currency consistency, deduplication and registration checks. It excludes inconsistent orders. A qualifying line has positive net value after refunds and is not cancelled. Sum valid lines and count the order ID once. **Time assumption** — the demo has no refund or status event timestamps. It treats each order's recorded status and refunds as known on its order date. Real deployment needs an as-of event ledger to exclude later adjustments.

For date D use the 180 dates D−179 through D, including D. At least one net purchase must fall in D−59 through D. New accounts can qualify after one purchase. Account age uses registration even if earlier. If the source covers less than 180 days, otherwise eligible buyers are marked Insufficient History. Older buyers without a recent purchase are Already Inactive. Accounts with zero purchases in the dataset are No Purchase History.

For D = 30 June 2026 the observation starts 2 January and the target covers 1 July through 29 August. For the current snapshot the forecast covers 18 December 2026 through 15 February 2027. Its outcomes are unknown. No current score is used as a training label.

### 3 · Customer feature engineering

```mermaid
flowchart TD
  Lines[Clean lines through D] --> Attempts[All order attempts]
  Lines --> Net[Qualifying lines]
  Attempts --> Refunds[Refund fraction]
  Net --> Basket[Products and categories]
  Net --> Orders[Sum by order ID]
  Orders --> Windows[7 to 180 day windows]
  Orders --> Gaps[Intervals and recency]
  Windows --> Trends[Compare two 30-day windows]
  Refunds --> Schema[Ten inputs]
  Trends --> Schema
  Gaps --> Schema
  Windows --> Schema
  Registration --> Schema
  Basket --> Diagnostics
```

### 4 · Label creation

```mermaid
flowchart TD
  Date[Reference date D] --> Complete{D plus horizon observed?}
  Complete -- No --> Skip[Exclude from training]
  Complete -- Yes --> Active{Recent qualifying order?}
  Active -- No --> Skip
  Active -- Yes --> Freeze[Freeze features at D]
  Freeze --> Next{Purchase after D through horizon?}
  Next -- Yes --> Retain[Label 0]
  Next -- No --> Churn[Label 1]
```

## Understanding the network

An artificial neural network learns combinations of inputs. Each neuron computes a weighted sum plus a bias. Weights change how strongly inputs matter and the bias sets an offset. For example, inputs 2 and 1 with weights 0.4 and −0.5 and bias 0.1 give 0.4. ReLU returns max(0, score). Multiple hidden layers can learn non-linear relationships, which makes this deep learning.

### 5 · Trained architecture

```mermaid
flowchart LR
  Input[10 scaled inputs] --> A[64 ReLU] --> D[Dropout 30%] --> B[32 ReLU] --> E[Dropout 20%] --> C[16 ReLU] --> Output[1 sigmoid]
```

Forward propagation passes data from input through hidden layers to output. The output sigmoid 1 / (1 + exp(−z)) maps any finite score to a probability between zero and one. At z = 0 the result is 0.5. The educational canvas illustrates this path using representative nodes. Only the final probability comes from the actual prediction.

Binary cross-entropy, −y log(p) − (1−y) log(1−p), penalises confident errors. For a churned buyer at p = 0.8 the loss is about 0.223. Backpropagation applies the chain rule to find how each parameter changes the loss. Gradient descent takes small steps downhill. Adam uses running estimates of gradients and squared gradients to adapt the step per parameter.

An epoch visits the training set once. Each batch of up to 32 rows produces one update. Dropout temporarily masks units to discourage reliance on just one route. At inference dropout is disabled. The initial learning rate is 0.001. Four stagnant validation-loss epochs halve it. Early stopping waits ten stagnant epochs and restores the best weights within a 100-epoch limit. Seed 42 and deterministic TensorFlow operations aid repeatability. Floating-point results can depend on hardware.

### 6 · Training lifecycle

```mermaid
flowchart LR
  Snapshots --> Split[Purged time split]
  Split --> Train[Train only scaling and fitting]
  Train --> Validation[Monitor validation loss]
  Validation --> Restore[Restore best epoch]
  Restore --> Threshold[Choose validation F1 cutoff]
  Threshold --> Test[Evaluate newest examples]
  Test --> Save[Publish bundle and report]
```

Saving the Keras model stores its architecture and learned weights. The NPZ stores transformations. Loading reuses them without optimisation. Inference is just a forward pass. Refresh predictions recomputes scores on the current in-memory segmentation snapshot. To import changed CSVs refresh segmentation first. Restart after replacing a model bundle.

### 7 · FastAPI lifecycle

```mermaid
sequenceDiagram
  participant UI
  participant API
  participant Cache
  participant Keras
  UI->>API: POST /churn/predict
  API->>API: Validate ID or all ten fields
  API->>Cache: Ensure compatible bundle and current snapshot
  Cache->>Keras: Score eligible rows once per snapshot
  API->>Keras: Score original and median perturbations
  Keras-->>API: Probabilities
  API-->>UI: Estimate, sensitivity and suggested actions
```

Ineligible IDs return status without scores. The server loads TensorFlow on first use and validates bundle checksums, version, horizon and schema. A missing or incompatible bundle yields HTTP 503. Other modules remain accessible. Only load locally trusted artifacts. Checksums detect mismatches and provide no authentication.

### 8 · Retention workflow

```mermaid
flowchart LR
  Estimate --> Band --> Rules
  Segment --> Rules
  Trends --> Rules
  Rules --> Actions[Suggested outreach]
  Purchases --> Matches[Similar products]
  Matches --> Actions
  Actions --> Human[Manual review]
```

### 9 · Integration between models

```mermaid
flowchart TD
  Catalogue --> Similarity[Cosine similarity]
  Orders --> RFM --> Clusters[K-Means]
  Orders --> Behaviour[Past-window features] --> ANN[TensorFlow]
  Orders --> Latest[Last qualifying item] --> Similarity
  Similarity --> Page[Individual analysis]
  Clusters --> Page
  ANN --> Page
  Page --> Assistant[Analytics assistant]
```

The network never receives cluster IDs or future segments. The shopping assistant has no analytics callback. The local demo has no login or access control. Keep the server on loopback and use synthetic data only.

Read [features](CHURN_FEATURES.md), [evaluation](MODEL_EVALUATION.md), [retention](RETENTION_STRATEGIES.md) and [Windows commands](../README.md#customer-churn-prediction).
