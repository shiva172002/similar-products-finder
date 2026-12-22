"""Generate only the forecasting demonstration panel, independently of customer orders."""

import numpy as np
import pandas as pd

from backend.config import BACKEND_DIR, REFERENCE_DATE
from backend.services.data_loader import load_products


def generate(products, seed=42):
    rng = np.random.default_rng(seed)
    dates = pd.date_range(end=REFERENCE_DATE, periods=1095)
    t = np.arange(len(dates))
    rows = []
    for _, group in products.groupby("category"):
        peak = rng.uniform(0, 2 * np.pi)
        weekend = rng.uniform(-0.1, 0.45)
        for pid in sorted(group.product_id):
            # Persistent random shocks, varying seasonality, trends and occasional spikes.
            base = rng.uniform(1, 32)
            noise = (
                pd.Series(rng.normal(0, 0.4, len(t))).ewm(alpha=0.15).mean().to_numpy()
            )
            annual = rng.uniform(0.08, 0.38) * np.cos(2 * np.pi * t / 365.25 - peak)
            trend = rng.uniform(-0.5, 0.6) * (t / len(t) - 0.5)
            rate = (
                base
                * np.exp(annual + trend + noise)
                * (1 + weekend * (dates.day_of_week >= 5))
            )
            rate *= np.where(rng.random(len(t)) < 0.018, 1.65, 1.0)
            units = rng.poisson(rate)
            if base < 4:
                units[rng.random(len(t)) < 0.3] = 0
            rows.append(
                pd.DataFrame(dict(date=dates, product_id=pid, quantity_sold=units))
            )
    return pd.concat(rows, ignore_index=True)


if __name__ == "__main__":
    data = generate(load_products())
    data.to_csv(
        BACKEND_DIR / "data" / "sales_history.csv", index=False, lineterminator="\n"
    )
    print(
        len(data), "daily observations,", sum(data.quantity_sold == 0), "observed zeros"
    )
