"""Log transform and standardize RFM using parameters learned from buyers."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

FEATURES = ("recency", "frequency", "monetary")


def rfm_matrix(buyers: pd.DataFrame) -> np.ndarray:
    """Produce one row per buyer and fix the feature order for every operation."""
    return np.column_stack([np.array(buyers[col], dtype=float) for col in FEATURES])


def log_features(values: np.ndarray) -> np.ndarray:
    """Reduce the influence of extreme values while preserving zero recency."""
    if values.ndim != 2 or values.shape[1] != len(FEATURES):
        raise ValueError("Expected rows of recency, frequency and monetary values.")
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("RFM values must be finite and nonnegative.")
    return np.log1p(values)


@dataclass
class RFMScaler:
    """Reuse the fitted means and divisors when transforming another batch."""

    means: np.ndarray
    scales: np.ndarray

    @classmethod
    def fit(cls, values: np.ndarray) -> "RFMScaler":
        if not len(values):
            raise ValueError("At least one qualifying customer is required.")
        logged = log_features(values)
        means = np.mean(logged, axis=0)
        deviations = np.std(logged, axis=0)

        # Repeated decimal values can leave tiny rounding errors in np.std.
        # A constant column carries no separating information. Map it to zero
        # on the training set, and store a safe divisor for future batches.
        constant = np.ptp(logged, axis=0) == 0
        means = np.where(constant, logged[0], means)
        scales = np.where(constant | (deviations == 0), 1.0, deviations)
        return cls(means, scales)

    def transform(self, values: np.ndarray) -> np.ndarray:
        # K-Means uses distances. Rupee amounts should not outweigh orders
        # or days merely because they are measured in larger units.
        return (log_features(values) - self.means) / self.scales

    def inverse_transform(self, values: np.ndarray) -> np.ndarray:
        """Undo the z-score and log1p steps, e.g. to plot cluster centers."""
        return np.expm1(values * self.scales + self.means)
