"""Recompute the final five forecasts with frozen weights."""

import json

from backend.services.data_loader import load_products
from backend.services.forecast_features import MODELS, inputs, panel, periods, windows
from backend.services.forecast_model import evaluate, predict, restore


def evaluate_saved():
    products = load_products()
    sales = panel(products)
    model, scale, _ = restore(MODELS, sales)
    origins = periods(len(sales))[-1]
    predictions = predict(model, windows(inputs(sales, scale), origins), scale)
    return evaluate(sales, products, origins, predictions)


if __name__ == "__main__":
    print(json.dumps(evaluate_saved(), indent=2))
