# Customer segmentation

Recency measures days since the last qualifying order. Frequency counts distinct qualifying orders. Monetary sums net spending after refunds. Transform each numeric feature with log1p, then standardize it before K-Means. Displayed RFM codes use ranks for explainability. The fit uses continuous transformed features. Six clusters cover 1,196 buyers. Accounts with no qualifying history are shown separately. [RFM worked example](RFM_ANALYSIS.md) · [labels](SEGMENT_DEFINITIONS.md).
