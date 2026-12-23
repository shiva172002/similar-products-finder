# Technical interview preparation

160 questions with concise sample answers. Practice explaining the source, method and limitation in your own words.

## Architecture

**1. What does one server own?**

The catalog, five UI pages and their HTTP APIs.

**2. What is the entry point?**

backend.main:app builds FastAPI.

**3. Why an app factory?**

Tests supply isolated app configurations.

**4. What happens in lifespan?**

The catalog engine and segmentation snapshot initialize.

**5. What loads lazily?**

The churn, forecast and review services load their trained bundles on demand.

**6. What shares an origin?**

The server renders pages and serves JSON over the same scheme, host and port.

**7. What is static?**

Frontend source, images, fonts and bundled chart assets.

**8. What is synthetic?**

The customer, transaction, sales and review fixtures used in demonstrations.

**9. Why run one worker?**

Process-local sessions and caches are consistent within one worker.

**10. How does one failed model affect the rest?**

Its service can return 503 while the catalog stays available.

## Recommendation

**11. What recommendation signal is used?**

Product content, including category, description, brand and price.

**12. What are feature weights?**

35% category, 30% text, 20% price and 15% brand.

**13. Why square-root weights?**

The dot product acts on both weighted vectors, yielding the full weight.

**14. Define cosine similarity.**

Dot product divided by the product of Euclidean norms.

**15. Why use overlapping price bands?**

Nearby prices receive graded rather than entirely discrete similarity.

**16. What is a one-hot vector?**

A categorical vector with one active indicator.

**17. What is TF-IDF?**

A term weight that discounts words common across documents.

**18. How does top-N work?**

Score eligible candidates, exclude the source and sort.

**19. How are ties handled?**

Use a stable product ID ordering.

**20. How would you measure user value?**

Collect relevance judgments or run controlled experiments on recommendation outcomes.

## Customer data

**21. What is an order line?**

A record for one product within an order.

**22. Can an order ID repeat?**

Yes. Several products can appear in the same order.

**23. What does net amount represent?**

The discounted total after applicable refunds.

**24. Why exclude cancellations?**

They do not represent qualifying completed behavior.

**25. How do you handle partial refunds?**

Preserve positive net transactions and use refunded-adjusted values.

**26. Why check IDs?**

Orphan keys would invalidate joins and drilldowns.

**27. What is a reference date?**

A fixed date used to derive snapshot-relative features.

**28. Why retain nonbuyers?**

They remain visible as accounts without qualifying history.

**29. Why use synthetic profiles?**

They make examples reproducible and keep real customer data out of the repository.

**30. What are fixture limitations?**

They encode generator assumptions and omit many real purchase patterns.

## RFM and K-Means

**31. Define R.**

Days since the most recent qualifying purchase.

**32. Define F.**

Count of distinct qualifying orders.

**33. Define M.**

Net qualifying spend in INR.

**34. Why scale?**

Euclidean distance would otherwise be dominated by large-scale features.

**35. Why log1p?**

It compresses heavy tails and accommodates zero.

**36. What is a centroid?**

The coordinate-wise mean of a cluster in model space.

**37. What does inertia measure?**

Within-cluster squared distance to centroids.

**38. What does silhouette measure?**

Relative cohesion versus separation.

**39. Which k was chosen?**

Six on the reference snapshot.

**40. How should labels be interpreted?**

Business descriptions summarize profiles. They are not supervised ground truth.

## Churn design

**41. Define churn label.**

No qualifying purchase in the 60-day prediction window after the cutoff.

**42. Who is eligible?**

Customers with enough observation history and a recent qualifying purchase.

**43. What is the observation period?**

180 days of pre-cutoff behavior.

**44. Why purge split boundaries?**

Nearby snapshots can have overlapping future target periods.

**45. What features are used?**

Recency, tenure, order history, spend changes and refund-related information.

**46. Why normalize features?**

Comparable scales help optimization and stabilize extreme values.

**47. Which network layers are used?**

Dense 64, Dense 32 and Dense 16 before a sigmoid, with dropout in the hidden stack.

**48. What does sigmoid return?**

A scalar between zero and one.

**49. What is the output used for?**

Risk prioritization demonstrations and scenario comparison.

**50. Does observed association prove causality?**

It describes a relationship. A causal effect requires a stronger design.

## Churn evaluation

**51. What is precision?**

True positives divided by all positive predictions.

**52. What is recall?**

