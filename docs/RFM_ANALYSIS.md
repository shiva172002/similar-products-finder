# From an order to a customer segment

Customer segmentation groups shoppers who behave similarly. Two people buying the same laptop may belong to different groups if one has just signed up and the other has regularly placed orders for a year. The product finder compares products. The customer model compares purchasing histories.

This guide follows **CUST1122**, a synthetic customer selected by the fitted model for the High-Value demo. Use the [customer response](http://127.0.0.1:8000/customers/CUST1122/segment) and [order history](http://127.0.0.1:8000/customers/CUST1122/transactions?page_size=50) to check each step while the app runs.

## 1. Decide which purchases count

The inclusive window runs from **18 December 2024 to 17 December 2026**. The [configuration](../backend/config.py) sets the snapshot date, so opening the app tomorrow will produce the same recency values. The training timestamp records when the calculation ran and can change independently.

[Customer preprocessing](../backend/services/customer_preprocessing.py) checks IDs, relationships, dates, amounts and statuses. An exact duplicate row is removed. The same order ID may legitimately contain multiple different products. Each line must represent a separate product, with quantity recording repeated units. If an order contains a conflicting customer, date or invalid line, the whole order is skipped to avoid counting part of an unreliable bill.

| Calculation for order ORD008827 | Amount |
| --- | ---: |
| 1 unit at ₹3,799 | ₹3,799.00 |
| Subtract the line discount | −₹189.95 |
| Stored total after discount | ₹3,609.05 |
| Subtract the partial refund | −₹1,443.62 |
| Net qualifying purchase | **₹2,165.43** |

The stored total already includes the discount. A cancelled line contributes zero. For other lines, subtract the refund once and keep only positive net amounts. A fully refunded purchase makes no contribution to any RFM feature. Valid cancelled and refunded records remain visible in purchase history.

## 2. Aggregate three RFM features

```mermaid
flowchart TD
    A[Customers and transaction lines] --> B[Validate and remove duplicates]
    B --> C[Keep valid orders in the analysis window]
    C --> D[Calculate net amount on each line]
    D --> E{Positive net and active order?}
    E -->|No| H[History only]
    E -->|Yes| F[Group qualifying lines by customer]
    F --> R[Last date gives recency]
    F --> Q[Distinct order IDs give frequency]
    F --> M[Sum net paise for monetary value]
    R --> J[Join results to all accounts]
    Q --> J
    M --> J
    J -->|No qualifying orders| N[No Purchase History]
    J -->|Buyer| S[Calculate descriptive scores]
    J -->|Buyer| V[Transform numerical RFM features for K-Means]
```

The [RFM function](../backend/services/rfm_analysis.py) groups the qualifying lines by customer ID. Pandas computes three values in a single aggregation.

| Measure | Formula | CUST1122 |
| --- | --- | --- |
| Recency, R | Reference date − latest qualifying purchase date | 17 Dec 2026 − 10 Dec 2026 = **7 days** |
| Frequency, F | Number of distinct qualifying order IDs | 27 orders − 2 cancellations − 1 full refund = **24** |
| Monetary value, M | Sum of qualifying net line amounts | ₹3,45,584.80 after discounts − ₹1,443.62 refunded = **₹3,44,141.18** |

The code adds integer paise internally. Two products on one order add both net amounts to M and just one order to F. The average order value is ₹3,44,141.18 ÷ 24 = **₹14,339.22**. This customer registered on 7 April 2025, giving 619 days of account tenure. The first qualifying order was on 2 May 2025.

Of the 1,248 registered customers, 1,196 have qualifying purchases. The remaining 52 have **No Purchase History** in this window. Their RFM features, scores and cluster IDs remain null. Assigning them a recency of zero would incorrectly describe a purchase today.

## 3. Score RFM for a quick comparison

Each score ranges from 1 to 5. Rank the buyers from least to most desirable on each feature, starting at rank 1. For recency, larger day counts come first because fewer days is better. For frequency and spending, smaller values come first. Tied values share their average rank.

```text
percentile = (average rank − 0.5) ÷ number of buyers
score = 1 + floor(5 × percentile)
```

| Feature | Average rank for CUST1122 | Percentile | Score |
| --- | ---: | ---: | ---: |
| Recency | 1,050.5 | 87.79% | 5 |
| Frequency | 1,115 | 93.19% | 5 |
| Monetary value | 1,141 | 95.36% | 5 |

For example, (1,050.5 − 0.5) ÷ 1,196 ≈ 0.8779, giving 1 + floor(4.3896) = 5. Reading the three scores in order gives code **555**. Adding them gives **15/15**. If everyone has identical frequency, the shared percentile is 50% and everyone receives a frequency score of 3.

These scores summarize relative standing. Clustering starts from the original values **[7, 24, 344141.18]**. Two buyers with the same three scores can still land in different clusters because their underlying values differ.

## 4. Give the three features comparable scales

K-Means compares distances. In rupees, even an ordinary order can be thousands of units larger than a difference of a few days. [RFMScaler](../backend/services/feature_scaling.py) handles two problems separately.

1. Apply `np.log1p(x)`, which computes ln(1 + x). This compresses long spending tails while leaving a valid zero recency at zero.
2. For each logged column, compute the mean μ and population standard deviation σ with NumPy. Transform each value with **z = (ln(1 + x) − μ) ÷ σ**. A constant column uses divisor 1 and contributes zero across the training rows.

| Feature | Raw | ln(1 + x) | Logged mean | Logged standard deviation | z |
| --- | ---: | ---: | ---: | ---: | ---: |
| R | 7 | 2.07944 | 3.73872 | 1.47421 | −1.12553 |
| F | 24 | 3.21888 | 2.04792 | 0.86669 | 1.35107 |
| M | 344141.18 | 12.74881 | 10.05099 | 1.58998 | 1.69677 |

A negative recency z-score means a shorter gap than the typical logged gap. It does not indicate a negative number of days. The [model metrics](http://127.0.0.1:8000/segments/model-metrics) expose the means and divisors in R, F, M order. Reuse the fitted parameters to transform additional records consistently.

## 5. Fit and compare K-Means models

```mermaid
flowchart TD
    A[One standardized RFM row per buyer] --> B[Find feasible K values from 2 to 10]
    B --> C[Fit K-Means using 20 initializations per K]
    C --> D[Measure inertia, silhouette and smallest group]
    D --> E[Find the bend in the inertia curve]
    E --> F{Any eligible model?}
    F -->|No| G[Keep buyer RFM and mark unclassified]
    F -->|Yes| H[Choose K using separation, elbow and business target]
    H --> I[Predict nearest centers in three dimensions]
    I --> J[Summarize groups using original values]
    J --> K[Assign business names and select demo customers]
```

In [clustering_engine.py](../backend/services/clustering_engine.py), each model alternates two operations. Assign each shopper to the nearest center, then replace each center with the mean of its assigned vectors. Repeat until the centers stabilize or the run reaches 300 iterations. The model tries 20 initializations with random seed 42 and keeps the solution with the lowest inertia for that K.

**Euclidean distance** measures the straight-line gap between a point and a center. For CUST1122, the nearest fitted center is approximately [−1.09730, 1.32905, 1.58839].

```text
distance = √((Rz − Rc)² + (Fz − Fc)² + (Mz − Mc)²)
         ≈ √((−0.02823)² + 0.02202² + 0.10838²)
         ≈ 0.11414
```

The next-closest center is about 1.73992 units away. The nearest center determines membership. Each scatter plot shows only two dimensions, so points that overlap in one chart can belong to different groups.

### Why six groups here?

**Inertia** adds the squared distances from each customer to their assigned center. Adding centers generally lowers inertia. The elbow method looks for diminishing returns. The implementation rescales the K axis and the total drop in inertia to the interval from 0 to 1. It finds the largest gap between the curve and the straight line through its endpoints.

**Silhouette** measures separation. For a buyer, let a be the mean distance to other members of their group, and b the smallest mean distance to members of any other group. Their silhouette is (b − a) ÷ max(a, b). CUST1122 has a ≈ 0.5130 and b ≈ 1.7715, yielding **0.7104**. The model score averages individual silhouettes. Values near 1 indicate good separation, values near 0 indicate overlap and negative values suggest a closer neighboring group.

| K | Inertia | Mean silhouette | Smallest group |
| ---: | ---: | ---: | ---: |
| 2 | 1,874.30 | 0.4332 | 469 |
| 3 | 1,318.44 | 0.4253 | 189 |
| 4 | 743.80 | 0.5096 | 181 |
| 5 | 522.14 | 0.5199 | 171 |
| **6** | **383.63** | **0.5227** | **160** |
| 7 | 338.97 | 0.5046 | 53 |
| 8 | 304.97 | 0.4697 | 53 |
| 9 | 274.43 | 0.4511 | 53 |
| 10 | 252.34 | 0.4534 | 37 |

1. Evaluate up to the smallest of 10, the number of distinct vectors and the number of buyers minus one. Skip empty clusters.
2. Require positive mean silhouette and at least max(2, ceiling(2% of buyers)) members in every group. This snapshot requires **24**.
3. Shortlist eligible models within 0.03 of the best eligible silhouette. Prefer the six-group business target if shortlisted and within one step of the elbow. Otherwise choose the shortlisted K nearest the elbow, breaking ties by higher silhouette then smaller K.
4. Without a clear elbow, take the highest eligible silhouette. When no partition qualifies, keep RFM available and leave buyers unclassified.

The elbow lies at K = 5. Six groups have the highest silhouette and enough members, so the dashboard uses **K = 6**. The size threshold and tolerance are project choices that can be revisited for another business.

## 6. Explain the result to a business user

The High-Value group averages 9.43 days since purchase, 23.69 orders and ₹3,11,838.17 in spending. The [business labeling step](../backend/services/segment_labeling.py) uses these original-unit averages and compares them with buyer percentiles. Numeric cluster IDs depend on the fitted partition. They carry no business meaning on their own.

The plot center differs from an arithmetic average because the model worked in log space. Inverting each center coordinate with `expm1(z × σ + μ)` gives approximately 7.34 days, 23.53 orders and ₹2,89,667.54 for this group. The API exposes both the model center and the ordinary averages. Each demo customer is the actual group member closest to its center in standardized space.

A segment summarizes observed behavior within the window. It cannot establish why someone stopped buying or whether a promotion will work. Real deployment requires access controls, privacy review, monitoring and validation against business outcomes. See [segment definitions](SEGMENT_DEFINITIONS.md) for interpretations and suggested actions.
