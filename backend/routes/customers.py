"""Read synthetic customer profiles, RFM breakdowns, and purchased products."""

from math import ceil
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request

from backend.customer_schemas import (
    CustomerDetail,
    CustomerFilters,
    CustomerPage,
    Page,
    Pagination,
    Transaction,
    TransactionPage,
)
from backend.services.segmentation_service import Snapshot

router = APIRouter(prefix="/customers", tags=["Customers · synthetic demo"])


def get_snapshot(request: Request) -> Snapshot:
    """Capture one consistent version even if a refresh finishes mid-request."""
    service = request.app.state.segmentation
    current = service.snapshot
    if current is None:
        raise HTTPException(503, service.error or "Customer analytics unavailable.")
    return current


Current = Annotated[Snapshot, Depends(get_snapshot)]
CustomerID = Annotated[str, Path(pattern=r"^CUST[0-9]{4,}$")]
Filters = Annotated[CustomerFilters, Query()]


def page_info(total: int, query: Pagination) -> Page:
    return Page(
        total=total,
        page=query.page,
        page_size=query.page_size,
        pages=ceil(total / query.page_size),
    )


@router.get("")
def customers(current: Current, filters: Filters) -> CustomerPage:
    """Filter by segment slug, name or ID and inclusive numeric bounds."""
    ids = current.filter_customers(filters)
    start = (filters.page - 1) * filters.page_size
    selected = ids.iloc[start : start + filters.page_size]
    return CustomerPage(
        **page_info(len(ids), filters).model_dump(),
        customers=[current.customers[key] for key in selected],
    )


@router.get("/{customer_id}")
@router.get("/{customer_id}/segment")
def customer_detail(current: Current, customer_id: CustomerID) -> CustomerDetail:
    """Explain one customer's RFM, cluster profile and monthly purchase history."""
    customer = current.customers.get(customer_id)
    if customer is None:
        raise HTTPException(404, "Customer not found in the demo dataset.")
    return current.detail(customer)


@router.get("/{customer_id}/transactions")
def transactions(
    current: Current,
    customer_id: CustomerID,
    pagination: Annotated[Pagination, Query()],
) -> TransactionPage:
    """Return order lines newest first. Net purchases alone are marked qualifying."""
    if customer_id not in current.customers:
        raise HTTPException(404, "Customer not found in the demo dataset.")
    rows = current.history(customer_id)
    start = (pagination.page - 1) * pagination.page_size
    selected = rows.iloc[start : start + pagination.page_size]
    return TransactionPage(
        **page_info(len(rows), pagination).model_dump(),
        transactions=[
            Transaction.model_validate(row) for row in selected.to_dict("records")
        ],
    )
