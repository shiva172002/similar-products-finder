"""Serve the storefront and its API from one FastAPI application."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.config import (
    ANALYSIS_START,
    CUSTOMERS_PATH,
    DATA_PATH,
    FRONTEND_DIR,
    REFERENCE_DATE,
    TRANSACTIONS_PATH,
)
from backend.routes import churn, customers, forecast, health, products, segments
from backend.services.churn_prediction import ChurnService
from backend.services.data_loader import load_products
from backend.services.segmentation_service import SegmentationService
from backend.services.similarity_engine import ProductNotFound, SimilarityEngine

logger = logging.getLogger("uvicorn.error")


def create_app(
    data_path: Path = DATA_PATH,
    *,
    customers_path: Path = CUSTOMERS_PATH,
    transactions_path: Path = TRANSACTIONS_PATH,
    reference_date: date = REFERENCE_DATE,
    start_date: date = ANALYSIS_START,
) -> FastAPI:
    """A factory allows tests to use a separate CSV without changing the app."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.data_path = Path(data_path)
        app.state.engine = None
        try:
            catalog = load_products(app.state.data_path)
            app.state.engine = SimilarityEngine(catalog)
            logger.info("Similarity engine ready with %d products", len(catalog))
        except (OSError, ValueError) as error:
            # Keep /health and the frontend available for diagnosis.
            logger.error("Could not initialize the catalog: %s", error)
        # Independent snapshots keep the storefront available if an analytics
        # file or model fails. Reuse the cleaned catalog for product ID checks.
        service = SegmentationService(
            customers_path, transactions_path, reference_date, start_date
        )
        app.state.segmentation = service
        app.state.churn = ChurnService()
        app.state.forecast = forecast.ForecastService()
        if app.state.engine is not None:
            try:
                service.refresh(app.state.engine.products)
            except RuntimeError as error:
                logger.warning(
                    "Continuing with product recommendations only. %s", error
                )
        yield
        app.state.engine = None
        service.snapshot = None

    app = FastAPI(
        title="Similarity AI",
        description="Content-based recommendations from a local sample catalog.",
        lifespan=lifespan,
    )
    app.include_router(health.router)
    app.include_router(products.router)
    app.include_router(customers.router)
    app.include_router(segments.router)
    app.include_router(churn.router)
    app.include_router(forecast.router)

    @app.get("/sales-forecasting", include_in_schema=False)
    @app.get("/sales-forecasting.html", include_in_schema=False)
    def sales_forecasting() -> FileResponse:
        return FileResponse(FRONTEND_DIR / "sales-forecasting.html")

    @app.get("/churn-prediction", include_in_schema=False)
    @app.get("/churn-prediction.html", include_in_schema=False)
    def churn_prediction() -> FileResponse:
        return FileResponse(FRONTEND_DIR / "churn-prediction.html")

    @app.exception_handler(ProductNotFound)
    async def missing_product(request: Request, error: ProductNotFound) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={"detail": f"Product {error.args[0]} was not found."},
        )

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, error: Exception) -> JSONResponse:
        logger.exception("Unexpected error on %s", request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "An unexpected error occurred. Please try again."},
        )

    @app.get("/", include_in_schema=False)
    def home() -> FileResponse:
        return FileResponse(FRONTEND_DIR / "index.html")

    @app.get("/customer-segmentation", include_in_schema=False)
    @app.get("/customer-segmentation.html", include_in_schema=False)
    def customer_segmentation() -> FileResponse:
        return FileResponse(FRONTEND_DIR / "customer-segmentation.html")

    # Mount only public assets. Python, data files and the virtual environment
    # are outside the directories the browser can access.
    for folder in ("css", "js", "assets"):
        app.mount(f"/{folder}", StaticFiles(directory=FRONTEND_DIR / folder))
    return app


app = create_app()
