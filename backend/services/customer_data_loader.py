"""Read the demonstration profiles and transaction lines once per model build."""

from datetime import date
from pathlib import Path

import pandas as pd

from backend.services.customer_preprocessing import (
    clean_customers,
    clean_transactions,
)


def load_customer_data(
    customers_path: Path,
    transactions_path: Path,
    products: pd.DataFrame,
    reference_date: date,
    start_date: date,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load IDs as text so that their leading zeros survive the CSV round trip."""
    if start_date > reference_date:
        raise ValueError("The analysis window must start on or before its end date.")
    options = {"dtype": str, "encoding": "utf-8-sig", "keep_default_na": False}
    customers = clean_customers(pd.read_csv(customers_path, **options), reference_date)
    transactions = clean_transactions(
        pd.read_csv(transactions_path, **options),
        customers,
        products,
        reference_date,
        start_date,
    )
    return customers, transactions
