# Presentation script

## 1. AI-Powered E-Commerce Intelligence Platform

Introduce yourself and explain that the platform follows the buyer journey from browsing to post-purchase feedback. The application combines classic machine learning and a few focused neural models.

## 2. Five workflows in one application

Point out the shopper-facing catalog first. The other dashboards share a login and the same product catalog. Sales forecasting is present in the actual repository, giving the project five modules.

## 3. Business questions

Use a phone as an example. A buyer wants comparable options. The operator wants to know which customers may lapse, which product needs stock and which features reviewers mention.

## 4. Project objectives

Explain each objective by naming one action. Inspect alternatives, summarize customer groups, choose a follow-up list, plan a replenishment scenario and investigate feedback.

## 5. Technology stack

Describe a browser fetch to FastAPI. FastAPI validates the request and dispatches to Python services. Chart.js renders the returned results. Pandas prepares tabular data and TensorFlow runs saved networks.

## 6. System architecture

Trace the browser through the API into a service. Show the public catalog path and explain that dashboards require the process-local session cookie. Training is run separately.

## 7. Five bundled datasets

Distinguish order lines from customers and product-days. Review identities link to completed synthetic purchases. The sales table is generated independently of the customer order lines.

## 8. Similar Products Finder

Show product search and a recommendation panel. Tell the audience that product descriptions, brand, category and price provide the data for this recommendation.

## 9. Cosine similarity

Compute the example aloud. The dot product is three and the two norms are one and five. Next open the iPhone comparison and show how the weighted blocks contribute.

## 10. Customer segmentation

Compute recency from the last purchase date. Count distinct orders for frequency and subtract refunded amounts for monetary value. Explain why the newest purchase has lower raw recency.

## 11. K-Means clustering

Explain log scaling and standardization. K-Means assigns customers to the closest learned centroid. The segment names summarize profiles for interpretation.

## 12. Customer churn prediction

Draw a line between observation and prediction windows. A buyer must satisfy the recent activity rule. A positive label indicates no qualifying purchase in the next 60 days.

## 13. Churn neural network

Walk through the three hidden layers and sigmoid. Explain why precision matters for outreach. The network detects many eligible churn cases while flagging many buyers who do return.

## 14. Review sentiment

Type a review with a negation. Explain that the cleaner keeps not and that the vocabulary encodes both individual words and adjacent pairs.

## 15. One encoder, two outputs

Trace a token ID through an embedding lookup and mean pooling. Explain how softmax provides a distribution for each task. The two predictions can disagree on sarcasm.

## 16. Model evaluation

State the units and split for each result. Forecast RMSE is on a held-out period. The synthetic review templates make perfect classification easy. Churn remains weak compared with simple alternatives.

## 17. FastAPI and browser integration

Open the browser network panel or Swagger. Walk through the session check, input validation, local service, serialized JSON and chart updates.

## 18. Application demonstration

Use the screenshots to locate each module. In a live session, show one match, one RFM profile, one churn example, one forecast and the mixed review.

## 19. Testing and deployment

Explain what the local automated tests verify. The image configuration prepares a single-worker container. The local Docker engine was unavailable, so container execution remains unverified.

## 20. Conclusions and future work

Close by recommending real labelled feedback for model evaluation, better calibration, and private hosted monitoring before relying on the outputs for decisions.
