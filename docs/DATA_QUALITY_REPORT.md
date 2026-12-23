# Data quality report

| Dataset | Rows | Columns | Empty CSV fields | Orphan product or customer references |
|---|---:|---:|---:|---:|
| Products | 150 | 11 | 0 | n/a |
| Customers | 1,248 | 6 | 0 | n/a |
| Transactions | 12,497 | 11 | 0 | 0 |
| Sales history | 164,250 | 3 | 0 | 0 |
| Reviews | 6,000 | 14 | 0 | 0 |

Counts were computed by reading all five CSVs. Valid repeat order IDs represent line items. The review tests validate review IDs, normalized text uniqueness, purchase references and dates, rating range and template partitions. Existing tests enforce catalog cleaning, transaction handling and forecasting feature constraints. Completeness in synthetic fixtures does not establish operational data quality.
