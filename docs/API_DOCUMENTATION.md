# API documentation

Authenticated [Swagger](http://127.0.0.1:8000/docs) is the schema reference. Public routes provide products, categories, brands, showcase, statistics, similarity, comparison and anonymous review summaries. Default `GET /health` reports catalog availability.

| Namespace | Operations |
|---|---|
| /admin | Login, logout and session inspection |
| /products | Search, filter, page, sort, retrieve, compare, find similar, aggregate reviews |
| /customers and /segments | Customer details, transactions, segments, metrics, refresh |
| /churn | Summary, model report, customer likelihood, simulations, refresh |
| /forecast | Product or category forecasts for 7, 14 or 30 days, backtest and metrics |
| /reviews | Single, batch and CSV inference, summaries, explorer, product and customer detail, risk and metrics |
| /health | Admin can request individual diagnostics with include_ flags |

Restricted requests return 401 without a valid session. Invalid input generally returns 422. Missing referenced records return 404. Unavailable models return 503. [Review payloads and CSV examples](REVIEW_SENTIMENT_ANALYSIS.md) · [Forecast payloads](SALES_FORECASTING.md).
