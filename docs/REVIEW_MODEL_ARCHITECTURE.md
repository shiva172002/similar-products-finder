# Review model architecture

## Shared neural network

```mermaid
flowchart TD
  IDs[128 integer IDs] --> E[Embedding 3753 by 128]
  E --> P[GlobalAveragePooling1D with padding mask]
  P --> A[Dense 128 ReLU] --> D[Dropout 30 percent]
  D --> B[Dense 64 ReLU] --> F[Dropout 20 percent]
  F --> S[Softmax for three sentiments]
  F --> R[Softmax for five stars]
```

The model contains 505,672 trainable parameters. The embedding accounts for 480,384. Masked global average pooling turns a variable number of nonzero IDs into a fixed vector. A dense layer learns weighted combinations plus biases. ReLU replaces negative activations with zero. Dropout temporarily removes a random subset of activations while fitting. Inference disables dropout.

Multiclass classification chooses one label from a set. Each softmax converts its scores to nonnegative probabilities summing to one. Multitask learning shares the first layers between two classification tasks. A label of 0 means negative for sentiment and one star for rating. At inference add one to the winning rating index.

The most probable star and the expected rating answer different questions. The first uses argmax. The expected rating sums star value times probability. A 50–50 split between one and five has an expected value of three even when the model gives three stars zero probability. The API also groups the five probabilities into 1–2, 3 and 4–5. This consistent alternative may disagree with the separate sentiment head. The UI flags a mismatch between the winning classes.

## Training lifecycle

```mermaid
flowchart LR
  Orders --> Generate[Seed 42 generator] --> Audit[Clean and inspect]
  Audit --> Partition[Group by sentence frame]
  Partition --> Train[4200 training]
  Partition --> Val[900 validation]
  Partition --> Test[900 test]
  Train --> Vocabulary --> Fit[Adam and two losses]
  Val --> Select[Lowest validation loss]
  Fit --> Select --> Save[Keras checkpoint and JSON]
  Save --> Reload[Restore and compare outputs]
  Reload --> Evaluate
  Test --> Evaluate --> Report
```

Each sparse categorical cross-entropy loss uses the negative log probability assigned to the correct integer class. Training uses inverse square-root frequency weights normalized to mean one per task. The two losses are summed. Adam begins at 0.001. Mini-batches contain 32 reviews. A plateau of two epochs halves the learning rate. Five epochs without improvement stop training, with a maximum of 30 epochs. The best checkpoint was epoch 5 of 10.

The Keras file accepts integer tensors. The separately saved ordered vocabulary reconstructs TextVectorization once. This avoids adapting to live traffic. Keep all seven files under backend/models/reviews together. The training command writes only that bundle. Restart the process after changing files. Server startup and uploads never initiate training.

The optional recurrent comparison uses a 64-dimensional word embedding and a bidirectional long short-term memory layer with 24 units per direction. LSTM gates can retain earlier context. A reverse pass adds later context. A dense mean encoder with bigrams can distinguish “good” from “not good” but struggles with long reversals such as “not as bad as expected”. The comparison uses 32 unigram positions, the same frame partitions, and a different training budget. It is a model comparison, not an isolated experiment on one layer. The recurrent weights are benchmark-only and are not served.

For an interview, trace a single review from the FastAPI request through the normalized text, saved vocabulary, masked mean and two outputs. Then explain what evidence would be needed to deploy it on a different store.
