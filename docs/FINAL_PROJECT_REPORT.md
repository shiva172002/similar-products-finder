# AI-Powered E-Commerce Intelligence Platform

**Technical and machine learning project report · Shivakumar K V**

## Executive summary

The project demonstrates one public storefront and four protected dashboards using a shared FastAPI process. A shopper finds comparable products. An operator explores customer groups, estimates churn, forecasts daily sales and analyzes review sentiment and star ratings. All datasets are synthetic fixtures. The platform is appropriate for classroom and portfolio demonstrations.

## Contents

[Business requirements and stack](#business-requirements-and-stack) · [Architecture and data](#architecture-and-data) · [Models and evaluation](#models-and-evaluation) · [Application and verification](#application-and-verification) · [Deployment and conclusions](#deployment-and-conclusions)

## Business requirements and stack

The catalog must respond to search and comparison, explain near matches and rank alternatives. Analytics should present supporting values and allow an administrator to inspect records. The user interface uses HTML, CSS, ES modules, Canvas and Chart.js. FastAPI and Pydantic expose Python services built on Pandas, NumPy, scikit-learn and TensorFlow/Keras.

## Architecture and data

The browser fetches JSON from the same origin. FastAPI opens synthetic CSVs and uses fixed paths for trained artifacts. Models are loaded lazily, while segmentation and recommendations initialize at startup. The five datasets cover 150 products, 1,248 customer profiles, 12,497 transaction lines, 164,250 product-days and 6,000 reviews. [Architecture diagrams](SYSTEM_ARCHITECTURE.md) · [Data dictionary](DATA_DICTIONARY.md) · [Data quality](DATA_QUALITY_REPORT.md).

## Models and evaluation

1. Recommendations normalize feature blocks and use weighted cosine similarity. Cosine is the dot product divided by the product of norms.
2. Segmentation measures days since purchase, distinct orders and net spending. K-Means minimizes within-cluster squared Euclidean distance in transformed RFM space. Six clusters provide a silhouette near 0.523.
3. Churn uses a sigmoid classifier to estimate no qualifying purchase within 60 days for eligible buyers. Held-out ROC-AUC is 0.543 and precision is 11.92%.
4. Sales uses shifted lags, historical rolling means and calendar features in a shared LSTM. Held-out 30-day daily per-product RMSE is 5.68 units.
5. Reviews use token IDs, embeddings, masked mean pooling, dense layers and separate sentiment and rating softmax distributions. Perfect synthetic test scores reflect templated vocabulary. Validation scored 97.56% and 96.44%. Errors on mixed and sarcastic examples demonstrate limitations.

[Training and reproducibility](MODEL_TRAINING.md) · [Full evaluation](ML_MODEL_VALIDATION_REPORT.md).

## Application and verification

[Application screenshots](../presentation/Application_Screenshots/) show the live catalog and dashboards. The model report, responsive UI checks and regression results describe measured behavior. Recommendations and customer data use different access paths. Users may see aggregate review results while customer-level information requires the admin session.

[API](API_DOCUMENTATION.md) · [Security](SECURITY_REVIEW.md) · [Performance](PERFORMANCE_REPORT.md) · [Test report](TEST_REPORT.md).

## Deployment and conclusions

The Dockerfile and CI workflow provide a starting point for deploying the same process. Container execution requires a working Docker engine. Public deployment was outside the authorization. Re-evaluate the models with independently sourced data, monitor performance and logs, and consider a stronger authentication layer before a broader production release. [Deployment guide](DEPLOYMENT_GUIDE.md) · [Final phase status](FINALIZATION_PROGRESS.md).
