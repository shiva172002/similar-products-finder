"""Authenticated review endpoints and a limited anonymous product summary."""

import csv
from datetime import date
from email.parser import BytesParser
from email.policy import default
from io import StringIO
from typing import Annotated, Literal

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from backend.services.review_intelligence import PUBLIC, groups, keywords, totals
from backend.services.review_model import read

router = APIRouter(prefix="/reviews", tags=["Review Intelligence"])
public = APIRouter(tags=["Products"])


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    review_text: str = Field(min_length=2, max_length=3000)
    review_title: str | None = Field(None, max_length=160)
    customer_id: str | None = Field(None, pattern=r"^CUST\d{4,}$")
    product_id: int | None = Field(None, ge=1)


class BatchRow(Review):
    actual_rating: int | None = Field(None, ge=1, le=5)
    review_id: str | None = Field(None, max_length=80)


class Batch(BaseModel):
    reviews: list[BatchRow] = Field(min_length=1, max_length=100)


class Filters(BaseModel):
    search: str = Field("", max_length=160)
    product_id: int | None = Field(None, ge=1)
    customer_id: str | None = None
    category: str | None = None
    brand: str | None = None
    sentiment: Literal["Positive", "Negative", "Neutral"] | None = None
    actual_rating: int | None = Field(None, ge=1, le=5)
    predicted_rating: int | None = Field(None, ge=1, le=5)
    start: date | None = None
    end: date | None = None
    confidence: float = Field(0, ge=0, le=1)
    sort: Literal["newest", "lowest", "highest", "oldest"] = "newest"
    page: int = Field(1, ge=1)
    page_size: int = Field(15, ge=1, le=200)

    def select(self, df):
        for key in [
            "product_id",
            "customer_id",
            "category",
            "brand",
            "sentiment",
            "actual_rating",
            "predicted_rating",
        ]:
            value = getattr(self, key)
            if value is not None:
                df = df[df[key] == value]
        if self.search:
            df = df[
                (df.review_text + " " + df.product_name).str.contains(
                    self.search, case=False, regex=False
                )
            ]
        if self.start:
            df = df[df.review_date >= str(self.start)]
        if self.end:
            df = df[df.review_date <= str(self.end)]
        key = "review_date" if self.sort in ("newest", "oldest") else "actual_rating"
        return df[df.confidence >= self.confidence].sort_values(
            key, ascending=self.sort in ("lowest", "oldest"), kind="stable"
        )


def engine(request: Request):
    return request.app.state.reviews.get()


REVIEW_ENGINE = Depends(engine)


def require_id(frame, field, value):
    part = frame[frame[field] == value]
    if part.empty:
        raise HTTPException(404, "No reviews found for this ID.")
    return part


def validate(item, state, service):
    snapshot = state.segmentation.snapshot
    if item.customer_id and (
        not snapshot or item.customer_id not in snapshot.customers
    ):
        raise ValueError("Unknown customer ID.")
    if item.product_id and item.product_id not in set(service.frame.product_id):
        raise ValueError("Unknown product ID.")
    return service.prepare(item.review_text)


@router.post("/analyze")
def analyze(item: Review, request: Request, service=REVIEW_ENGINE):
    try:
        validate(item, request.app.state, service)
        return service.analyze([item.model_dump(exclude_none=True)], True)[0]
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def summarize(items, service, state):
    valid, errors, seen = [], [], set()
    for n, item in enumerate(items, 1):
        try:
            if isinstance(item, dict):
                item = BatchRow.model_validate(item)
            text = validate(item, state, service)
            if text in seen:
                raise ValueError("Duplicate review.")
            seen.add(text)
            row = item.model_dump(exclude_none=True)
            row.setdefault("review_id", str(n))
            valid.append(row)
        except (ValueError, ValidationError) as exc:
            errors.append(
                {
                    "row": n,
                    "error": "Invalid fields or rating."
                    if isinstance(exc, ValidationError)
                    else str(exc),
                }
            )
    if not valid:
        raise HTTPException(422, errors[0]["error"] if errors else "Empty batch.")
    results = service.analyze(valid)
    df = pd.DataFrame(results)
    aspects = (
        pd.Series([a["aspect"] for r in results for a in r["aspects"]])
        .value_counts()
        .to_dict()
    )
    return dict(
        **totals(df),
        reviews=results,
        errors=errors,
        keywords=keywords(df),
        aspects=aspects,
        insights=list(dict.fromkeys(r["insight"] for r in results))[:5],
    )


