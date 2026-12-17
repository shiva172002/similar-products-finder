"""Check both the bundled CSV and the cleanup of imperfect input."""

from pathlib import Path

import pandas as pd
import pytest

from backend.config import DATA_PATH
from backend.services.data_loader import load_products
from backend.services.preprocessing import preprocess_products


def test_sample_catalog(products: pd.DataFrame) -> None:
    raw = pd.read_csv(DATA_PATH)
    assert len(raw) == len(products) >= 150
    assert raw.notna().all().all()
    assert raw.product_id.is_unique and raw.product_name.is_unique
    assert raw.product_id.gt(0).all() and raw.price.gt(0).all()
    assert raw.rating.between(0, 5).all()
    required_categories = {
        "Smartphones",
        "Laptops",
        "Headphones",
        "Smartwatches",
        "Shoes",
        "Men's Fashion",
        "Women's Fashion",
        "Cameras",
        "Home Appliances",
        "Gaming Accessories",
    }
    assert required_categories.issubset(set(products.category))
    assert products.category.value_counts().min() >= 15


def test_cleanup_and_combined_text(tmp_path: Path) -> None:
    rows = pd.read_csv(DATA_PATH, nrows=2).astype(object)
    rows["brand"] = ["  North   Star ", "north STAR"]
    rows["category"] = [" Walking   Shoes ", "walking shoes"]
    rows.loc[0, "price"] = "₹1,25,000"
    rows.loc[0, "product_name"] = "Sprint"
    rows.loc[0, "description"] = "  Breathable!!! MESH  "
    rows.loc[0, "tags"] = "Hiking|Laces"
    rows.loc[0, "specifications"] = "Colour: Blue"
    rows.loc[1, ["description", "tags", "specifications"]] = None
    rows.loc[1, ["image_url", "rating", "stock_status"]] = None
    path = tmp_path / "sample.csv"
    rows.to_csv(path, index=False)

    first, second = load_products(path).itertuples(index=False)
    assert first.price == 125000
    assert first.brand == second.brand
    assert first.category == second.category
    assert first.combined_text == "sprint breathable mesh hiking laces colour blue"
    assert second.description == second.tags == second.specifications == ""
    assert second.image_url == "/assets/images/fallback.svg"
    assert second.rating == 0 and second.stock_status == "Unknown"
    assert "nan" not in second.combined_text


def test_invalid_records_and_duplicate_ids() -> None:
    row = pd.read_csv(DATA_PATH, nrows=1).iloc[0].to_dict()
    records = [
        {**row, "product_id": number, "price": bad_price}
        for number, bad_price in enumerate(["bad", None, -1, "inf", "1,2,3"], 1)
    ]
    for bad_id in [None, 0, -1, 1.5, "abc"]:
        records.append({**row, "product_id": bad_id})
    for number, field in enumerate(["brand", "category", "product_name"], 10):
        records.append({**row, "product_id": number, field: "  "})

    # The first *valid* occurrence wins, even if an earlier row used this ID.
    records.append({**row, "product_id": 1, "price": 0})
    records.append({**row, "product_id": 1, "price": 100})
    result = preprocess_products(pd.DataFrame(records))
    assert result.product_id.tolist() == [1]
    assert result.price.tolist() == [0]


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_products(tmp_path / "missing.csv")


@pytest.mark.parametrize("contents", ["", "only_one_column\n42\n"])
def test_empty_or_incomplete_file(tmp_path: Path, contents: str) -> None:
    path = tmp_path / "broken.csv"
    path.write_text(contents, encoding="utf-8")
    with pytest.raises(ValueError):
        load_products(path)
