# Four machine learning problems in one shop

**Instructor guide · 60 minutes · Python, FastAPI and browser JavaScript**

Open with this question. “A shopper is looking at an iPhone. What can the shop learn from the product description alone? What changes when we add two years of orders? Which questions require us to wait and observe the future?”

| Business question | One input example | Method | Output |
| --- | --- | --- | --- |
| What else looks like this? | Product 1 | Content-based ranking | Ordered product IDs and similarities |
| Which buyers behave alike? | A buyer’s order history | Unsupervised K-Means | Cluster and business description |
| Who might stop purchasing? | Active buyer on date D | Supervised binary classification | Chance of no order over 60 days |
| How many units will sell? | Product history through D | Supervised time-series regression | 30 daily quantities, sliced to 7, 14 or 30 |

**Teaching goal.** Students should be able to identify the unit of analysis, allowed inputs, output, evaluation method and failure mode of each module.

**Class plan.** Spend 8 minutes on architecture and data, 8 on recommendations, 9 on segmentation, 12 on churn, 13 on forecasting and 10 on tests and discussion. Use the last sections as a lab reference. The examples come from the bundled synthetic snapshot ending 17 December 2026.

[Open the shop](http://127.0.0.1:8000/) · [API explorer](http://127.0.0.1:8000/docs) · [All services](http://127.0.0.1:8000/health?include_segmentation=true&include_churn=true&include_forecast=true)

## 01 · Draw the application architecture

**One application serves four pages and their JSON APIs.** Draw the browser at the top, the Python process in the middle and the local files at the bottom.

```text
Browser   Shop  |  Segmentation  |  Churn  |  Forecast
             HTML + CSS + JavaScript + Chart.js
                         ↕ HTTP / JSON
               Uvicorn → FastAPI application
                    Routes + Pydantic
                 ↙       ↓       ↓       ↘
             Ranking   RFM    Churn    Forecast
                ↓      K-Means   ↓         ↓
             NumPy    sklearn  Dense      LSTM
                ↖        ↑       ↑         ↑
               Pandas tables + saved model bundles
                           ↑
              CSV  |  .keras  |  .npz  |  JSON
```

| Layer | Responsibility | Code to open |
| --- | --- | --- |
| Browser | Inputs, navigation, charts, results, CSV export | `frontend/*.html`, `frontend/js/`, `frontend/css/` |
| HTTP server | Accept requests, serve assets, run startup logic | `tools/launch.py`, `backend/main.py` |
| API | Validate requests, select services, return results or errors | `backend/routes/`, `backend/*schemas.py` |
| Services | Clean data, calculate features, rank, cluster and predict | `backend/services/` |
| Offline jobs | Generate demo data, train, validate and save | `tools/generate_*.py`, `backend/training/` |
| Storage | Local input tables, model parameters, evaluation reports | `backend/data/`, `backend/models/` |

**Ask the class.** If Chrome closes, do the trained weights disappear? No. The weights remain on disk. Restarting Python clears in-memory caches and loads or rebuilds the relevant state.

## 02 · Follow one click across the stack

Open [Sales Forecasting](http://127.0.0.1:8000/sales-forecasting?product_id=1&horizon=7). Select product 1, choose 7 days and open the Network tab in browser developer tools. Click **Generate forecast**.

```json
{"product_id": 1, "horizon_days": 7}
```

1. `sales-forecasting.js` reads the controls. `api.js` uses Fetch to send JSON to `POST /forecast`. GET requests such as the summary put parameters in the URL.
2. Uvicorn receives HTTP traffic and passes it to the FastAPI app. A router maps the path and method to a Python function.
3. Pydantic checks the request. A valid request selects exactly one product or category and one supported horizon. The service checks that the requested item exists.
4. The first forecast request loads validated model files and calculates all product forecasts in a batch. Later requests read the fixed snapshot and slice or aggregate the results.
5. FastAPI serializes the response. The browser renders the history, daily estimates, totals, change and chart. A request counter prevents a slow older response from overwriting a newer choice.
6. Selecting Export CSV creates a local file from the displayed forecast. The app does not submit an order or update inventory.

**Read the result aloud.** “Between 11 and 17 December the sample shows 129 units. Between 18 and 24 December the model estimates 121.96. That is approximately 5.5% lower. We do not yet know future sales.”

**Try a failure.** In Swagger, send both a product and a category. Expect HTTP 422. Send a valid but unknown product ID to get 404. Missing forecast artifacts produce 503. A successful response is 200.

## 03 · What runs when?

| Stage | What happens | Why it matters |
| --- | --- | --- |
| Offline preparation | Data generators produce synthetic examples. Training scripts build time-based examples, fit networks and save reports. | A Python training run can take much longer than a page request. |
| Server startup | The lifespan in `backend/main.py` loads the catalogue, builds product vectors and fits a customer segmentation snapshot. It creates churn and forecast service objects. | The product engine and segmentation are ready for reuse. |
| First model use | The corresponding service imports TensorFlow on demand, checks its bundle and calculates predictions. Extended health requests may trigger this step. | The first request can be slower. A missing network can leave other pages usable. |
| Subsequent requests | The app reuses in-memory state. Churn detail also evaluates feature replacements. Simulated customer inputs invoke inference. | A cached forecast and a new hypothetical churn estimate do different work. |
| Data change | Refresh segmentation to re-read customer data. Refresh churn to rescore. Regenerate and retrain the forecasting bundle if its data changes. Restart after model replacement. | Refreshing scores and training new weights are separate operations. |

**Three file types.** A `.keras` file carries a network and learned weights. A `.npz` archive carries numerical transformations and ordering information. JSON files document feature names, versions, training history, hashes and evaluation results.

**Instructor note.** A checksum catches an accidental file mismatch. Load only trusted artifacts. The application runs locally without authentication or a database. Use synthetic data over loopback. A browser menu is not an access-control mechanism.

## 04 · Technology and the concepts behind it

| Technology used | What students should learn | Where to demonstrate it |
| --- | --- | --- |
| Python and a virtual environment | Modules, functions, classes, type hints, imports, dependency isolation | `.venv`, `requirements.txt`, `backend/` |
| Pandas | Tables, joins, groupby, aggregation, time indexes, pivot, shift, rolling windows | RFM and sales features |
| NumPy | Vectorization, arrays, norms, dot products, broadcasting, transformations and shapes | Similarity scores and sequence generation |
| Scikit-learn | TF-IDF, K-Means, silhouette, logistic regression, metrics and calibration | Product vectors, segmentation and churn evaluation |
| TensorFlow 2.22 and Keras 3.16 | Layers, losses, Adam, batches, validation, callbacks, saving and loading | Dense classifier and LSTM regressor |
| FastAPI, Pydantic, Uvicorn | Routing, ASGI serving, JSON schemas, validation and dependency injection | `/docs` and `backend/routes/` |
| HTML, CSS, Vanilla JavaScript | Forms, DOM events, ES modules, Fetch, async/await, responsive layout, themes | Four pages and shared components |
| Chart.js and Canvas | Plotting data, tooltips, chart cleanup, motion icons, reduced motion | Scatter plots, forecast lines, educational network |
| Pytest, FastAPI TestClient, HTTPX2 | Fixtures, parameterized cases, in-process API requests, assertions | `backend/tests/` |
| Selenium and Chrome | End-to-end interactions, screen emulation, screenshots and downloads | `tools/*browser_tests.py` |

Other supporting tools include Git for change tracking, PowerShell for local commands, `threadpoolctl` for limiting numerical threads and Ruff for Python formatting. The analytics assistant recognizes supported text patterns and calls local APIs. It does not use an external generative AI service.

## 05 · Data model and cleaning

| File in backend/data | Row meaning | Key or relationship |
| --- | --- | --- |
| `products.csv` | 150 catalogue items in 10 categories | Unique product ID, name, brand, category, price, text, image and stock status |
| `customers.csv` | 1,248 synthetic accounts | Customer ID, registration date and profile |
| `transactions.csv` | 12,497 order lines, including non-qualifying activity | Order ID connects lines. Customer and product IDs link to profiles and items. |
| `sales_history.csv` | 164,250 daily product observations | Composite key of date and product ID. Independent forecasting sample. |

**Board diagram.** One customer can have many orders. One order can have multiple product lines. A product can appear on many orders and many dates. The forecast file shares catalogue IDs but is independent of the customer ledger. Adding those two sales sources would double-count fictional activity.

**Money exercise.** A two-unit line costs ₹600 per unit, carries ₹200 discount and a ₹150 partial refund. Its recorded total is ₹1,000. Subtract the refund once for ₹850 net. A second qualifying ₹250 line on the same order brings net spend to ₹1,100 and order frequency to **one**.

The customer cleaner validates identities, dates, quantities, currency precision and arithmetic. It handles duplicate or inconsistent records, prevents purchases before registration, and excludes cancelled and fully refunded lines from qualifying purchases. It keeps valid non-qualifying records for history. The reference date is fixed to the dataset.

**Missing versus zero.** A recorded zero means observation with no units. A missing row might mean an export outage. The sales loader rejects gaps rather than silently treating every missing day as zero.

## 06 · Similar products from vectors

**Flow.** Catalogue → normalized text and labels → four feature blocks → weighted product vectors → cosine similarity → exclude self → sort → top N with reasons.

| Feature block | Representation | Configured weight |
| --- | --- | ---: |
| Category | One-hot indicator | 35% |
| Text | TF-IDF of product name, description, tags and specifications | 30% |
| Price | Min–max scaling and 11 overlapping price bands | 20% |
| Brand | One-hot indicator | 15% |

**One-hot encoding** gives each label its own column. It avoids imposing a numerical order on brands. **TF-IDF** gives more influence to terms that occur in a product but are unusual across the catalogue. A price at band position 2.3 receives 0.7 in band 2 and 0.3 in band 3 before normalization.

The program normalizes each nonempty feature block to unit length, then multiplies by the square root of the weight. A dot product multiplies two such weights, so √w × √w = w. The concatenated vectors are compared by **cosine = (A · B) / (‖A‖ × ‖B‖)**. Zero vectors are guarded. Ties use product ID for consistent ordering.

**Live calculation.** [Compare products 1 and 11](http://127.0.0.1:8000/products/1/compare/11). The iPhone 15 Plus earns 35.00 category points, 24.40 text points, 14.10 price points and 15.00 brand points. Total **88.50% similarity**. The next two results for product 1 are iPhone 14 at 81.82% and Xiaomi 14 at 60.35%.

**Ask.** Does 88.50% mean an 88.50% chance of purchase? No. It measures feature similarity. To evaluate recommendation usefulness we would need relevance judgments or observed engagement. A new product with descriptive attributes can participate without a purchase history.

**Code.** `preprocessing.py` → `feature_engineering.py` → `similarity_engine.py` in `backend/services/`.

## 07 · RFM and customer segmentation

[Open Customer Segmentation](http://127.0.0.1:8000/customer-segmentation). Ask students to decide which customers look similar before showing the clusters.

| Measure | Formula for a qualifying buyer | CUST0525 |
| --- | --- | ---: |
| Recency | Reference date − most recent qualifying date | 23 days |
| Frequency | Distinct qualifying order IDs | 11 |
| Monetary | Sum of net purchases | ₹26,405.75 |

**Two separate uses of RFM.** The display scores each measure in five percentile bands with midpoint ranks for ties. Lower recency is better. This customer's scores are 4, 3 and 3. The code is **433**, the sum is **10/15**. K-Means uses transformed numerical RFM values, not the three-digit code.

1. Apply `log1p(x) = ln(1+x)` to reduce the effect of unusually large values while allowing zero recency.
2. Standardize each transformed column with `z = (value − mean) / standard deviation`. This keeps rupee scale from dominating days and order counts. Constant columns use a safe divisor.
3. K-Means assigns each buyer to the nearest centre and updates each centre to the mean of its assigned rows. Repeat until stable or the iteration limit.
4. Evaluate feasible K values from 2 through 10, using 20 initializations, a 300-iteration cap and seed 42. Check inertia, silhouette and minimum cluster size.
5. Interpret group profiles using business rules. The fitted algorithm supplies group membership. Application logic supplies labels such as Loyal.

**Exercise.** Why keep the 52 customers without qualifying history outside the clusters? Their recency is unknown. A zero value would falsely imply a purchase today.

## 08 · Read the clusters correctly

| Current segment | Buyers | Example ID |
| --- | ---: | --- |
| Loyal | 281 | CUST0097 |
| Potential Loyal | 211 | CUST0791 |
| Inactive | 189 | CUST1235 |
| At-Risk | 182 | CUST0758 |
| High-Value | 173 | CUST1122 |
| New | 160 | CUST0669 |
| No qualifying purchase history | 52 | Outside K-Means |

**Count check.** Six clusters contain 1,196 buyers. Adding the 52 unscored accounts yields 1,248. The qualifying orders total 11,604, with ₹84,093,811.45 net spend in the synthetic ledger.

**Inertia** sums squared distances to assigned centres. More centres generally reduce inertia. The elbow looks for diminishing improvement. **Silhouette** compares cohesion within a group with separation from the closest other group. Values nearer 1 suggest clearer separation. Near zero means group boundaries are less distinct.

The current fit reports **K = 6**, inertia **383.63** and silhouette **0.5227**. The elbow is at 5. The application prefers six interpretable groups when they are near the elbow, within 0.03 of the best eligible silhouette and meet the current minimum of 24 buyers per group. This is a model-selection policy. A silhouette of 0.5227 is not 52.27% accuracy.

**Class discussion.** Why does the Inactive cluster have 189 buyers while the churn screen reports 388 already inactive? One is a name assigned to a cluster based on its overall profile. The other is an individual rule requiring a purchase in the last 60 days.

**Code.** `rfm_analysis.py`, `feature_scaling.py`, `clustering_engine.py`, `segment_labeling.py` and `segmentation_service.py`. [View the live fit](http://127.0.0.1:8000/segments/model-metrics).

## 09 · Turn buyer history into a supervised problem

[Open Churn Prediction](http://127.0.0.1:8000/churn-prediction). Start with the target definition before showing the neural network.

```text
2 Jan 2026                 30 Jun │ 1 Jul               29 Aug
├──── 180 observed days ──────────┤├──── 60 future days ─────┤
                └─ active in 60? ─┘    No purchase → label 1
                            D          Any purchase → label 0
```

The observation window ends on D. Eligibility requires at least one net purchase in D−59 through D. Features use only history available by D. The target uses D+1 through D+60. A date with an incomplete outcome window cannot supply a training label. The fixed current snapshot can be scored even though its outcomes remain unknown.

**Ten model inputs.** Days since last purchase, account tenure, qualifying order count in 180 days, mean net order value, counts in the last 30, 60 and 90 days, mean inter-order gap, spending percentage change between adjacent 30-day windows and the fraction of attempted orders with refunds. Names, emails, IDs, segment labels and future orders are excluded.

**Trend exercise.** Going from eight to two orders gives 100 × (2−8)/8 = −75%. Going from zero to one has no finite percentage baseline. Keep that distinction on screen. The network uses zero spending-change encoding when the prior period is empty, with counts giving context.

**Leakage exercise.** Add a purchase dated 4 July. It can change the outcome for 30 June. It must never change the features computed on 30 June. The ledger lacks refund-event timestamps, so the project assumes recorded adjustments were available on the order date. A production system needs time-stamped events to verify this.

## 10 · Train the churn neural network

**Network.** 10 scaled values → Dense 64 ReLU → dropout 30% → Dense 32 ReLU → dropout 20% → Dense 16 ReLU → one sigmoid probability.

- A neuron computes `z = Σ(wᵢxᵢ) + b`. Weights change the influence of inputs. A bias shifts the result. ReLU returns the larger of zero and z. Sigmoid maps z to `1 / (1 + exp(−z))`. A score of zero gives 0.5.
- Fit missing-value medians and clipping bounds on training rows. Apply log transforms to selected skewed features, then standardize with training means and deviations. Reuse those parameters for validation, test and serving.
- A forward pass produces p. Binary cross-entropy penalizes confident mistakes. For a positive example with p = 0.8, loss is −ln(0.8) ≈ 0.223. Backpropagation computes gradients and Adam updates weights after batches of 32. Dropout masks units during training only.
- Training allowed 100 epochs. Validation loss controlled checkpointing, learning-rate reduction and early stopping. Training ended after 49 epochs with epoch 39 restored.

| Reference dates | Examples | No order | Churn rate |
| --- | ---: | ---: | ---: |
| 15 Jun 2025 – 12 Mar 2026, training | 13,551 | 2,989 | 22.06% |
| 11 May – 30 Jun 2026, validation | 3,542 | 1,075 | 30.35% |
| 29 Aug – 18 Oct 2026, test | 3,448 | 394 | 11.43% |

The training script steps forward by ten days and removes boundary dates so each split's labels finish before the next split's target period. There are 20,541 examples from 1,025 buyers. Examples from the same buyer are related. Validation chooses the binary threshold by F1. Test data estimates later performance.

## 11 · Teach the churn result honestly

**Put this matrix on the board.** Rows are observed outcomes and columns are model decisions at the validation-selected threshold of 16.98%.

| Test outcome | Predicted return | Predicted inactivity |
| --- | ---: | ---: |
| Returned | 660 true negatives | 2,394 false positives |
| No order | 70 false negatives | 324 true positives |

| Metric | Calculation or interpretation | Result |
| --- | --- | ---: |
| Accuracy | (660 + 324) / 3,448 | 28.54% |
| Precision | 324 / (324 + 2,394) | 11.92% |
| Recall | 324 / (324 + 70) | 82.23% |
| F1 | Harmonic mean of precision and recall | 0.2082 |
| ROC-AUC | Ability to rank positive examples above negative ones | 0.5427 |
| PR-AUC | Average precision for the churn class | 0.1317 |
| Brier | Mean squared error of probabilities against 0/1 outcomes | 0.1207 |

**Ask before revealing the answer.** If a marketer can contact only 100 people, is recall enough? No. Of 2,718 positive flags only 324 were true. Precision, contact cost and incremental effect matter.

Always predicting return would achieve 88.57% accuracy and catch zero churn cases. Recency-only logistic regression had ROC-AUC 0.6058, better than the neural network. Full logistic regression scored 0.6017. The shift from 30.35% validation prevalence to 11.43% in testing is a warning. The network also ranks weakly. These results do not justify automatic campaigns.

**Engineering lesson.** A correct implementation can deliver a weak predictive model. Better evidence requires time-stamped outcomes, more periods, fresh hold-outs, calibration checks and comparison against simpler alternatives.

## 12 · Explain one customer

[Open CUST0525](http://127.0.0.1:8000/churn-prediction#customer/CUST0525) · [Try the simulator](http://127.0.0.1:8000/churn-prediction#predict).

**Observed history.** Rahul Yadav has 11 qualifying purchases over the full analysis period. In the latest 180 days there is only one. His last purchase was 23 days ago. The latest 30 days had one purchase worth ₹2,089.05, compared with zero in the preceding 30 days. There is no measured percentage decline here.

**Prediction.** His historical segment is Loyal, while the estimated probability of no purchase over the next 60 days is 65.91%. The labels answer different questions across different windows.

**Display bands.** Low below 30%, Medium from 30% to below 60%, High from 60% to below 80%, Very High from 80% onward. The separate binary cutoff is 16.98%. An estimate of 20% is Low Risk and still crosses the binary cutoff.

**Population check.** 808 eligible + 388 already inactive + 52 with no purchase history = 1,248. Among eligible accounts there are 662 Low, 138 Medium, 8 High and 0 Very High. Summed probabilities give 195.24 expected cases under the model. Historical spend associated with the top two bands is ₹309,151.90. Neither number is an observed future loss.

**How explanations work.** Global importance measures validation ROC-AUC change after shuffling one column five times. Local sensitivity replaces one input at a time with its training median. For this buyer the single-order gap code is zero. Replacing it with 23.33 days reduces the estimate by about 11.31 percentage points. That hypothetical combination may be impossible for one order. The difference does not establish causality.

**Action.** Retention suggestions use explicit rules and the historical segment. Related items come from the existing product engine. The simulator does not write to customer records or contact anyone.

## 13 · Build the forecasting table

[Open Sales Forecasting](http://127.0.0.1:8000/sales-forecasting). Ask why the team used another dataset.

The 730-day customer ledger contains qualifying sales on just 10,238 of 109,500 possible product-days. Without an exhaustive sales ledger we cannot infer that the other 90.65% were true zeros. The project generates a separate sample with seed 42, seasonal changes, weekend variation, product growth or decline, random shocks, occasional spikes and count noise.

**Panel size.** 1,095 consecutive days × 150 products = 164,250 observations from 19 December 2023 through 17 December 2026. There are 4,554 simulated zeros. The target is units sold, not rupee revenue.

| Input at timestamp t | Formula | Reason |
| --- | --- | --- |
| Lag 1, lag 7 | Sales at t−1 and t−7 | Latest and same-weekday behaviour |
| Mean 7, mean 28 | Shift back one day, then average 7 or 28 observations | Recent versus longer level |
| Weekday sine and cosine | sin and cos of 2π × weekday / 7 | Sunday sits next to Monday |
| Month sine and cosine | sin and cos of 2π × (month−1) / 12 | December sits next to January |

**Worked example.** Previous week in chronological order: 10, 12, 15, 13, 16, 11, 14. Yesterday = 14. Same weekday last week = 10. Seven-day moving average = 91 / 7 = 13. Including today's unknown sales would leak the target.

```python
# Each column in this Pandas table is a different product.
past = sales.shift(1)
lag_7 = sales.shift(7)
weekly_mean = past.rolling(7).mean()
```

The application divides sales by that product's mean over the training prefix, floored at one. It reverses this transformation before reporting units. The calendar features are already bounded.

## 14 · From sliding windows to an LSTM

**Trace the shapes.** For each product the model receives 28 time steps with eight values per step. A batch has shape `(batch, 28, 8)`. One sample returns 30 estimates. The oldest step needs 28 earlier observations, so the full raw history requirement is 55 days.

```text
Past daily sales → shifted features → 28 × 8 matrix
                                         ↓
                                 LSTM, 20 units
                                         ↓
                                Dense, 32 ReLU
                                         ↓
                                30 softplus values
                                         ↓
                Restore units → first 7, 14 or all 30 days
```

**Explain memory simply.** At each step, the forget gate controls what stays in the cell state. The input gate decides which proposed updates to store. The output gate controls what memory contributes to the hidden state. The same learned parameters process each time step. Backpropagation through time trains these parameters.

**Why this output?** Softplus, `ln(1 + exp(z))`, gives nonnegative estimates without a ceiling of one. Sigmoid suits a probability. Unit forecasts may exceed one. A fractional demand estimate is an expected quantity. Round an inventory order when required, not the evaluation inputs.

**Direct forecasting.** The model produces all 30 days in one pass. It never needs tomorrow's observed quantity to predict the day after. Category forecasts add aligned product estimates before rounding. Category evaluation compares these sums against actual category totals.

**Training.** Seed 42, Adam at 0.003 initially, mean squared loss, batch size 256, validation monitoring, early stopping and learning-rate reduction. The saved run completed 35 epochs, best epoch 35, about 38 seconds of fitting on the original machine. The shared model was fitted to 26,700 product sequences. Both validation and testing have 750 sequences.

## 15 · Measure forecast quality

Training targets run 12 February 2024 to 18 February 2026. Validation targets run 21 February to 20 July 2026. Testing covers 21 July to 17 December 2026. Validation and testing each contain five separate 30-day blocks. At each origin past observations up to that date are available. Weights remain frozen.

| Days per origin | LSTM MAE | LSTM RMSE | Last value RMSE | Repeat week RMSE | 7-day mean RMSE | LSTM MAPE |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 7 | 3.97 | 5.45 | 7.61 | 7.25 | 6.14 | 28.81% |
| 14 | 4.02 | 5.59 | 7.79 | 7.36 | 6.24 | 29.00% |
| 30 | 4.10 | 5.68 | 7.97 | 7.51 | 6.36 | 29.86% |

**Read carefully.** The numbers above pool daily product errors across the first 7, 14 or 30 days of each block. A 30-day RMSE of 5.68 is a daily product quantity error measure. It is not an error of 5.68 on a monthly total.

- **MAE** averages absolute error. **MSE** averages squared error. **RMSE** takes the square root of MSE, giving large misses extra influence.
- **MAPE** averages 100 × absolute error / actual over positive actuals. For 30 days, 642 of 22,500 product-days had zero actual sales and were excluded only from MAPE. Never interpret 100 − MAPE as accuracy.
- **WAPE** divides total absolute error by total observed units. **Bias** averages forecast − actual. Product 30-day WAPE was 22.39% and bias was −0.21 units. Category 30-day RMSE was 29.70 and MAPE was 8.08%. The aggregation level changes the scale.

**Board exercise.** Actual [0, 4], forecast [1, 2]. Absolute errors [1, 2]. MAE = 1.5, MSE = 2.5, RMSE ≈ 1.58, MAPE = 50% on one valid row, WAPE = 75%, bias = −0.5. Discuss why the percentages differ.

## 16 · Live forecasting lab

Open [the dashboard](http://127.0.0.1:8000/sales-forecasting) and choose **7 days**. Read the solid history and dashed future separately.

| Product | Previous seven days | Forecast for 18–24 Dec 2026 |
| --- | ---: | ---: |
| Apple iPhone 15, ID 1 | 129 | 121.96 |
| Sony WH-1000XM5, ID 2 | 171 | 160.29 |
| Nike Air Max 270, ID 3 | 138 | 126.82 |

**Switch to [Backtest](http://127.0.0.1:8000/sales-forecasting?product_id=1&horizon=7#backtest)**. Set the reference to 17 November 2026. These dates already have outcomes. Ask students to identify the biggest miss.

| Nov 2026 | 18 | 19 | 20 | 21 | 22 | 23 | 24 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Forecast | 14.83 | 14.92 | 15.26 | 18.33 | 18.04 | 15.29 | 14.73 |
| Actual | 27 | 18 | 16 | 9 | 17 | 19 | 19 |

The total forecast was 111.39 versus 125 observed units. The biggest error was the first day, under by about 12.17. Daily MAE was 4.91 and RMSE 6.31. Calculations use full precision before formatting.

**Switch to [Inventory planning](http://127.0.0.1:8000/sales-forecasting?product_id=1&horizon=7#inventory)**. Use 100 units on hand, 10 safety units and 5 lead-time days. With 121.96 units of projected sales, the suggested order is max(0, ceil(121.96 + 10 − 100)) = **32 units**. Approximate coverage is 100 ÷ (121.96 / 7) = 5.74 days. Reorder point uses the first five daily forecasts plus safety stock.

Inventory is an explicit simulation because the catalogue records stock status without reliable unit counts. It assumes no incoming stock. The model estimates demand. The calculator applies a policy and creates no order.

## 17 · API map and frontend flow

[Open Swagger](http://127.0.0.1:8000/docs) and select **Try it out**. The application uses one origin. The browser requests data when the user changes the page or a control.

| Area | Routes and use |
| --- | --- |
| Catalogue | GET `/products`, `/products/{id}`, `/categories`, `/brands`, `/stats` and `/showcase` for search, filters and browsing |
| Ranking | GET `/products/{id}/similar?top_n=3` and `/products/{id}/compare/{other_id}` |
| Customers | GET `/customers`, `/customers/{id}`, `/customers/{id}/segment` and `/customers/{id}/transactions` |
| Segmentation | GET `/segments/summary`, `/segments/analytics`, `/segments/model-metrics` and `/segments/{segment_id}/customers`. POST `/segments/refresh` rebuilds the snapshot. |
| Churn | GET `/churn/summary`, `/churn/customers`, `/churn/customer/{id}`, `/churn/analytics`, `/churn/model-metrics`, `/churn/feature-importance` and `/churn/retention/{id}` |
| Churn inference | POST `/churn/predict` accepts an ID or the ten features. POST `/churn/predict-batch` accepts 1–200 IDs. POST `/churn/refresh` rescores. Use the UI for refresh operations. |
| Sales | POST `/forecast` with a product ID or category plus horizon. GET `/forecast/summary`, `/forecast/model-metrics` and `/forecast/backtest` |
| Diagnostics | GET `/health` retains the original response. Add `include_segmentation=true`, `include_churn=true` and `include_forecast=true` for individual services. |

**Frontend code tour.** `app.js` controls shopping interactions, `components.js` renders product details, `api.js` centralizes Fetch timeouts and errors, and `chat.js` handles chat interaction. Each analytics page has its own controller. The pages reuse styles, charts and motion icons. Theme preference is stored locally. The shopping chat has no customer analytics callback.

## 18 · How the software was tested

**Fresh verification.** The project test suite completed with **143 passed** in 30.40 seconds in this teaching-guide run. The count includes parameterized cases. Browser scripts run separately. Times vary by machine.

| Test file under backend/tests | Cases | What to explain |
| --- | ---: | --- |
| `test_data.py` | 6 | Catalogue parsing, cleaning and invalid data |
| `test_similarity.py` | 18 | Encoding, vectors, independent similarity calculation, ranking, ties and unknown products |
| `test_api.py` | 36 | Catalogue API results, filters, validation, health and error behaviour |
| `test_rfm.py` | 6 | Qualifying orders, refunds, grouping and customer scores |
| `test_clustering.py` | 17 | Scaling, group selection, repeatability and small datasets |
| `test_segmentation_api.py` | 24 | Customer data, filters, transactions, refresh and compatibility |
| `test_churn_features.py` | 4 | Purchase windows, target boundaries, future-order isolation and scaling |
| `test_churn_api.py` | 13 | Saved weights, risk cutoffs, real inference, simulation, batch, eligibility and failure isolation |
| `test_forecast.py` | 19 | Dates, lags, shapes, leakage, metrics, horizon validation, category sums and unavailable artifacts |

**How Pytest works here.** Fixtures load reusable data. Small constructed examples have known answers. Parameterization repeats the same assertion at multiple boundaries. FastAPI TestClient runs requests against the real application in-process. Temporary paths isolate deliberately incomplete bundles. Floating-point results use tolerances.

**Ask.** Could 143 passing tests coexist with a poor model? Yes. Tests can establish that the code computes the intended quantity. Independent outcomes establish whether that quantity is useful.

## 19 · Show students how to design tests

Use the pattern **Arrange → Act → Assert**. Arrange known inputs, run a single operation, then compare with an independently derived expectation.

| Test | Arrange and act | Expected result |
| --- | --- | --- |
| Time leakage | Change all sales at index 60 and later to 99,999. Rebuild the input for the forecast that starts at 60. | Earlier input arrays are identical. |
| Product isolation | Product A has values 0…99. Product B has 1,000…1,099. At index 60 inspect the first lag. | A = 59, B = 1,059. |
| Churn boundary | Put a qualifying order exactly 60 days after D. Move it to day 61. | Label changes from 0 to 1. Historical features stay the same. |
| Zero sales | Use actual [0,4] and forecast [1,2]. | MAPE skips one observation. RMSE still includes both. |
| Category reconciliation | Request a category and sum all product forecasts in that category for the same horizon. | Totals agree within numerical tolerance. |
| Save and restore | Save the classifier, reload, feed identical arrays. Separately recompute the forecast report. | Classifier scores match within tolerance. The recorded forecast evaluation reproduced the saved metrics. |
| Missing model | Point the forecast service at an empty test directory. | Forecast summary returns 503 while the product API returns 200. |

**Small live lab.** Show the relevant tests and run them from the repository root.

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests/test_forecast.py -v
.\.venv\Scripts\python.exe -m pytest backend/tests/test_churn_features.py -v
.\.venv\Scripts\python.exe -m pytest -q
```

**Extra exercise.** Write a test asserting that the seven-day output matches the first seven unrounded values of the 30-day response for the same product. Ask why the input date and model version must be identical.

## 20 · Browser tests and debugging stories

**Evidence from the implementation run.** The four saved Selenium logs show successful final runs. These are earlier browser results, separate from the fresh Pytest run. The scripts use headless Chrome against a running FastAPI server, wait for visible elements, exercise controls and inspect chart data or console errors.

| Script in tools | Interaction examples |
| --- | --- |
| `browser_tests.py` | Search, sorting, filters, recommendations, compare tray, shopping assistant, theme, images and fallbacks |
| `segmentation_browser_tests.py` | Real segment counts, drill-down, search by name and ID, pagination, filtered CSV, RFM details and charts |
| `churn_browser_tests.py` | Risk selection, downloads, sensitivity, forecasts for hypothetical buyer behaviour, scenario comparison and assistant |
| `forecast_browser_tests.py` | Three product examples, horizon changes, category selection, CSV download, backtest, inventory view, training curves and forecast chat |

**Responsive testing.** The sales script checked 14 viewport sizes. Widths were 320, 360, 375, 390, 430, 768, 820, 1,024, 1,251, 1,280, 1,321, 1,366, 1,440 and 1,920 pixels. It alternated themes and checked horizontal overflow, chart rendering and console errors. These are emulated Chrome viewports. They do not certify every real device or accessibility requirement.

**Debugging story 1.** The JSON request used an integer horizon, while query parameters arrived as strings. The browser received 422. The solution validated the three permitted query strings and converted them to integers.

**Debugging story 2.** At 1,280 pixels the chat button overlapped the theme control. A screenshot and overflow assertion revealed the issue. The compact menu now covers this width and a browser test opens it.

**Limits.** These checks do not measure real commercial outcomes, load at production scale, penetration resistance or long-term model drift. Customer data remains synthetic.

## 21 · Run the class practically

**Before class.** Open the repository in VS Code and use the existing virtual environment. The examples below require no package installation. For browser tests, Chrome, Selenium and a compatible driver must already be available. Start one server only. If the app is already running, go directly to the second terminal.

```powershell
# Terminal 1 — project root
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

```powershell
# Terminal 2 — inspect actual results
$b = 'http://127.0.0.1:8000'
Invoke-RestMethod "$b/health?include_segmentation=true&include_churn=true&include_forecast=true"
(Invoke-RestMethod "$b/products/1/similar?top_n=3").recommendations
(Invoke-RestMethod "$b/customers/CUST0525").rfm
Invoke-RestMethod "$b/churn/predict" -Method Post -ContentType 'application/json' -Body '{"customer_id":"CUST0525"}'
$r = Invoke-RestMethod "$b/forecast" -Method Post -ContentType 'application/json' -Body '{"product_id":1,"horizon_days":7}'
$r.forecast | Format-Table
```

```powershell
# Evaluate saved models without fitting new weights
.\.venv\Scripts\python.exe -m backend.training.evaluate_churn_model
.\.venv\Scripts\python.exe -m backend.training.evaluate_forecast_model
```

```powershell
# Run browser suites with installed drivers only
$env:SE_OFFLINE = 'true'
$env:SE_AVOID_STATS = 'true'
.\.venv\Scripts\python.exe tools/browser_tests.py
.\.venv\Scripts\python.exe tools/segmentation_browser_tests.py
.\.venv\Scripts\python.exe tools/churn_browser_tests.py
.\.venv\Scripts\python.exe tools/forecast_browser_tests.py
```

**Optional retraining lab.** Use a separate class copy and stop its server before replacing weights. Run `python -m backend.training.train_churn_model` or `python -m backend.training.train_forecast_model` with that copy's environment activated. Regular demonstrations need neither training command. The preparation scripts `tools/generate_customers.py` and `tools/generate_sales_data.py` can change datasets. Leave the supplied samples intact during a normal lesson.

## 22 · Questions for students and answer key

1. **Which module works with product descriptions and no buyer history?** The content-based recommender. It encodes the catalogue and ranks vectors.
2. **Why should brand IDs not be treated as ordinary numbers?** ID differences carry no natural distance. One-hot encoding avoids imposing an order.
3. **Why scale RFM?** K-Means uses distances. Large monetary magnitudes could overwhelm days and counts.
4. **Who supplied the cluster names?** Business logic interprets learned cluster profiles. K-Means itself returns cluster assignments.
5. **Can a loyal buyer have high churn risk?** Yes. The group summarizes historical behaviour. The classifier estimates a specific future event.
6. **Why do we need a validation set and a test set?** Validation helps select model settings. Test outcomes measure performance after those decisions.
7. **Why is 88.57% accuracy misleading here?** A classifier predicting return for everyone misses all 394 churn events.
8. **What is future leakage?** Using information unavailable at prediction time. Examples include a rolling average that contains the target day or a scaler fitted using test rows.
9. **Why use one LSTM for 150 products?** Per-product scaling makes shared learning practical. It reduces training overhead, though unusual products may need individual models.
10. **Why can a forecast contain 121.96 units?** It is an estimate of expected quantity. A purchase-order policy decides how to convert that estimate to whole units.
11. **Does a passing browser test prove useful predictions?** No. It checks the user workflow. Independent evaluation measures forecasting or classification performance.
12. **What would you improve first?** Obtain reliable time-stamped sales, stock and refund events. Compare against simple baselines on new periods, monitor changes, and add access controls before using real records.

**Closing line.** “For every ML system, ask what one row represents, what was known at the time, which answer the model produces, and what evidence would convince us that the answer helps.”

**Further reading in this project.** [RFM](RFM_ANALYSIS.md) · [Business labels](SEGMENT_DEFINITIONS.md) · [Churn architecture](CHURN_PREDICTION.md) · [Churn inputs](CHURN_FEATURES.md) · [Classifier evaluation](MODEL_EVALUATION.md) · [Retention rules](RETENTION_STRATEGIES.md) · [Sales forecasting](SALES_FORECASTING.md)
