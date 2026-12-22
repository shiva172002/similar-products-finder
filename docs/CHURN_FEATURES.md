# Feature reference

Each numerical request needs the ten fields below. Order is fixed by [churn_config.py](../backend/churn_config.py) and [churn_features.json](../backend/models/churn_features.json). JSON keys may arrive in any order. The server selects them by name before checking the scaler's stored order. No ID, contact information, segment, future event or label enters the matrix.

## Worked example

A buyer registered 300 days ago and placed qualifying orders 100, 70, 50, 36 and 10 days ago. Net amounts were ₹500, ₹700, ₹600, ₹400 and ₹800. The last order had a partial refund already reflected in its net amount. D is the snapshot date. A k-day count uses ages 0 through k−1.

| Input | Definition and example | What it measures | Before Z-score |
| --- | --- | --- | --- |
| `days_since_last_order` | D − latest order = 10 | Current inactivity | Raw |
| `customer_tenure_days` | D − registration = 300 | Time as a customer | log1p |
| `total_orders` | Distinct qualifying order IDs within 180 days = 5 | Purchase volume | log1p |
| `average_order_value` | Net sum / order count = 3000 / 5 = 600 | Basket value | log1p |
| `orders_last_30_days` | Count ages <30 = 1 | Recent activity | log1p |
| `orders_last_60_days` | Count ages <60 = 3 | Recent engagement and eligibility | log1p |
| `orders_last_90_days` | Count ages <90 = 4 | Medium-term demand | log1p |
| `average_days_between_orders` | (Oldest age − newest age) / (n−1) = 90 / 4 = 22.5 | Normal order interval | log1p |
| `spending_change_percentage` | 100 × (latest 30-day spend − previous 30-day spend) / previous = 100 × (800−1000)/1000 = −20 | Spending trend | Signed raw |
| `refund_ratio` | Attempts with a positive refund / all order attempts = 1 / 5 = 0.2 | Refund activity | Raw |

POST the example to `/churn/predict`.

```json
{
  "features": {
    "days_since_last_order": 10,
    "customer_tenure_days": 300,
    "total_orders": 5,
    "average_order_value": 600,
    "orders_last_30_days": 1,
    "orders_last_60_days": 3,
    "orders_last_90_days": 4,
    "average_days_between_orders": 22.5,
    "spending_change_percentage": -20,
    "refund_ratio": 0.2
  }
}
```

Inputs must be finite numbers. Provide integer counts, tenure and recency, positive average spend and a refund fraction within [0,1]. The customer must have at least one purchase in the latest 60 days. A gap of zero represents a single order or orders on one day. Account tenure must cover the implied oldest purchase. The cumulative counts must agree with both oldest and newest purchase ages. The simulator derives total spend = average × orders, monthly spend = total / 6 and order change = 100 × (latest − previous) / previous. To test a purchase moving across a window boundary, adjust its window counts and average interval together.

## Missing values and transformations

- With no earlier 30-day orders, set the model spending change to zero. The two counts identify the empty prior period. The profile says “no prior baseline”. With prior purchases and none recently, the change is −100%. A single purchase gives zero mean gap and a missing previous date.
- The API rejects missing inputs. Offline scaling replaces any non-finite cells with training medians, rejects entirely missing training columns, clips to the training minimum and 99.9th percentile, then applies natural log(1+x) to the seven indicated columns. Large simulated values above the cap have identical transformed values.
- Centre each transformed column by its training mean and divide by its population standard deviation. For mean 12 and deviation 4 a raw 20 becomes 2. Use divisor 1 for a constant column. Verify finite float32 results. The NPZ holds the names, medians, bounds, transform mask, means and divisors.
- Window counts preserve different time scales. Total spend duplicates count × average, so it stays out. Scores and trends with sparse denominators stay diagnostic. Validation shuffling indicated little incremental importance for refunds and negative importance for recency. The architecture retains those interpretable inputs as an initial benchmark. Any further selection needs new validation and independent testing.

## Additional diagnostics

[Feature engineering](../backend/services/churn_features.py) also calculates first and previous order ages, maximum, minimum and standard deviation of gaps, seven-day purchases, 180-day purchases, active calendar months, monthly averages, repeat count, order extremes and 30/60/90/180-day net amounts. Counts include distinct orders on the same day. Missing gap statistics and undefined percentage comparisons return null.

The previous 30-day count is the 60-day count minus the 30-day count. In the example order frequency falls 50% from two to one, while average ticket rises 60% from ₹500 to ₹800. Inactivity change compares current recency with recency at D−30 using orders inside the observation window. Product breadth counts distinct products and categories. Repeat rate equals one minus unique products divided by qualifying product lines.

Discounts are already deducted in the data. Sum them separately for reporting, divide by pre-discount gross per qualifying order for the average discount percentage and count the fraction discounted. The cancellation fraction uses fully cancelled attempts. Refund totals include full and partial credits. Shared RFM calculations supply as-of recency, frequency, monetary value and percentile scores. The profile displays the segmentation module's longer history separately from the 180-day feature vector.
