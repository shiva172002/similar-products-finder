# System architecture

```mermaid
flowchart LR
  Shopper --> UI[Public storefront]
  Admin --> Login[Session login]
  Login --> Dash[Protected dashboards]
  UI --> API[FastAPI and Pydantic]
  Dash --> API
  API --> Catalog[TF-IDF and cosine]
  API --> Segments[RFM and K-Means]
  API --> Churn[Dense classifier]
  API --> Sales[LSTM forecast]
  API --> Review[Embedding and two softmax heads]
  Catalog --> CSV[(Bundled CSV fixtures)]
  Segments --> CSV
  Churn --> Model[(Trusted local artifacts)]
  Sales --> Model
  Review --> Model
```

```mermaid
sequenceDiagram
  Browser->>FastAPI: Request protected analytics
  FastAPI->>Session: Check cookie and expiry
  Session-->>FastAPI: Authorized
  FastAPI->>Service: Validate parameters and reuse model
  Service-->>FastAPI: Calculated data
  FastAPI-->>Browser: JSON
  Browser->>Browser: Escape labels and update charts
```

The same-origin design uses browser session cookies. The process initializes the catalog and segments at startup. Churn, sales and review services initialize lazily. The models are packaged separately from training commands. See [frontend](FRONTEND_ARCHITECTURE.md) and [backend](BACKEND_ARCHITECTURE.md).
