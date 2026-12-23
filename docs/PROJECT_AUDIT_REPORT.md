# Project audit

The tracked tree and pending additions were inventoried with Git. Review covered the FastAPI factory, admin boundary, router dispatch, data loaders, analytical services, saved artifacts, browser entry points, test harness, dependency files and deployment scripts. Third-party assets were checked through asset availability and browser behavior.

| Layer | Established behavior |
|---|---|
| Startup | Uvicorn starts the FastAPI application. Lifespan loads a catalog and segmentation snapshot. |
| Browser | Five pages share CSS, ES modules, theme controls and motion icons. |
| ML | Related-product and segment results derive from current data. Churn, forecast and review bundles load on demand. |
| Persistence | CSVs, NumPy bundles and Keras files. In-memory sessions and caches. |
| Repository | Local main and fetched origin/main diverged. Integration requires retaining both parents and validating the merged tree. |

Review phase details are in the [finalization log](FINALIZATION_PROGRESS.md).
