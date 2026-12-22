# Sales Demand Forecasting

[Forecast dashboard](http://127.0.0.1:8000/sales-forecasting) · [Backtest](http://127.0.0.1:8000/sales-forecasting#backtest) · [Model performance](http://127.0.0.1:8000/sales-forecasting#model)

Project 3 adds daily unit forecasting to the existing FastAPI app. The product finder ranks similar items, segmentation describes current customers, churn estimates an inactivity probability, and this regression model estimates units sold. All examples use synthetic observations. They cannot establish real store accuracy.

## Source and validation

The customer CSVs contain 12,497 transaction lines for the configured 730-day window ending 17 December 2026. The shared cleaner identifies 11,604 qualifying lines. Only 10,238 of 109,500 possible product-days have qualifying purchases. The other 90.65% are ambiguous without a complete sales ledger. The customer sample does not support assuming every missing record means zero sales.

[The supplied sales sample](../backend/data/sales_history.csv) is a separate catalogue-linked simulation. It covers all 150 product IDs in ten categories every day from 19 December 2023 to 17 December 2026. Its 164,250 observations include 4,554 genuine simulated zeros. The [generator](../tools/generate_sales_data.py) uses seed 42, category seasonality and weekend variation, product trends, correlated random shocks, occasional spikes and Poisson counts. It does not incorporate customer transactions. Never add the two sources together. Quantities represent units sold without stock constraints. Stockouts, promotion calendars, returns and unmet demand are outside this simulation.

Each CSV row contains `date,product_id,quantity_sold`. Names and categories come from the original catalogue. A Pandas pivot creates a sorted date-by-product matrix. Invalid dates, duplicate product-days, missing records, catalogue mismatches, non-integer counts and negative quantities fail validation. Restore the supplied dataset or regenerate it and rebuild the bundle if it changes.

## Forecasting workflow

```mermaid
flowchart LR
  CSV[Daily product quantities] --> Matrix[Pandas date by product matrix]
  Matrix --> Past[Shifted lags and rolling means]
  Past --> X[28 rows by 8 features]
  X --> LSTM[20 LSTM units]
  LSTM --> Dense[32 ReLU units]
  Dense --> Output[30 softplus outputs]
  Output --> Units[Restore sales units]
  Units --> API[Product or category forecast]
```

1. Compute each product's training-period mean with a floor of one. Divide that product's historical quantities and training targets by this fixed scale. This lets one network learn across demand levels without assigning a numerical meaning to product IDs.
2. For a feature timestamp t, the one-day lag uses t−1 and the weekly lag uses t−7. The rolling averages cover t−7 through t−1 and t−28 through t−1. For example, seven observations totalling 91 yield a seven-day mean of 13. Compute the sine and cosine of weekday and month angles so Sunday and Monday are close, as are December and January.
3. Stack 28 consecutive feature timestamps ending on the first target date. The latest actual sale is from the day before. The longest rolling mean at the earliest input step requires 55 history days overall. Product columns stay separate. All 30 targets are strictly after the last observed sale.
4. The LSTM learns what to retain, update and expose from its running memory. A Dense layer combines the resulting state and 30 softplus outputs give nonnegative estimates in one pass. The network never receives actual sales from the forecast horizon. Taking the first 7 or 14 predictions keeps horizons consistent. Multiply by each saved scale and sum unrounded product estimates for categories.
5. The service lazily loads a checksum-verified bundle and batches all products at the latest origin plus five hold-out origins. It serves these fixed results until restart. Normal startup and requests never train. A missing bundle returns 503 from forecasting while existing services can continue.

## Training and evaluation

Use the existing virtual environment in the repository root. The dataset and trained bundle are included. The following commands are optional. The first rewrites only the sales sample and the second replaces only sales forecasting artifacts. Stop the server and preserve copies of any custom forecast files before regeneration.

```powershell
.\.venv\Scripts\python.exe -m tools.generate_sales_data
.\.venv\Scripts\python.exe -m backend.training.train_forecast_model
.\.venv\Scripts\python.exe -m backend.training.evaluate_forecast_model
```

The [training script](../backend/training/train_forecast_model.py) uses TensorFlow 2.22, Adam, scaled mean squared error, batch size 256, seed 42, learning-rate reduction and early stopping on validation loss. This run completed 35 epochs in approximately 38 seconds of fitting, with the best validation loss at epoch 35. Loading the [saved Keras model](../backend/models/sales_forecast_model.keras) and [scaler](../backend/models/sales_forecast_scaler.npz) reproduced the [test report](../backend/models/sales_forecast_metrics.json). The JSON also contains training history, validation scores and bundle hashes.

| Partition | Target dates, inclusive | Product sequences |
| --- | --- | ---: |
| Train | 12 Feb 2024 – 18 Feb 2026 | 26,700 |
| Validation | 21 Feb – 20 Jul 2026 | 750 |
| Hold-out | 21 Jul – 17 Dec 2026 | 750 |

The fitting prefix ends 20 February 2026. Four-day strides give overlapping training windows with a two-day gap after their final target. Validation and test each use five non-overlapping 30-day windows. Every new origin can see sales from earlier completed blocks. Weights and scaling stay fixed. Short horizons evaluate the first 7 or 14 days of each block, so the tables cover different numbers of daily observations.

| Days | Product MAE | Product RMSE | Last day RMSE | Repeat week RMSE | 7-day mean RMSE | Product MAPE | Zeros skipped | Category RMSE |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 7 | 3.97 | 5.45 | 7.61 | 7.25 | 6.14 | 28.81% | 146 / 5,250 | 26.30 |
| 14 | 4.02 | 5.59 | 7.79 | 7.36 | 6.24 | 29.00% | 292 / 10,500 | 27.94 |
| 30 | 4.10 | 5.68 | 7.97 | 7.51 | 6.36 | 29.86% | 642 / 22,500 | 29.70 |

The three baselines hold the last known daily value fixed, cycle the last seven observed days, or hold the last seven-day mean fixed. Every method uses identical origins. Category errors compare aggregated daily quantities. RMSE is the square root of the mean squared daily error in units. MAE is mean absolute error. MAPE averages absolute error divided by positive actual sales, multiplied by 100. WAPE divides total absolute error by total actual sales. Undefined percentages return null. Bias averages forecast minus actual. The LSTM beat the three product baselines here. Five synthetic origins give limited evidence about real seasonality, new products or future changes.

## Demo and API

Choose a product card to see the preceding period and the next 7, 14 or 30 days. **Backtest** overlays held-out sales with historical predictions. **Inventory planning** accepts hypothetical stock, safety stock and lead time within the selected horizon. Reorder point is forecast demand during lead time plus safety stock, rounded up. Suggested order is the positive shortfall against the full horizon plus safety stock, rounded up. For example, a forecast of 121.96 units, 100 on hand and 10 safety units produces a suggested order of 32. No inbound shipments, saved changes or automatic purchases are involved.

```powershell
$base = 'http://127.0.0.1:8000'
Invoke-RestMethod "$base/forecast" -Method Post -ContentType 'application/json' -Body '{"product_id":1,"horizon_days":7}'
Invoke-RestMethod "$base/forecast" -Method Post -ContentType 'application/json' -Body '{"category":"Shoes","horizon_days":14}'
Invoke-RestMethod "$base/forecast/summary?horizon_days=30"
Invoke-RestMethod "$base/forecast/backtest?product_id=1&horizon_days=7&reference_date=2026-11-17"
Invoke-RestMethod "$base/forecast/model-metrics"
Invoke-RestMethod "$base/health?include_forecast=true"
```

POST requires exactly one ID or category and a horizon of 7, 14 or 30. The response contains the preceding 90 days, forecast dates, daily quantities and a comparison with the preceding equal period. The summary provides available products, categories and valid backtest reference dates. Only backtests contain observed outcomes. Unknown items return 404 and invalid combinations return 422. The ordinary health response stays unchanged.

Run `.\.venv\Scripts\python.exe -m pytest -q` and, with the server running and Chrome and its driver already available, `.\.venv\Scripts\python.exe tools/forecast_browser_tests.py`.
