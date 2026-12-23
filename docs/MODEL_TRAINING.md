# Offline model training

```powershell
.\.venv\Scripts\python.exe -m backend.training.evaluate_churn_model
.\.venv\Scripts\python.exe -m backend.training.evaluate_forecast_model
.\.venv\Scripts\python.exe -m backend.training.evaluate_review_model
```

These evaluation commands load existing weights. The corresponding train modules write their own bundles, so back up those artifacts before intentional retraining. Recommendations and clustering derive in-memory state from source data. The deployed process performs inference without writing model files.
