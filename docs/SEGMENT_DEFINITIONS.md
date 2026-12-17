# Reading the customer segments

K-Means groups buyers by recency, frequency and net spending. The [labeling function](../backend/services/segment_labeling.py) then interprets each group’s **average behavior**. A customer can differ from the group average. Labels describe this snapshot and can change after a refit.

The synthetic snapshot ends on **17 December 2026**. The following examples are real rows from the demo CSVs, selected by their proximity to each fitted center.

| Segment | Typical behavior and business importance | Example buyer | Suggested action |
| --- | --- | --- | --- |
| High-Value Customers | Recent, frequent purchases and high spending. These 173 buyers contribute 64.15% of net revenue. | [CUST1122](http://127.0.0.1:8000/customers/CUST1122/segment) · 7 days since purchase · 24 orders · ₹3,44,141.18 | Offer early access, VIP benefits or premium product alternatives. |
| Loyal Customers | Regular repeat purchases and established demand. The largest group has 281 members. | [CUST0097](http://127.0.0.1:8000/customers/CUST0097/segment) · 29 days · 13 orders · ₹46,918.85 | Reward repeat purchases with points and invite referrals. |
| New Customers | Recent first order, few purchases and short account tenure. The second purchase is an opportunity to build a relationship. | [CUST0669](http://127.0.0.1:8000/customers/CUST0669/segment) · 6 days · 1 order · ₹2,790 | Provide onboarding help and a second-order incentive. |
| Potential Loyal Customers | Several recent purchases and moderate spend. Further orders could strengthen the relationship. | [CUST0791](http://127.0.0.1:8000/customers/CUST0791/segment) · 36 days · 5 orders · ₹15,505.15 | Recommend complementary products or explain membership benefits. |
| At-Risk Customers | Meaningful past purchases followed by a long gap. The group still accounts for 13.83% of window revenue. | [CUST0758](http://127.0.0.1:8000/customers/CUST0758/segment) · 200 days · 11 orders · ₹52,272.40 | Ask for feedback and test a targeted win-back offer. |
| Inactive Customers | Few orders, limited spend and extended inactivity. Recovery may require a different approach from previously frequent shoppers. | [CUST1235](http://127.0.0.1:8000/customers/CUST1235/segment) · 334 days · 2 orders · ₹4,218.20 | Review contact preferences and consider a small reactivation offer. |

## How a group earns its name

The rules use cluster averages in original units. In this snapshot the typical frequency threshold is 8 orders, the larger of 3 and the buyer median. Median buyer spending is ₹27,327.60. The 75th percentiles are 14.25 orders and approximately ₹59,377.37.

1. For groups averaging **at least 90 days since purchase**, meeting both typical frequency and median spending gives At-Risk. Lower frequency with spending at or below the median gives Inactive. Mixed patterns receive the broader label Lapsed Buyers.
2. For groups averaging **under 90 days and fewer than three orders**, New requires a first purchase within 60 days and account age within 90 days on average. Other low-frequency groups are Occasional Buyers.
3. For groups averaging **under 90 days and at least three orders**, High-Value requires average recency of 45 days or less, frequency and spending at or above their respective 75th percentiles, and spending above the median. Of the rest, groups reaching typical frequency are Loyal. Remaining repeat buyers are Potential Loyal.

If several clusters fit one description, the lower-spending clusters get a spending-rank suffix. The numeric cluster ID never determines the name.

**No Purchase History** covers the 52 accounts with no qualifying net purchase. These accounts have no RFM scores or model membership. **Unclassified** covers buyers when the data cannot support a valid partition. Neither status is a K-Means segment.

All actions are suggestions for human review. This application sends no campaigns. See the [RFM and model walkthrough](RFM_ANALYSIS.md) for the exact calculations and limitations.
