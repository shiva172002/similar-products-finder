"""Keep the service diagnosable even when the CSV cannot be loaded."""

from fastapi import APIRouter, Request, Response

from backend.admin import require_admin
from backend.customer_schemas import ExtendedHealth
from backend.schemas import Health

router = APIRouter(tags=["Health"])


class ReviewHealth(Health):
    reviews: dict
    forecast: dict | None = None
    segmentation: dict | None = None
    churn: dict | None = None


class ForecastHealth(Health):
    forecast: dict
    segmentation: dict | None = None
    churn: dict | None = None


class ChurnHealth(Health):
    churn: dict


class CombinedHealth(ExtendedHealth):
    churn: dict


@router.get("/health", responses={503: {"model": ExtendedHealth | Health}})
def health(
    request: Request,
    response: Response,
    include_segmentation: bool = False,
    include_churn: bool = False,
    include_forecast: bool = False,
    include_reviews: bool = False,
) -> ReviewHealth | ForecastHealth | CombinedHealth | ChurnHealth | ExtendedHealth | Health:
    """Opt in to segmentation diagnostics while preserving the catalog health contract."""
    if include_reviews or include_forecast or include_churn or include_segmentation:
        require_admin(request)
    engine = request.app.state.engine
    if engine is None:
        response.status_code = 503
    catalog = Health(
        status="ok" if engine else "unavailable",
        engine_status="ready" if engine else "unavailable",
        total_products=len(engine.products) if engine else 0,
        dataset_available=request.app.state.data_path.is_file(),
    )
    if include_reviews:
        state = request.app.state
        return ReviewHealth(**catalog.model_dump(), reviews=state.reviews.health(),
            forecast=state.forecast.health(engine) if include_forecast else None,
            churn=state.churn.health(state) if include_churn else None,
            segmentation=state.segmentation.health().model_dump() if include_segmentation else None)
    if include_forecast:
        state=request.app.state
        return ForecastHealth(
            **catalog.model_dump(),
            forecast=state.forecast.health(engine),
            churn=state.churn.health(state) if include_churn else None,
            segmentation=state.segmentation.health().model_dump() if include_segmentation else None,
        )
    if include_churn:
        result = catalog.model_dump()
        result["churn"] = request.app.state.churn.health(request.app.state)
        if include_segmentation:
            result["segmentation"] = request.app.state.segmentation.health()
            return CombinedHealth(**result)
        return ChurnHealth(**result)
    if include_segmentation:
        return ExtendedHealth(
            **catalog.model_dump(),
            segmentation=request.app.state.segmentation.health(),
        )
    return catalog