True positives divided by all actual positives.

**53. What is F1?**

Harmonic mean of precision and recall.

**54. What is ROC-AUC?**

A threshold-independent measure of how often positives are ranked above negatives.

**55. What is average precision?**

A summary of precision across recall levels.

**56. What was churn ROC-AUC?**

About 0.543 in the recorded holdout.

**57. What was churn precision?**

About 11.9% at the selected threshold.

**58. Why report Brier score?**

It measures squared error of probability predictions.

**59. What is the simple baseline?**

A recency-based logistic classifier.

**60. How would you improve deployment readiness?**

Validate on representative data and calibrate before choosing an operational threshold.

## Demand forecasting

**61. What is forecast granularity?**

One day per product, with category sums.

**62. What horizons are exposed?**

Seven, fourteen and thirty days.

**63. What is a lag?**

An observation shifted from an earlier time.

**64. Why shift rolling averages?**

To exclude present or future values from features at prediction time.

**65. Why transform calendar values cyclically?**

Sine and cosine keep adjacent cycle endpoints near one another.

**66. What is a direct forecast?**

One forward pass produces all horizon values.

**67. Why use softplus?**

It produces nonnegative forecast quantities.

**68. When are categories aggregated?**

Per-product outputs are summed after inference.

**69. What is RMSE?**

Square root of the mean squared error, in the original units.

**70. What is simulated inventory?**

A stock planning calculator, independent from real inventory systems.

## Review preprocessing

**71. What text cleaning is done?**

Unicode normalization, markup and URL removal, case normalization, expansion and whitespace handling.

**72. Why preserve negation?**

Not good conveys a different sentiment from good.

**73. What is tokenization?**

Splitting normalized text into reusable units.

**74. What is a bigram?**

Two adjacent words treated as one feature.

**75. What is a vocabulary?**

The ordered set of recognized tokens and feature IDs.

**76. What denotes padding?**

ID zero.

**77. What denotes an unknown token?**

ID one.

**78. Why limit sequence length?**

Fixed shapes simplify batching and bound model cost.

**79. Why fit the vocabulary on training text?**

Evaluation texts should not shape feature selection.

**80. What is the review label origin?**

Synthetic stars are mapped to negative, neutral and positive.

## Review model

**81. What is an embedding?**

A trained low-dimensional vector looked up by token ID.

**82. What is the embedding dimension?**

128.

**83. What does masking do?**

It excludes padding from the average.

**84. Why share layers?**

Both tasks learn a common text representation.

**85. What does softmax return?**

Probabilities that sum to one over the classes.

**86. How many output classes are there?**

Three sentiments and five ratings.

**87. How are expected stars calculated?**

Sum each star value multiplied by its probability.

**88. Why can two heads disagree?**

They optimize independent distributions.

**89. What is occlusion?**

Remove a word, rerun inference and measure the score difference.

**90. Why might sarcasm fail?**

Local token associations do not fully resolve pragmatic intent.

## Model validation

**91. Why split by review template?**

To keep identical sentence frames in one partition.

**92. What is the review split?**

4,200 train, 900 validation and 900 test.

**93. Why is perfect synthetic test accuracy weak evidence?**

The generator reuses rating-dependent cues across partitions.

**94. Why use an independent demo set?**

It exposes wording unlike the training generator.

**95. What is a confusion matrix?**

Counts of actual class versus predicted class.

**96. What is macro F1?**

Equal average of class-level F1 scores.

**97. What is weighted F1?**

Average of class F1 weighted by true class frequency.

**98. What is mean absolute rating error?**

Average absolute difference between predicted and actual stars.

**99. What is early stopping?**

Stop fitting after validation stops improving for a preset interval.

**100. What does calibration measure?**

Agreement between predicted confidence and observed correctness.

## API

**101. Why use Pydantic?**

It validates and documents request and response shapes.

**102. What is Swagger?**

Interactive OpenAPI documentation.

**103. What does status 401 mean?**

Retrieving the protected resource requires authentication.

**104. What does status 404 mean?**

The addressed route or record is missing.

**105. What does status 422 mean?**

Validation could not accept the submitted input.

**106. What does status 503 mean?**

The service or one required artifact is unavailable.

**107. What is a useful GET example?**

GET /products/1/similar ranks related products.

**108. What is a useful POST example?**

POST /forecast accepts a product or category and a supported horizon.

**109. How do you page review results?**

Send page and page_size along with validated filters.