@router.post("/batch-summary")
def batch(payload: Batch, request: Request, service=REVIEW_ENGINE):
    return summarize(payload.reviews, service, request.app.state)


@router.post("/upload")
async def upload(
    request: Request,
    column: str = "review_text",
    preview: bool = False,
    service=REVIEW_ENGINE,
):
    """Stream up to 512 KiB. Accept raw UTF-8 CSV and single-file multipart requests."""
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > 524288:
            raise HTTPException(413, "Upload must fit within 512 KiB.")
        data.extend(chunk)
    mime = request.headers.get("content-type", "")
    if mime.startswith("multipart/form-data"):
        msg = BytesParser(policy=default).parsebytes(
            b"Content-Type: " + mime.encode() + b"\r\n\r\n" + data
        )
        files = [p for p in msg.iter_parts() if p.get_filename()]
        if len(files) != 1 or not files[0].get_filename().lower().endswith(".csv"):
            raise HTTPException(422, "Choose one CSV file.")
        data = files[0].get_payload(decode=True)
    elif mime.split(";")[0] != "text/csv":
        raise HTTPException(415, "Expected a CSV file.")
    try:
        reader = csv.DictReader(StringIO(data.decode("utf-8-sig")), strict=True)
        names = reader.fieldnames or []
        if (
            not names
            or any(not n.strip() for n in names)
            or len(names) != len(set(names))
            or len(names) > 40
        ):
            raise ValueError()
        rows = []
        for row in reader:
            if None in row or None in row.values() or "\x00" in "".join(row.values()):
                raise ValueError()
            rows.append(row)
            if len(rows) > 100:
                raise HTTPException(413, "Limit the file to 100 reviews.")
        if not rows:
            raise ValueError()
    except (ValueError, csv.Error, UnicodeError) as exc:
        raise HTTPException(422, "Expected a UTF-8 CSV with headers and data.") from exc
    if preview:
        return {"columns": names, "count": len(rows), "rows": rows[:3]}
    if column not in names:
        raise HTTPException(422, "Select a review text column.")
    items = [
        dict(
            review_text=row[column],
            **{
                k: row[k]
                for k in [
                    "actual_rating",
                    "product_id",
                    "customer_id",
                    "review_id",
                    "review_title",
                ]
                if row.get(k) and k != column
            },
        )
        for row in rows
    ]
    return await run_in_threadpool(summarize, items, service, request.app.state)


def records(df, state):
    rows = df[PUBLIC].to_dict("records")
    snapshot = state.segmentation.snapshot
    for r in rows:
        if snapshot and r["customer_id"] in snapshot.customers:
            r["customer_name"] = snapshot.customers[r["customer_id"]].customer_name
    return rows


@router.get("")
def reviews(
    request: Request, filters: Annotated[Filters, Query()], service=REVIEW_ENGINE
):
    df = filters.select(service.frame)
    start = (filters.page - 1) * filters.page_size
    return {
        "total": len(df),
        "reviews": records(
            df.iloc[start : start + filters.page_size], request.app.state
        ),
    }


def breakdown(df, service):
    products = groups(df, "product_name")
    ranked = [r for r in products if r["count"] >= 10]
    issues = sorted(
        [r for r in ranked if r["Negative"] / r["count"] >= 0.35],
        key=lambda r: -r["Negative"] / r["count"],
    )
    complaints = df.loc[df.sentiment == "Negative", "mentions"].explode().value_counts()
    return dict(
        **totals(df),
        products=products,
        attention=issues,
        complaints=complaints.to_dict(),
        top=sorted(ranked, key=lambda r: -r["average"])[:10],
        most_reviewed_product=max(products, key=lambda r: r["count"], default=None),
        categories=groups(df, "category"),
        brands=groups(df, "brand"),
        monthly=groups(df, "month"),
        daily=groups(df, "review_date"),
        last_analysis=service.timestamp,
        model_version=service.meta["model_version"],
    )


@router.get("/summary")
@router.get("/analytics")
def summary(filters: Annotated[Filters, Query()], service=REVIEW_ENGINE):
    return breakdown(filters.select(service.frame), service)


@router.get("/keywords")
def terms(filters: Annotated[Filters, Query()], service=REVIEW_ENGINE):
    df = filters.select(service.frame)
    return dict(**keywords(df), aspects=df.mentions.explode().value_counts().to_dict())


