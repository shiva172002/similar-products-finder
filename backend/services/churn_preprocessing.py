"""Only training rows may set clipping, replacement and scaling parameters."""

import numpy as np

from backend.churn_config import FEATURES, LOG


def matrix(frame):
    return frame[list(FEATURES)].to_numpy(dtype=float, na_value=np.nan)


def transformed(x, params):
    x = np.where(np.isfinite(x), x, params["median"])
    x = np.clip(x, params["lower"], params["upper"])
    x[:, params["log"]] = np.log1p(x[:, params["log"]])
    return x


def fit(frame):
    x = matrix(frame)
    x[~np.isfinite(x)] = np.nan
    if np.isnan(x).all(axis=0).any():
        raise ValueError("A training feature is entirely missing")
    params = dict(
        names=np.array(list(FEATURES)),
        median=np.nanmedian(x, axis=0),
        lower=np.nanmin(x, axis=0),
        upper=np.nanpercentile(x, 99.9, axis=0),
        log=np.array([k in LOG for k in FEATURES]),
    )
    z = transformed(x, params)
    std = z.std(axis=0)
    return dict(**params, mean=z.mean(axis=0), std=np.where(std > 0, std, 1))


def scale(frame, params):
    if params["names"].tolist() != list(FEATURES) or params["log"].tolist() != [
        k in LOG for k in FEATURES
    ]:
        raise ValueError("Incompatible feature order or transform")
    for key in ("lower", "upper", "median", "mean", "std"):
        if params[key].shape != (len(FEATURES),) or not np.isfinite(params[key]).all():
            raise ValueError("Invalid scaling statistics")
    if (params["std"] <= 0).any():
        raise ValueError("Invalid standard deviation")
    z = ((transformed(matrix(frame), params) - params["mean"]) / params["std"]).astype(
        "float32"
    )
    if not np.isfinite(z).all():
        raise ValueError("Invalid network input")
    return z
