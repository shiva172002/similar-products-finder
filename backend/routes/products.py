"""Data browsing, filtering and recommendations for the storefront."""

from math import ceil
from typing import Annotated

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request

from backend.config import DEMO_IDS, HERO_ID
from backend.schemas import (
    CatalogStats,
    Product,
    ProductComparison,
    ProductFilters,
    ProductPage,
    Showcase,
    SimilarProducts,
)
from backend.services.preprocessing import clean_text
from backend.services.similarity_engine import SimilarityEngine

router = APIRouter(tags=["Catalog"])


def get_engine(request: Request) -> SimilarityEngine:
    """Every request shares the engine created during startup."""
    engine = request.app.state.engine
    if engine is None:
        raise HTTPException(503, "Catalog unavailable. Check the CSV and restart.")
    return engine


Engine = Annotated[SimilarityEngine, Depends(get_engine)]
ProductID = Annotated[int, Path(gt=0)]


def filter_catalog(rows: pd.DataFrame, filters: ProductFilters) -> pd.DataFrame:
    """Apply all active filters together, then sort before taking a page."""
    for column in ("category", "brand"):
        value = getattr(filters, column)
        if value:
            rows = rows[rows[column].str.casefold() == value.casefold()]
    if filters.min_price is not None:
        rows = rows[rows["price"] >= filters.min_price]
    if filters.max_price is not None:
        rows = rows[rows["price"] <= filters.max_price]
    if filters.search:
        # Match word prefixes in any order so "men" does not match "women".
        terms = clean_text(filters.search).split()
        if not terms:
            return rows.iloc[:0]
        for term in terms:
            words = " " + rows["search_text"]
            rows = rows[words.str.contains(" " + term, regex=False)]

    if filters.sort == "name_asc":
        return rows.sort_values("product_name", key=lambda s: s.str.casefold())
    if filters.sort == "rating_desc":
        return rows.sort_values("rating", ascending=False, kind="stable")
    if filters.sort in ("price_asc", "price_desc"):
        return rows.sort_values(
            "price", ascending=filters.sort == "price_asc", kind="stable"
        )
    return rows  # Featured products stay in the catalog's original order.


@router.get("/products")
def list_products(
    engine: Engine, filters: Annotated[ProductFilters, Query()]
) -> ProductPage:
    """Search, filter, sort and paginate products. Price bounds are inclusive."""
    rows = filter_catalog(engine.products, filters)
    start = (filters.page - 1) * filters.page_size
    page = rows.iloc[start : start + filters.page_size]
    return ProductPage(
        products=[engine.get_product(key) for key in page["product_id"]],
        total=len(rows),
        page=filters.page,
        page_size=filters.page_size,
        pages=ceil(len(rows) / filters.page_size),
    )


@router.get("/products/{product_id}")
def product_detail(product_id: ProductID, engine: Engine) -> Product:
    """Return one product with its tags and specifications."""
    return engine.get_product(product_id)


@router.get("/products/{product_id}/similar")
def similar_products(
    product_id: ProductID, engine: Engine, top_n: Annotated[int, Query(ge=1, le=20)] = 5
) -> SimilarProducts:
    """Rank the rest of the catalog by descending cosine similarity."""
    return engine.recommend(product_id, top_n)


@router.get("/products/{product_id}/compare/{other_product_id}")
def compare_products(
    product_id: ProductID, other_product_id: ProductID, engine: Engine
) -> ProductComparison:
    """Compare two products and show contributions in percentage points."""
    return engine.compare(product_id, other_product_id)


@router.get("/categories")
def categories(engine: Engine) -> list[str]:
    return sorted(engine.products["category"].unique(), key=str.casefold)


@router.get("/brands")
def brands(engine: Engine) -> list[str]:
    return sorted(engine.products["brand"].unique(), key=str.casefold)


@router.get("/stats")
def stats(engine: Engine) -> CatalogStats:
    """Summarize all valid catalog rows, independently of any active filters."""
    rows = engine.products
    return CatalogStats(
        total_products=len(rows),
        total_categories=rows["category"].nunique(),
        total_brands=rows["brand"].nunique(),
        average_price=round(float(rows["price"].mean()), 2),
        min_price=rows["price"].min(),
        max_price=rows["price"].max(),
    )


@router.get("/showcase")
def showcase(engine: Engine) -> Showcase:
    """Choose examples from the current CSV, even when the sample is replaced."""
    hero = HERO_ID if HERO_ID in engine.ids else engine.ids[0]
    examples = [key for key in DEMO_IDS if key in engine.ids]
    for key in engine.ids:
        if len(examples) >= len(DEMO_IDS):
            break
        if key not in examples:
            examples.append(key)
    return Showcase(
        hero=engine.get_product(hero),
        demos=[engine.get_product(key) for key in examples],
    )
