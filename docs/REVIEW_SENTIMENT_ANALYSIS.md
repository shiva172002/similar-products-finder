# Review Intelligence

## Classroom walkthrough

Open [Review Intelligence](http://127.0.0.1:8000/review-analysis) after starting the application. Sign in with the local administrator. Start in **Try Demo**, run all six examples and open the laptop example. Ask students whether an excellent processor compensates for disappointing speakers. In **NLP Insights**, replace “excellent” with “poor” and see which token IDs, scores and explanations change. The default example is a starting point. The model can disagree with your reading.

Sentiment classification estimates the tone of a written review. Star classification estimates which of five discrete scores the writer might select. The customer’s actual rating is a label during training. At inference the encoder receives text alone. Neither the customer ID nor the product ID is an input feature.

## Application architecture

```mermaid
flowchart LR
  Shopper --> Storefront
  Admin --> Login --> Dashboards
  Storefront --> API[FastAPI]
  Dashboards --> API
  API --> Catalog[Product recommendations]
  API --> Gate[Admin session check]
  Gate --> Segments[RFM and K-Means]
  Gate --> Churn[Dense churn classifier]
  Gate --> Sales[Sales LSTM]
  Gate --> Reviews[Review Intelligence]
  API --> Anonymous[Product review aggregates]
  Anonymous --> Engine[Cached review encoder]
  Reviews --> Engine
  Engine --> Files[CSV and Keras bundle]
```

## Connections between modules

```mermaid
flowchart TD
  Products -->|product ID| Reviews
  Orders -->|completed purchase| Reviews
  Orders --> RFM --> Segments
  Orders --> Snapshots --> Churn
  Reviews -->|customer ID| Join[Feedback and risk]
  Segments --> Join
  Churn --> Join
  Products --> Similarity --> Candidates[20 closest matches]
  Reviews --> Means[Mean actual stars]
  Candidates --> Alternatives
  Means --> Alternatives
  Products -->|same catalog IDs| Sales[Sales dashboard]
  History[Independent sales history] --> Sales
```

## Data and interpretation

[The generator](../tools/generate_reviews.py) creates original English synthetic material with seed 42. No third-party review corpus, scraping, cloud service or additional data license was used. Product and customer fields come from the existing project fixtures. The generated sample accompanies the project. No external redistribution rights are asserted for third-party brand assets.

The sample covers 6,000 unique reviews from 1,074 customers across 150 products and ten categories. Each review uses a distinct completed customer–product purchase pair. The date falls between purchase and the fixed snapshot. All verified-purchase flags refer to simulated orders. The writing generator combines 20 sentence frames, product attributes, brand names, opinions, occasional contrasting clauses, spelling variants, capitalization, punctuation and emoji. Product-specific sampling shifts rating frequencies. This deliberately simplified process can produce awkward wording and unrealistic associations.

The supplied sentiment is rating-derived. Stars 1 and 2 are negative, 3 is neutral and 4 and 5 are positive. A mixed review can therefore be labelled positive. The recorded stars in this dataset differ from the pre-existing catalog rating. The generator never updates products, customers, transactions or sales.

[Exploration results](../backend/models/reviews/review_eda.json) contain counts by month, brand, product, template, rating and class, word frequencies and common phrases. Cleaned reviews range from 4 to 26 words with a mean of 14.08. The corpus has 329 distinct words. There are 767 one-star, 945 two-star, 1,059 three-star, 1,558 four-star and 1,671 five-star reviews. The data audit found no missing fields, invalid ratings or duplicate normalized reviews.

## Dashboard rules

- Overview counts the sentiment head’s predictions, including rows seen during training. It describes the loaded dataset. The performance tab evaluates only the test partition.
- Last 7, 30 and 90 days end on the latest stored review date. Apply a custom date range for a different period. Choose a doughnut slice to explore the corresponding reviews.
- Rankings require ten reviews within the filter. The attention list requires at least 35% predicted negative. These are transparent demo thresholds. Compare counts before ranking small samples.
- Complaint counts mean a feature appeared in a negative review. A specific clause might praise it. The product view lists frequent phrases and recent reviews. Better-rated alternatives take the first five higher review means among the original top 20 similarity matches, keeping their similarity order.
- Segment breakdowns join by customer ID. The follow-up queue includes customers with a negative review and high or very high risk, high-value status or repeated negative feedback. It shows their latest negative entry. A churn estimate concerns future inactivity, whereas sentiment concerns a past review. No causal effect is inferred. No marketing messages are sent.
- The storefront shows anonymized counts and frequent phrases from the synthetic sample. Raw review histories, model tools, the review chatbot and CSV exports are admin functions. Never replace this classroom data with sensitive records.

## Prediction workflow

```mermaid
flowchart LR
  Text --> Normalize --> Vocabulary --> IDs --> Embedding --> Pool --> Dense
  Dense --> Sentiment
  Dense --> Stars
  Normalize --> Keywords
  Text --> Clauses --> Aspects
  Sentiment --> Report
  Stars --> Report
  Keywords --> Report
  Aspects --> Report
```

## Single review

```mermaid
sequenceDiagram
  participant UI as Analyzer
  participant API as FastAPI
  participant ML as Cached model
  UI->>API: POST /reviews/analyze
  API->>API: Check session, fields and known words
  API->>ML: Cleaned review IDs
  ML-->>API: Two probability distributions
  API->>ML: Clause and removal probes
  ML-->>API: Changes in probabilities
  API-->>UI: Prediction, tokens, aspects and explanations
```

Live analysis waits 800 ms after the last edit. The UI ignores stale results. The server accepts up to 3,000 characters, requires two normalized words, at least one known content word and at least 25% vocabulary coverage over the first 128 words. This check is a heuristic. Mixed-language text can pass. Input text is escaped for display. The server does not persist entered reviews.

## Batch workflow

```mermaid
flowchart LR
  Paste --> Validate
  CSV --> Preview --> Mapping --> Validate
  Validate -->|valid| Batch[Batch inference]
  Validate -->|invalid or repeated| Errors
  Batch --> Summary
  Errors --> Summary
  Summary --> Export[Local CSV download]
```

For CSV, use UTF-8 with a header, up to 100 records and a 512 KiB request limit. Start with **Download sample CSV**. Select the review column. Optional fields are review_id, actual_rating, product_id, review_title and customer_id. Unknown columns are ignored. Invalid CSV rows are reported when some rows are usable. An entirely invalid batch or malformed JSON request is rejected. Batch exports quote cells and prefix potentially executable spreadsheet values. Uploads never retrain the model or modify the source file.

## HTTP lifecycle

```mermaid
flowchart TD
  Request --> Permission{Public or authenticated?}
  Permission -->|No| Reject[Login redirect or 401]
  Permission -->|Yes| Validate[Validate request]
  Validate -->|Invalid| Error[4xx]
  Validate -->|Valid| Cache{Bundle loaded?}
  Cache -->|No| Read[Read local artifacts once]
  Read -->|Unavailable| Retry[503 for review request]
  Read -->|Ready| Service
  Cache -->|Yes| Service
  Service --> JSON --> Browser
```

| Method and path | Purpose |
|---|---|
| POST /reviews/analyze | Single review with explanations |
| POST /reviews/batch-summary | JSON list in the reviews field |
| POST /reviews/upload | Raw text/csv or one multipart CSV. Use preview=true or column=comment |
| GET /reviews | Search, sort, filter, page and page_size up to 200 |
| GET /reviews/summary and /reviews/analytics | Counts, product groups, brands, categories and trends |
| GET /reviews/keywords | Frequent words, pairs and aspects |
| GET /reviews/model-metrics | Training details, evaluation and comparisons |
| GET /reviews/product/{product_id} | Product feedback and recent reviews |
| GET /reviews/customer/{customer_id} | History, segment and available churn estimate |
| GET /reviews/feedback-risk | Customer follow-up queue |
| GET /reviews/{review_id} | Stored review details and explanation |
| GET /health?include_reviews=true | Admin model and dataset health |
| GET /products/{product_id}/review-summary | Public aggregate |
| GET /products/{product_id}/review-alternatives | Public comparison candidates |

Example after creating the README PowerShell session

```powershell
$body = @{ review_text = "Great display but poor battery life" } | ConvertTo-Json
Invoke-RestMethod -WebSession $adminSession -Method Post -Uri http://127.0.0.1:8000/reviews/analyze -ContentType application/json -Body $body
```

## Code map

Start with [the routes](../backend/routes/reviews.py), then follow the lazy [review service](../backend/services/review_intelligence.py), [shared cleaning](../backend/services/review_text.py) and [model](../backend/services/review_model.py). The browser controller is [review-analysis.js](../frontend/js/review-analysis.js). Its companion modules handle views, API calls, Canvas animation, shopping summaries and chat. The [tests](../backend/tests/test_reviews.py) and [browser checks](../tools/review_browser_tests.py) provide executable examples.

Continue with [preprocessing](NLP_PREPROCESSING.md), [architecture](REVIEW_MODEL_ARCHITECTURE.md) and [evaluation](REVIEW_MODEL_EVALUATION.md).
