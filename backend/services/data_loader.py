"""Read the sample catalog once when the application starts."""

from pathlib import Path

import pandas as pd

from backend.config import DATA_PATH
from backend.services.preprocessing import preprocess_products


def load_products(path: Path = DATA_PATH) -> pd.DataFrame:
    """Read text first so pandas won't silently interpret a brand as a null."""
    frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    return preprocess_products(frame)
