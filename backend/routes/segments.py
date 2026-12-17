"""Dashboard summaries, chart data and controlled analytics refresh."""

from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Path, Request

from backend.customer_schemas import (
    Analytics,
    CustomerPage,
    ModelMetrics,
    SegmentSummary,
)
from backend.routes.customers import Current, Filters, customers

router = APIRouter(prefix="/segments", tags=["Segmentation · synthetic demo"])


@router.get("/summary")
def summary(current: Current) -> SegmentSummary:
    """Segment shares use classified customers. Spending per customer uses all accounts."""
    return current.summary


@router.get("/analytics")
def analytics(current: Current) -> Analytics:
    """Provide raw RFM coordinates and buyer distributions for the dashboard."""
    return current.analytics


@router.get("/model-metrics")
def model_metrics(current: Current) -> ModelMetrics:
    """Inspect the fitted transformation and evaluated K candidates."""
    return current.metrics


@router.get("/{segment_id}/customers")
def segment_customers(
    current: Current,
    segment_id: Annotated[str, Path(pattern=r"^[a-z0-9-]+$", max_length=80)],
    filters: Filters,
) -> CustomerPage:
    """List a cluster or the special no-history and unclassified groups."""
    known = {group.segment_id for group in current.summary.segments}
    if segment_id not in known | {"no-history", "unclassified"}:
        raise HTTPException(404, "Segment not found in this snapshot.")
    return customers(current, filters.model_copy(update={"segment": segment_id}))


@router.post("/refresh")
def refresh(
    request: Request, x_requested_with: Annotated[str | None, Header()] = None
) -> SegmentSummary:
    """Reload the two demo CSVs atomically. Send X-Requested-With: XMLHttpRequest."""
    # Ordinary cross-site form submissions cannot set this header. This demo
    # has no authentication and must only be used with synthetic data.
    if x_requested_with != "XMLHttpRequest":
        raise HTTPException(
            403,
            "Use the dashboard refresh button or send X-Requested-With: XMLHttpRequest.",
        )
    engine = request.app.state.engine
    if engine is None:
        raise HTTPException(
            503, "The product catalog must be loaded before refreshing."
        )
    try:
        return request.app.state.segmentation.refresh(engine.products).summary
    except BlockingIOError as error:
        raise HTTPException(409, str(error)) from error
    except RuntimeError as error:
        raise HTTPException(503, str(error)) from error
