# Data dictionary

| CSV | Fields and meaning |
|---|---|
| products | product_id identifies a catalog item. product_name, category and brand describe it. price is INR. description, tags and specifications are text. image_url references a local asset. rating and stock_status are catalog values. |
| customers | customer_id is the account key. customer_name, email, city and state are synthetic profile values. registration_date is an ISO date. |
| transactions | order_id identifies an order and can repeat across its line items. customer_id and product_id are references. order_date is ISO. quantity counts units. unit_price, discount_amount, total_amount and refund_amount are INR. order_status and payment_method are categorical. |
| sales_history | date plus product_id identifies a product-day. quantity_sold is units. Zero is a valid observation. |
| reviews | review_id identifies a review. customer_id and product_id reference fixtures. product_name, category and brand are display fields. review_title and review_text are text. actual_rating is 1–5. sentiment_label is derived from actual stars. review_date is ISO. verified_purchase is a synthetic purchase flag. helpful_votes is a count. template_id identifies a generation frame. |
