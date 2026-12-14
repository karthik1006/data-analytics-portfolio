-- Raw NYC billing lines can contain both water and sewer for the same bill.
-- Count sewer charges, but never treat a sewer sibling as a water reading.
WITH grouped AS (
  SELECT revenue_month AS month, bill_id, meter,
    COUNT(*) AS lines,
    SUM(CASE WHEN sewer = 1 THEN 1 ELSE 0 END) AS sewer_lines,
    SUM(CASE WHEN sewer = 0 THEN 1 ELSE 0 END) AS water_lines,
    SUM(charge_cents) AS charge_cents,
    COUNT(charge_cents) AS priced_lines,
    SUM(CASE WHEN sewer = 0 THEN hcf END) AS hcf,
    MAX(CASE WHEN sewer = 0 THEN days END) AS days,
    MAX(CASE WHEN sewer = 0 THEN estimated END) AS estimated,
    MAX(CASE WHEN sewer = 0 THEN rate_class END) AS water_rate_class,
    SUM(CASE WHEN sewer = 0 AND (hcf IS NULL OR days IS NULL OR days <= 0 OR hcf < 0)
      THEN 1 ELSE 0 END) AS invalid_reads
  FROM bills
  WHERE tds = :tds AND revenue_month BETWEEN :start AND :end
  GROUP BY revenue_month, bill_id, meter
)
SELECT * FROM grouped ORDER BY month, meter, bill_id;
