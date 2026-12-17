"""Pydantic models validate incoming filters and document outgoing JSON."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ProductFilters(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=12, ge=1, le=200)
    category: str | None = Field(default=None, max_length=100)
    brand: str | None = Field(default=None, max_length=100)
    min_price: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    max_price: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    search: str | None = Field(default=None, max_length=150)
    sort: Literal["featured", "price_asc", "price_desc", "rating_desc", "name_asc"] = (
        "featured"
    )

    @model_validator(mode="after")
    def check_price_range(self) -> "ProductFilters":
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError("Minimum price cannot exceed maximum price.")
        return self


class Product(BaseModel):
    product_id: int = Field(gt=0)
    product_name: str
    category: str
    brand: str
    price: float = Field(ge=0, allow_inf_nan=False)
    description: str
    tags: list[str]
    specifications: dict[str, str]
    image_url: str
    rating: float = Field(ge=0, le=5)
    stock_status: Literal["In stock", "Low stock", "Out of stock", "Unknown"]


class ProductPage(BaseModel):
    products: list[Product]
    total: int
    page: int
    page_size: int
    pages: int


class Recommendation(Product):
    similarity_score: float = Field(ge=0, le=1)
    similarity_percentage: float = Field(ge=0, le=100)
    reasons: list[str]
    price_difference: float = Field(description="Recommendation minus selected price")


class SimilarProducts(BaseModel):
    selected_product: Product
    recommendations: list[Recommendation]


class Contributions(BaseModel):
    """Add these percentage points, then round to the displayed similarity."""

    category: float
    brand: float
    price: float
    text: float


class ProductComparison(BaseModel):
    product_a: Product
    product_b: Product
    similarity_score: float = Field(ge=0, le=1)
    similarity_percentage: float = Field(ge=0, le=100)
    contributions: Contributions
    price_difference: float = Field(ge=0, description="Absolute difference in INR")
    common_tags: list[str]


class CatalogStats(BaseModel):
    total_products: int
    total_categories: int
    total_brands: int
    average_price: float
    min_price: float
    max_price: float


class Showcase(BaseModel):
    hero: Product
    demos: list[Product]


class Health(BaseModel):
    status: Literal["ok", "unavailable"]
    engine_status: Literal["ready", "unavailable"]
    total_products: int
    dataset_available: bool
