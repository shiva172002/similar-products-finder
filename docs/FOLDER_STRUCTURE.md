# Folder structure

- **backend/routes** defines HTTP endpoints. **backend/services** handles features, inference and caching. **backend/training** provides standalone offline model commands.
- **backend/data** stores bundled CSVs. **backend/models** stores trusted model bundles and measured metadata.
- **frontend** serves HTML dashboards, CSS, ES modules, Chart.js and local image assets.
- **backend/tests** holds pytest tests. **tools** holds browser checks, generation and launch scripts.
- **docs** contains technical references. **presentation** contains the presentation and screenshots. **.github/workflows** runs CI.
