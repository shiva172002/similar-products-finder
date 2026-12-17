"""Paths and model settings shared by the API and recommendation engine."""

from datetime import date
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
DATA_PATH = BACKEND_DIR / "data" / "products.csv"
FRONTEND_DIR = BACKEND_DIR.parent / "frontend"
FALLBACK_IMAGE = "/assets/images/fallback.svg"

# The weights must be nonnegative and add up to 1. Restart after editing.
WEIGHTS = {"category": 0.35, "text": 0.30, "price": 0.20, "brand": 0.15}
PRICE_BANDS = 11

# These choose the starting products only. All matches are computed at runtime.
HERO_ID = 2
DEMO_IDS = (1, 14, 3)

# Inclusive 24-month window, fixed to the synthetic order snapshot.
CUSTOMERS_PATH = BACKEND_DIR / "data" / "customers.csv"
TRANSACTIONS_PATH = BACKEND_DIR / "data" / "transactions.csv"
ANALYSIS_START = date(2024, 12, 18)
REFERENCE_DATE = date(2026, 12, 17)
