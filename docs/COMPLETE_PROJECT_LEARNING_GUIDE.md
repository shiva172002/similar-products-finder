# Complete project learning guide

Start with the [setup](INSTALLATION_GUIDE.md) and [shared architecture](SYSTEM_ARCHITECTURE.md). Use [the live demo script](LIVE_DEMO_SCRIPT.md) to move through the application. For each module, identify its input, estimator, output, evaluation and one business limitation.

1. Work [cosine similarity](PRODUCT_RECOMMENDATION.md) by hand and compare it to the live product score.
2. Choose a customer in [segmentation](CUSTOMER_SEGMENTATION.md). Calculate RFM using qualifying orders and explain why scaling changes K-Means.
3. Draw the [churn](CHURN_PREDICTION.md) observation and outcome windows. Compare precision and recall at two thresholds using a confusion matrix.
4. Trace forecast lag features and explain why a chronological split matters. Compare the 30-day RMSE to the rolling-mean baseline. [Forecast guide](SALES_FORECASTING.md).
5. Trace a review through [cleaning](NLP_PREPROCESSING.md), both [output heads](REVIEW_MODEL_ARCHITECTURE.md) and [evaluation](REVIEW_MODEL_EVALUATION.md).
6. Inspect [the API](API_DOCUMENTATION.md), [browser tests](TEST_REPORT.md) and [deployment](DEPLOYMENT_GUIDE.md). Explain how an unavailable model affects only its service.

Use the original [classroom guide](TEACHING_GUIDE.md) for worked examples and [interview questions](INTERVIEW_PREPARATION.md) for practice.
