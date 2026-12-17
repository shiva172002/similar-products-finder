"""Public shapes for the synthetic customer demo. Email addresses stay in the CSV."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.schemas import Health


class Pagination(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=12, ge=1, le=200)


class CustomerFilters(Pagination):
    search: str | None = Field(None, max_length=120)
    segment: str | None = Field(None, max_length=80)
    min_spending: float | None = Field(None, ge=0)
    max_spending: float | None = Field(None, ge=0)
    min_frequency: int | None = Field(None, ge=0)
    max_frequency: int | None = Field(None, ge=0)
    min_recency: int | None = Field(None, ge=0)
    max_recency: int | None = Field(None, ge=0)
    sort: Literal[
        "customer_id_asc",
        "customer_id_desc",
        "customer_name_asc",
        "customer_name_desc",
        "monetary_asc",
        "monetary_desc",
        "frequency_asc",
        "frequency_desc",
        "recency_asc",
        "recency_desc",
    ] = "customer_id_asc"

    @model_validator(mode="after")
    def check_ranges(self) -> "CustomerFilters":
        for field in ("spending", "frequency", "recency"):
            low, high = getattr(self, f"min_{field}"), getattr(self, f"max_{field}")
            if low is not None and high is not None and low > high:
                raise ValueError(f"Minimum {field} exceeds maximum {field}.")
        return self


class RFM(BaseModel):
    recency: int = Field(ge=0, description="Days since the latest qualifying purchase")
    frequency: int = Field(gt=0, description="Distinct qualifying orders")
    monetary: float = Field(gt=0, description="Net spend in INR")


class Scores(BaseModel):
    recency_score: int = Field(ge=1, le=5)
    frequency_score: int = Field(ge=1, le=5)
    monetary_score: int = Field(ge=1, le=5)
    rfm_code: str = Field(pattern=r"^[1-5]{3}$")
    total_score: int = Field(ge=3, le=15)


class Customer(BaseModel):
    customer_id: str
    customer_name: str
    city: str
    state: str
    registration_date: date
    segment_id: str
    segment: str
    cluster_id: int | None
    rfm: RFM | None
    rfm_scores: Scores | None
    last_purchase_date: date | None
    first_purchase_date: date | None
    average_order_value: float | None
    customer_tenure: int = Field(ge=0, description="Days since registration")
    total_orders: int = Field(
        ge=0, description="All distinct orders including cancellations"
    )


class MonthlyActivity(BaseModel):
    month: str
    frequency: int
    monetary: float


class CustomerDetail(Customer):
    explanation: str
    insights: list[str]
    marketing_recommendations: list[str]
    monthly_history: list[MonthlyActivity]


class Transaction(BaseModel):
    order_id: str
    customer_id: str
    order_date: date
    product_id: int
    product_name: str
    quantity: int
    unit_price: float
    discount_amount: float
    total_amount: float
    refund_amount: float
    net_amount: float
    order_status: str
    payment_method: str
    qualifying: bool


class Page(BaseModel):
    page: int
    page_size: int
    total: int
    pages: int


class CustomerPage(Page):
    customers: list[Customer]


class TransactionPage(Page):
    transactions: list[Transaction]


class Segment(BaseModel):
    cluster_id: int
    segment_id: str
    segment: str
    customer_count: int
    customer_percentage: float = Field(description="Share of classified customers")
    average_recency: float
    average_frequency: float
    average_monetary: float
    total_revenue: float
    revenue_percentage: float
    centroid: list[float] = Field(description="Centroid in standardized log RFM space")
    raw_centroid: list[float] = Field(
        description="Inverse-transformed centroid in business units"
    )
    explanation: str
    marketing_recommendations: list[str]
    representative_id: str


class SnapshotDates(BaseModel):
    reference_date: date
    start_date: date
    last_updated: datetime


class SegmentSummary(SnapshotDates):
    total_customers: int
    classified_customers: int
    no_purchase_history: int
    unclassified_customers: int = Field(
        description="Buyers for whom no model could be fitted"
    )
    total_segments: int
    qualifying_orders: int
    total_revenue: float
    average_customer_spending: float = Field(
        description="Net revenue divided by all registered customers"
    )
    average_order_value: float
    segments: list[Segment]
    demos: list[Customer]


class Point(RFM):
    customer_id: str
    segment_id: str
    cluster_id: int


class Bucket(BaseModel):
    label: str
    count: int


class Distributions(BaseModel):
    recency: list[Bucket]
    frequency: list[Bucket]
    monetary: list[Bucket]


class Analytics(BaseModel):
    points: list[Point]
    distributions: Distributions


class Candidate(BaseModel):
    k: int
    inertia: float
    silhouette_score: float
    min_cluster_size: int


class Scaling(BaseModel):
    means: list[float]
    scales: list[float]


class Sample(BaseModel):
    customer_id: str
    raw: list[float]
    scaled: list[float]


class ModelMetrics(SnapshotDates):
    selected_k: int
    silhouette_score: float | None
    inertia: float | None
    cluster_sizes: list[int]
    elbow_results: list[Candidate]
    elbow_k: int | None
    minimum_cluster_size: int
    scaling: Scaling
    samples: list[Sample]
    selection_reason: str


class SegmentationHealth(BaseModel):
    customer_dataset_available: bool
    transaction_dataset_available: bool
    rfm_status: Literal["ready", "unavailable"]
    clustering_status: Literal["ready", "insufficient_data", "unavailable"]
    total_customers: int
    last_updated: datetime | None
    error: str | None


class ExtendedHealth(Health):
    segmentation: SegmentationHealth
