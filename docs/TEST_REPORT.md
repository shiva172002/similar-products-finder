# Test report

The baseline had 177 passing pytest cases in 36.06 seconds. The merged build passed all 177 again in 35.76 seconds, for 354 passing pytest executions across two runs. A separate hosted-mode check verified rejection of an absent password, authenticated same-origin HTTPS login, and Secure and HTTP-only session cookies. Browser suites ran against a shared FastAPI process on a separate loopback port. See [progress](FINALIZATION_PROGRESS.md) for final browser and Git status.

| Scope | Evidence |
|---|---|
| Unit and model | Cleaners, cosine scores, RFM, K-Means, churn features, review vectors and inference, forecasting and evaluations |
| API | Requests with and without session, filter validation, unavailable artifacts, CSV inputs, model outputs and export data |
| Browser | Storefront, segmentation, churn, forecast and review smoke/regression scripts |
| Dependencies | Installed environment reports no broken requirements from pip check |
| Environment | Python 3.14.3 and Chrome on Windows. Docker daemon unavailable for container execution. |
