"""Build one complete analytics snapshot at startup or on a controlled refresh."""

import logging
from datetime import UTC, date, datetime
from pathlib import Path
from threading import Lock

import numpy as np
import pandas as pd

from backend.customer_schemas import (
    RFM,
    Analytics,
    Bucket,
    Customer,
    CustomerDetail,
    CustomerFilters,
    Distributions,
    ModelMetrics,
    MonthlyActivity,
    Point,
    Scores,
    Segment,
    SegmentationHealth,
    SegmentSummary,
)

logger = logging.getLogger("uvicorn.error")


def customer_records(
    rows: pd.DataFrame, profiles: dict[int, Segment]
) -> dict[str, Customer]:
    """Build the public records once, explicitly leaving unobserved RFM fields null."""
    records = {}
    for row in rows.to_dict("records"):
        profile = profiles.get(row["cluster_id"])
        purchased = pd.notna(row["frequency"])
        if profile:
            segment_id, name = profile.segment_id, profile.segment
        elif purchased:
            segment_id, name = "unclassified", "Unclassified"
        else:
            segment_id, name = "no-history", "No Purchase History"
        records[row["customer_id"]] = Customer(
            customer_id=row["customer_id"],
            customer_name=row["customer_name"],
            city=row["city"],
            state=row["state"],
            registration_date=row["registration_date"],
            segment_id=segment_id,
            segment=name,
            cluster_id=profile.cluster_id if profile else None,
            rfm=RFM.model_validate(row) if purchased else None,
            rfm_scores=Scores.model_validate(row) if purchased else None,
            last_purchase_date=row["last_purchase_date"] if purchased else None,
            first_purchase_date=row["first_purchase_date"] if purchased else None,
            average_order_value=row["average_order_value"] if purchased else None,
            customer_tenure=row["customer_tenure"],
            total_orders=row["total_orders"],
        )
    return records


def histogram(values: pd.Series, edges: list[int], labels: list[str]) -> list[Bucket]:
    """Use fixed business ranges so two refreshed charts remain comparable."""
    counts, _ = np.histogram(
        values.dropna().to_numpy(dtype=float), bins=[*edges, np.inf]
    )
    return [
        Bucket(label=label, count=count)
        for label, count in zip(labels, counts, strict=True)
    ]


def build_analytics(rows: pd.DataFrame, customers: dict[str, Customer]) -> Analytics:
    """Scatter plots require a fitted cluster. Histograms require only a purchase."""
    points = [
        Point(
            customer_id=c.customer_id,
            segment_id=c.segment_id,
            cluster_id=c.cluster_id,
            **c.rfm.model_dump(),
        )
        for c in customers.values()
        if c.rfm is not None and c.cluster_id is not None
    ]
    return Analytics(
        points=points,
        distributions=Distributions(
            recency=histogram(
                rows.recency,
                [0, 8, 31, 61, 91, 181, 366],
                ["0–7", "8–30", "31–60", "61–90", "91–180", "181–365", "366+"],
            ),
            frequency=histogram(
                rows.frequency,
                [1, 2, 4, 7, 11, 21, 31],
                ["1", "2–3", "4–6", "7–10", "11–20", "21–30", "31+"],
            ),
            monetary=histogram(
                rows.monetary,
                [0, 5000, 10000, 25000, 50000, 100000, 250000],
                [
                    "<₹5k",
                    "₹5k–<10k",
                    "₹10k–<25k",
                    "₹25k–<50k",
                    "₹50k–<1L",
                    "₹1L–<2.5L",
                    "₹2.5L+",
                ],
            ),
        ),
    )


