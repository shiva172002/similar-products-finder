# Backend architecture

`backend/main.py` builds FastAPI through a testable factory, initializes dependencies in lifespan and serves designated frontend subdirectories. Routers use Pydantic validation. `backend/admin.py` centralizes the process-local session check. The recommendation engine owns immutable catalog representations. Segmentation rebuilds a snapshot on refresh. Churn and forecasting reuse loaded model bundles, and reviews cache store-level predictions for summaries.
