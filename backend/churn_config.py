"""After changing the horizon or schema, rebuild the entire bundle."""

from backend.config import BACKEND_DIR

MODELS = BACKEND_DIR / "models"
VERSION = "1.0"
HORIZON = 60
BANDS = (0.30, 0.60, 0.80)
RISKS = ("Low Risk", "Medium Risk", "High Risk", "Very High Risk")
THRESHOLD = None  # None selects the maximum validation F1 during training.
FEATURES = {
    "days_since_last_order": "Days since last purchase",
    "customer_tenure_days": "Days since registration",
    "total_orders": "Purchases in 180 days",
    "average_order_value": "Mean net order value",
    "orders_last_30_days": "Purchases in 30 days",
    "orders_last_60_days": "Purchases in 60 days",
    "orders_last_90_days": "Purchases in 90 days",
    "average_days_between_orders": "Mean interval in days",
    "spending_change_percentage": "Net spending change over two 30-day windows",
    "refund_ratio": "Share of orders with a refund",
}
LOG = [
    "customer_tenure_days",
    "total_orders",
    "average_order_value",
    "orders_last_30_days",
    "orders_last_60_days",
    "orders_last_90_days",
    "average_days_between_orders",
]
