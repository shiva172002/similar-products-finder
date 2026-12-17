"""Keep the service diagnosable even when the CSV cannot be loaded."""

from fastapi import APIRouter, Request, Response

from backend.customer_schemas import ExtendedHealth
from backend.schemas import Health

router = APIRouter(tags=["Health"])


@router.get("/health", responses={503: {"model": ExtendedHealth | Health}})
def health(
    request: Request, response: Response, include_segmentation: bool = False
) -> ExtendedHealth | Health:
    """Opt in to segmentation diagnostics while preserving the catalog health contract."""
    engine = request.app.state.engine
    if engine is None:
        response.status_code = 503
    catalog = Health(
        status="ok" if engine else "unavailable",
        engine_status="ready" if engine else "unavailable",
        total_products=len(engine.products) if engine else 0,
        dataset_available=request.app.state.data_path.is_file(),
    )
    if include_segmentation:
        return ExtendedHealth(
            **catalog.model_dump(),
            segmentation=request.app.state.segmentation.health(),
        )
    return catalog
