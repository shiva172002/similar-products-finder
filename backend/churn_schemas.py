from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

CustomerID = Annotated[str, Field(pattern=r"^CUST[0-9]{4,16}$")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Behaviour(Strict):
    days_since_last_order: int = Field(ge=0, lt=60)
    customer_tenure_days: int = Field(ge=0, le=50000)
    total_orders: int = Field(gt=0, le=100000)
    average_order_value: float = Field(gt=0, le=1e10)
    orders_last_30_days: int = Field(ge=0)
    orders_last_60_days: int = Field(gt=0)
    orders_last_90_days: int = Field(gt=0)
    average_days_between_orders: float = Field(ge=0, le=179)
    spending_change_percentage: float = Field(ge=-100, le=1e12)
    refund_ratio: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def coherent(self):
        age = self.days_since_last_order
        n = self.total_orders
        a, b, c = (
            self.orders_last_30_days,
            self.orders_last_60_days,
            self.orders_last_90_days,
        )
        if not a <= b <= c <= n or (age < 30) != (a > 0):
            raise ValueError(
                "Check recency and cumulative order counts at 30, 60, 90 and 180 days."
            )
        oldest = age + self.average_days_between_orders * (n - 1)
        if (n == 1 and self.average_days_between_orders) or oldest > min(
            179, self.customer_tenure_days
        ) + 1e-6:
            raise ValueError("Order gaps exceed the account age or observation window.")
        for span, k in [(30, a), (60, b), (90, c)]:
            if (oldest >= span - 1e-6) != (k < n):
                raise ValueError(
                    f"Average gap implies a first order {oldest:.1f} days ago. Check the {span}-day count."
                )
        delta = self.spending_change_percentage
        if (
            (a == 0 and abs(delta + 100) > 1e-6)
            or (b == a and delta != 0)
            or (0 < a < b and delta <= -100)
        ):
            raise ValueError(
                "Use -100 for no recent orders and 0 when the prior 30 days are empty."
            )
        return self


class Existing(Strict):
    customer_id: CustomerID


class Simulation(Strict):
    features: Behaviour


class Batch(Strict):
    customer_ids: list[CustomerID] = Field(min_length=1, max_length=200)
