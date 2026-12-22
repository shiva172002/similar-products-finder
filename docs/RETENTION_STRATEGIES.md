# Retention strategies

The Keras output estimates inactivity. [Marketing rules](../backend/services/retention_recommendations.py) turn it into options for human review. The application never sends campaigns. Treat all figures as synthetic demonstration data.

## Reading a customer profile

| Score or eligibility | Interpretation | Example use |
| --- | --- | --- |
| Low, 0 to <30% | Lower estimated risk | Maintain contact frequency, invite referrals or offer discovery |
| Medium, 30 to <60% | Review recent engagement | For loyal buyers, consider points and replenishment reminders |
| High, 60 to <80% | Prioritise review | For high-value buyers, consider a personal offer and feedback. For new buyers, explain the product and test a second-order benefit |
| Very High, 80 to 100% | Highest review band | Verify the history first. This band had no validation observations |
| Already Inactive | No qualifying order in the last 60 days | Review barriers and consider a comeback offer |
| No Purchase History | No net purchases | Guide discovery and onboarding |
| Insufficient History | Source coverage too short | Check the data before targeting |

A customer's RFM segment describes past behaviour across the analysis window. The churn forecast uses a more recent window. A loyal buyer can have high estimated risk, and an At-Risk segment member can already be outside the prediction population. “High-value at risk” requires the High-Value segment and a model score at or above 60%. Priority review orders High and Very High accounts by past spending.

If purchases are declining, review ordering intervals. If net spending is falling, consider lower-priced alternatives. The latest qualifying product seeds the existing similarity endpoint. Check availability and suitability before using a suggestion. The simulator has no account or prior items, so it only applies rules supported by the supplied numbers.

## Example review

On 17 December 2026, CUST0525 was a Loyal customer with an estimated 65.91% probability. The latest 30 days had one order and the preceding 30 had zero. There is no measured percentage decline. Review the purchase timeline and sensitivity comparisons before considering a reward. CUST0015 had the highest estimate among High-Value buyers at 46.36%, which is Medium.

Eight accounts in the top two bands had ₹309,151.90 historical net spending combined. This is the sum of prior purchases associated with those accounts. It does not estimate revenue loss. Summing 808 probabilities yields an expected count of 195.24 under the model. The weak time-based evaluation makes this a poor planning target.

For a future pilot, compare a small authorised outreach group with a random holdout, track incremental repeat purchases and subtract campaign cost. Review consent and contact preferences before any real outreach. No simulator input proves that a particular intervention works.
