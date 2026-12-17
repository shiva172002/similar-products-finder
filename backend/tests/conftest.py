"""Load the real sample catalog once per test run. Treat these fixtures as read-only."""

import pandas as pd
import pytest

from backend.services.data_loader import load_products
from backend.services.similarity_engine import SimilarityEngine


@pytest.fixture(scope="session")
def products() -> pd.DataFrame:
    return load_products()


@pytest.fixture(scope="session")
def engine(products: pd.DataFrame) -> SimilarityEngine:
    return SimilarityEngine(products)