def monthly_activity(
    transactions: pd.DataFrame, start: date, end: date
) -> list[MonthlyActivity]:
    """Sum net line amounts but count each distinct order only once per month."""
    purchases = transactions.loc[transactions.qualifying]
    monthly = purchases.groupby(purchases.order_date.dt.to_period("M")).agg(
        monetary=("net_amount", "sum"), frequency=("order_id", "nunique")
    )
    # Include quiet months to keep the chart's time axis honest.
    monthly = monthly.reindex(pd.period_range(start, end, freq="M"), fill_value=0)
    return [
        MonthlyActivity(month=str(month), monetary=round(amount, 2), frequency=count)
        for month, amount, count in monthly.itertuples()
    ]


class Snapshot:
    """These tables and response models remain together for the life of one fit."""

    def __init__(
        self,
        rows: pd.DataFrame,
        transactions: pd.DataFrame,
        reference_date: date,
        start_date: date,
    ) -> None:
        # Import the separate ML pipeline only inside the segmentation error boundary.
        from backend.services.clustering_engine import fit_clusters

        result = fit_clusters(rows)
        self.model = result.model
        self.scaler = result.scaler
        dates = {
            "reference_date": reference_date,
            "start_date": start_date,
            "last_updated": datetime.now(UTC),
        }
        self.metrics = ModelMetrics(**dates, **result.metrics, samples=result.samples)
        profiles = [Segment.model_validate(item) for item in result.profiles]
        self.profiles = {item.cluster_id: item for item in profiles}
        rows = rows.sort_values("customer_id").copy()
        rows["cluster_id"] = rows.customer_id.map(result.assignments)
        self.customers = customer_records(rows, self.profiles)
        rows["segment_id"] = [c.segment_id for c in self.customers.values()]
        # Email validates synthetic input only; snapshots never retain it.
        self.rows = rows.drop(columns=["email"])
        self.transactions = transactions.sort_values(
            ["order_date", "order_id"], ascending=False
        )
        self.analytics = build_analytics(rows, self.customers)

        # A customer with no qualifying order contributes zero to company revenue
        # without being assigned an invented RFM vector.
        buyers = int(rows.frequency.count())
        classified = len(result.assignments)
        total = round(float(rows.monetary.sum()), 2)
        orders = int(rows.frequency.sum())
        self.summary = SegmentSummary(
            **dates,
            total_customers=len(rows),
            classified_customers=classified,
            no_purchase_history=len(rows) - buyers,
            unclassified_customers=buyers - classified,
            total_segments=len(profiles),
            qualifying_orders=orders,
            total_revenue=total,
            average_customer_spending=round(total / len(rows), 2) if len(rows) else 0,
            average_order_value=round(total / orders, 2) if orders else 0,
            segments=profiles,
            demos=[self.customers[p.representative_id] for p in profiles],
        )

    def filter_customers(self, filters: CustomerFilters) -> pd.Series:
        """Return sorted IDs. The routes only serialize customers on the requested page."""
        rows = self.rows
        if filters.search:
            text = filters.search.casefold()
            names = rows.customer_name.str.casefold().str.contains(text, regex=False)
            ids = rows.customer_id.str.casefold().str.contains(text, regex=False)
            rows = rows[names | ids]
        if filters.segment:
            rows = rows[rows.segment_id == filters.segment]
        for field, name in (
            ("monetary", "spending"),
            ("frequency", "frequency"),
            ("recency", "recency"),
        ):
            low, high = getattr(filters, f"min_{name}"), getattr(filters, f"max_{name}")
            if low is not None:
                rows = rows[rows[field] >= low]
            if high is not None:
                rows = rows[rows[field] <= high]
        field, direction = filters.sort.rsplit("_", 1)
        # Rows already have ascending ID order, so stable sorting resolves ties.
        return rows.sort_values(
            field, ascending=direction == "asc", kind="stable"
        ).customer_id

    def history(self, customer_id: str) -> pd.DataFrame:
        return self.transactions[self.transactions.customer_id == customer_id]

    def detail(self, customer: Customer) -> CustomerDetail:
        """Explain the actual customer's numbers alongside their cluster's profile."""
        from backend.services.segment_labeling import rupees

        facts = customer.rfm
        profile = self.profiles.get(customer.cluster_id)
        if facts is None:
            explanation = (
                "This customer has no qualifying purchases in the analysis window. "
                "RFM scoring and clustering require at least one net purchase."
            )
            insights = [
                f"Registered {customer.customer_tenure} days before the snapshot.",
                f"{customer.total_orders} orders on record, none qualifying.",
            ]
        else:
            days = "day" if facts.recency == 1 else "days"
            orders = "order" if facts.frequency == 1 else "orders"
            insights = [
                f"{facts.recency} {days} since the last qualifying purchase.",
                f"{facts.frequency} qualifying {orders} out of {customer.total_orders}.",
                f"{rupees(facts.monetary)} in net purchases.",
            ]
            if profile is None:
                explanation = self.metrics.selection_reason
            else:
                explanation = (
                    f"{customer.customer_name} placed {facts.frequency} qualifying {orders} "
                    f"totalling {rupees(facts.monetary)}, with the latest purchase "
                    f"{facts.recency} {days} before the snapshot. "
                    f"{profile.explanation}"
                )
        return CustomerDetail(
            **customer.model_dump(),
            explanation=explanation,
            insights=insights,
            marketing_recommendations=profile.marketing_recommendations
            if profile
            else [],
            monthly_history=monthly_activity(
                self.history(customer.customer_id),
                max(self.summary.start_date, customer.registration_date),
                self.summary.reference_date,
            ),
        )


