-- Calendar-day promise: a delivery any time on the promised date counts on time.
-- One observation per delivered order. Never join raw one-to-many tables directly.
WITH review_rank AS (
  SELECT order_id, score,
    ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY answered DESC, created DESC, review_id DESC, score DESC) AS n
  FROM reviews WHERE score BETWEEN 1 AND 5
), item_counts AS (
  SELECT order_id, COUNT(DISTINCT seller_id) AS seller_count, MIN(seller_id) AS only_seller
  FROM items GROUP BY order_id
)
SELECT o.order_id, substr(o.purchased, 1, 7) AS order_month, c.state AS customer_state,
       CASE WHEN date(o.delivered) > date(o.estimated) THEN 1 ELSE 0 END AS late,
       CAST(julianday(date(o.delivered))-julianday(date(o.estimated)) AS INTEGER) AS days_vs_promise,
       r.score,
       COALESCE(i.seller_count,0) AS seller_count,
       CASE WHEN i.seller_count=1 THEN s.state END AS seller_state
FROM orders o
LEFT JOIN customers c ON c.customer_id=o.customer_id
LEFT JOIN review_rank r ON r.order_id=o.order_id AND r.n=1
LEFT JOIN item_counts i ON i.order_id=o.order_id
LEFT JOIN sellers s ON s.seller_id=i.only_seller
WHERE o.status='delivered' AND date(o.delivered) IS NOT NULL
  AND date(o.estimated) IS NOT NULL AND date(o.purchased) IS NOT NULL
  AND date(o.delivered)>=date(o.purchased);