@router.get("/model-metrics")
def metrics(request: Request, service=REVIEW_ENGINE):
    path = request.app.state.reviews.folder
    return dict(
        **read("metrics", path),
        metadata=service.meta,
        history=read("training_history", path),
        eda=read("eda", path),
    )


@public.get("/products/{product_id}/review-summary")
def product_summary(product_id: int, service=REVIEW_ENGINE):
    """Expose counts and themes only. No review text or customer identifiers."""
    part = require_id(service.frame, "product_id", product_id)
    return dict(**totals(part), themes=keywords(part))


@public.get("/products/{product_id}/review-alternatives")
def alternatives(product_id: int, request: Request, service=REVIEW_ENGINE):
    """Use the unmodified similarity ranking, then filter by review mean."""
    if request.app.state.engine is None:
        raise HTTPException(503, "Products unavailable.")
    candidates = request.app.state.engine.recommend(product_id, 20).model_dump()[
        "recommendations"
    ]
    info = {r["product_id"]: r for r in service.products}
    require_id(service.frame, "product_id", product_id)
    return [
        dict(
            **info[p["product_id"]],
            price=p["price"],
            similarity=p["similarity_percentage"],
        )
        for p in candidates
        if p["product_id"] in info
        and info[p["product_id"]]["average"] > info[product_id]["average"]
    ][:5]


@router.get("/product/{product_id}")
def product(product_id: int, request: Request, service=REVIEW_ENGINE):
    df = require_id(service.frame, "product_id", product_id)
    info = breakdown(df, service)
    return dict(
        **info,
        keywords=keywords(df),
        aspects=df.mentions.explode().value_counts().to_dict(),
        recent=records(
            df.sort_values("review_date", ascending=False).head(), request.app.state
        ),
        insight="Investigate negative feedback mentioning "
        + ", ".join(list(info["complaints"])[:3])
        if info["complaints"]
        else "Monitor new feedback before changing the product.",
    )


def risk_rows(state):
    try:
        return state.churn.ensure(state).rows
    except HTTPException:
        return {}


@router.get("/customer/{customer_id}")
def customer(customer_id: str, request: Request, service=REVIEW_ENGINE):
    state = request.app.state
    df = require_id(service.frame, "customer_id", customer_id)
    row = risk_rows(state).get(customer_id, {})
    snapshot = state.segmentation.snapshot
    c = snapshot.customers.get(customer_id) if snapshot else None
    return dict(
        **totals(df),
        reviews=records(df.sort_values("review_date", ascending=False), state),
        products=df.product_name.value_counts().to_dict(),
        segment=c.segment if c else None,
        churn_probability=row.get("churn_probability"),
        risk_category=row.get("risk_category"),
    )


@router.get("/feedback-risk")
def feedback(request: Request, service=REVIEW_ENGINE):
    state = request.app.state
    snapshot = state.segmentation.snapshot
    if not snapshot:
        raise HTTPException(503, "Segmentation is unavailable.")
    scores = risk_rows(state)
    df = service.frame.copy()
    df["segment"] = df.customer_id.map(
        {k: v.segment for k, v in snapshot.customers.items()}
    )
    df["risk"] = df.customer_id.map(
        {k: v["risk_category"] or v["status"] for k, v in scores.items()}
    )
    neg = df[df.sentiment == "Negative"].sort_values("review_date", ascending=False)
    freq = neg.customer_id.value_counts()
    rows = []
    for r in neg.drop_duplicates("customer_id").itertuples():
        row = scores.get(r.customer_id, {})
        high = row.get("risk_category") in ("High Risk", "Very High Risk")
        if high or row.get("segment_id") == "high-value" or freq[r.customer_id] > 1:
            rows.append(
                {
                    "customer_id": r.customer_id,
                    "name": row.get("customer_name"),
                    "segment": r.segment,
                    "review": r.review_text,
                    "date": r.review_date,
                    "rating": r.predicted_rating,
                    "negative_count": int(freq[r.customer_id]),
                    "probability": row.get("churn_probability"),
                    "risk": row.get("risk_category") or row.get("status"),
                    "action": row.get("action"),
                    "high": high,
                }
            )
    return {
        "segments": groups(df, "segment"),
        "risks": groups(df, "risk"),
        "churn_available": bool(scores),
        "customers": sorted(rows, key=lambda r: -(r["probability"] or 0)),
    }


@router.get("/{review_id}")
def detail(review_id: str, request: Request, service=REVIEW_ENGINE):
    row = records(require_id(service.frame, "review_id", review_id), request.app.state)[
        0
    ]
    return service.analyze([row], True)[0]
