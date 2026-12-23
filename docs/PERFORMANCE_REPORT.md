# Performance report

Local HTTP timing on Windows used sequential requests to the same Uvicorn process. The first request was retained separately. Ten following requests were summarized by median and maximum. Model caches had already been warmed by other local checks. These are descriptive measurements, with no throughput or cold-start claim.

| Endpoint | First ms | Median ms | Max ms |
|---|---:|---:|---:|
| /health | 18.15 | 3.72 | 27.81 |
| /products/1/similar | 6.64 | 6.09 | 22.08 |
| /segments/summary | 5.41 | 4.99 | 22.33 |
| /churn/summary | 4.72 | 5.33 | 28.28 |
| /forecast, product 1 for 30 days | 7.01 | 7.07 | 31.63 |
| /reviews/analyze, short mixed review | 71.25 | 67.35 | 86.49 |

Existing design reuses feature matrices and resident models. Review explanation uses multiple inference probes, so its request is slower than the cached summaries. No algorithm replacement or speedup is claimed. Measure cold startup, peak RAM, concurrent load and p95 in the intended Linux environment before selecting hosting resources.

The merged Windows process showed 516 MiB resident and 525 MiB peak working set after the integrated browser suites had exercised the models. Treat those values as local measurements, with separate validation needed for Linux memory limits.