**110. How do you check degraded models?**

Use extended health after signing in.

## Frontend

**111. What drives the UI?**

HTML, CSS and native JavaScript modules.

**112. What renders the charts?**

Bundled Chart.js.

**113. What renders motion icons?**

Canvas and local JavaScript.

**114. What drives dashboard subnavigation?**

The location hash and the browser controller.

**115. Why escape dynamic content?**

User text must remain text when inserted into markup.

**116. What is debouncing?**

Waiting briefly after input stops before firing a request.

**117. How does live review input avoid stale displays?**

A request revision identifies obsolete responses.

**118. How is theme saved?**

Local browser storage holds the preference.

**119. Why handle reduced motion?**

Some users need the information without the animation.

**120. How do you test responsive design?**

Check layout and interactions at multiple desktop and mobile widths.

## Security

**121. What is accessible without login?**

Catalog, product comparison, similarity and anonymous product review aggregates.

**122. What stays admin only?**

Customer analytics, raw reviews, model tools, forecast data and extended health.

**123. Why HTTP-only cookies?**

Browser scripts cannot read the session token directly.

**124. What does Secure require?**

An HTTPS request for transmission in general hosted use.

**125. What does SameSite Strict do?**

It restricts attaching the cookie during cross-site requests.

**126. How long does a session last?**

One hour in the current implementation.

**127. What happens on logout?**

The server removes its token and clears the browser cookie.

**128. How are uploads limited?**

Size, encoding, file shape and row-count validation.

**129. What is CSV formula injection?**

Spreadsheet evaluation of values that look like executable formulas.

**130. Which production control is still needed upstream?**

Rate limiting, TLS and appropriate access restrictions.

## Testing

**131. What does the Python suite verify?**

Feature math, schemas, route contracts, model outputs and protected access.

**132. What do browser tests verify?**

Real clicks, forms, chart data, downloads, pages and responsive layout.

**133. Why use a separate test port?**

It isolates validation from the developer’s interactive server.

**134. How was model save and restore checked?**

Compare restored probabilities and held-out metrics with saved artifacts.

**135. How are regressions caught?**

Rerun the same APIs and browsers after integration.

**136. How do you reproduce examples?**

Use the bundled fixtures and fixed random seeds.

**137. How can you test model absence?**

Point a test service at an isolated empty artifact path.

**138. What does pip check establish?**

Installed package requirements are compatible.

**139. What does CI run?**

Dependency checks, compilation, pytest and a live HTTP smoke test.

**140. What remains platform-specific?**

Linux container and production browser behavior require separate validation.

## Deployment

**141. Why Docker?**

Package the runtime, code and reproducible model artifacts together.

**142. What is a health check used for?**

Determine whether the catalog is available to serve requests.

**143. How is the port configured?**

The container command reads PORT.

**144. How do you configure hosted login?**

Set FINDER_HOSTED=1 and inject a password of at least sixteen characters.

**145. Where should real secrets be stored?**

In the hosting platform’s secret store.

**146. What resource should be measured first?**

Peak RSS and cold load for all TensorFlow artifacts.

**147. What does one worker trade off?**

Simplicity and consistent process-local state against horizontal scaling.

**148. How do you roll back?**

Restore the previous known-good image and matching artifact bundle.

**149. What is the release verification sequence?**

Check health, login, model requests, logout and logs.

**150. Why separate CI from deploy?**

A passing change can be reviewed before any public release.

## Interview and trade-offs

**151. Why retain a simple model baseline?**

It measures whether the additional complexity adds value.

**152. Why keep actual models in the repository?**

The demo runs offline without retraining.

**153. How would you prepare for real reviews?**

Obtain licensed annotated samples and hold out future or unseen products.

**154. How would you prepare for real churn?**

Agree on outcome definitions and evaluate fairness, calibration and treatment cost.

**155. How would you improve similarity?**

Test feature weights with relevance labels and business outcomes.

**156. How do you explain segment drift?**

Compare new feature distributions, centroid changes and segment sizes over time.

**157. How do you detect forecast drift?**

Track errors and bias against recent observed demand.

**158. Where is business logic reused?**

Product keys connect recommendations, catalog, forecast and review insights.

**159. How do you demo the key limitation?**

Show the sarcastic review whose stars and sentiment disagree.

**160. How do you summarize your contribution?**

Describe the integrated architecture, one difficult design choice, an actual measured result and a concrete limitation.