class SegmentationService:
    """Keep the previous snapshot readable until a replacement is fully validated."""

    def __init__(
        self,
        customers_path: Path,
        transactions_path: Path,
        reference_date: date,
        start_date: date,
    ) -> None:
        self.customers_path = Path(customers_path)
        self.transactions_path = Path(transactions_path)
        self.reference_date = reference_date
        self.start_date = start_date
        self.snapshot: Snapshot | None = None
        self.error: str | None = None
        self._lock = Lock()

    def refresh(self, products: pd.DataFrame | None) -> Snapshot:
        """Train once at startup and again only for explicit refresh requests."""
        if not self._lock.acquire(blocking=False):
            raise BlockingIOError("Analytics are already refreshing.")
        try:
            from backend.services.customer_data_loader import load_customer_data
            from backend.services.rfm_analysis import calculate_rfm

            if products is None:
                raise ValueError("Product data required to validate purchases.")
            customers, orders = load_customer_data(
                self.customers_path,
                self.transactions_path,
                products,
                self.reference_date,
                self.start_date,
            )
            rfm = calculate_rfm(customers, orders, self.reference_date)
            snapshot = Snapshot(rfm, orders, self.reference_date, self.start_date)
            self.snapshot = snapshot
            self.error = None
            logger.info(
                "Analytics ready for %d customers in %d clusters",
                len(customers),
                snapshot.summary.total_segments,
            )
            return snapshot
        except Exception as error:
            # Never let an analytics failure take down product search or ranking.
            logger.exception("Could not refresh synthetic customer analytics")
            self.error = "Customer analytics unavailable. Check the demo CSV files and server log."
            if self.snapshot is not None:
                self.error = (
                    "Refresh failed. The last successful snapshot remains available."
                )
            raise RuntimeError(self.error) from error
        finally:
            self._lock.release()

    def health(self) -> SegmentationHealth:
        current = self.snapshot
        cluster_status = "unavailable"
        if current:
            cluster_status = (
                "ready" if current.metrics.selected_k else "insufficient_data"
            )
        return SegmentationHealth(
            customer_dataset_available=self.customers_path.is_file(),
            transaction_dataset_available=self.transactions_path.is_file(),
            rfm_status="ready" if current else "unavailable",
            clustering_status=cluster_status,
            total_customers=current.summary.total_customers if current else 0,
            last_updated=current.summary.last_updated if current else None,
            error=self.error,
        )
