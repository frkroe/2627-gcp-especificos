-- The occupancy mart behind the operations dashboard (BigQuery). scripts/catch-up-day2.sh builds it;
-- you run it again in Lab 5.7:
--   bq query --use_legacy_sql=false < sql/06_marts.sql
--
-- Live bikes come from the app's database (cdc_public, day 1).
-- Capacity and status come from the maintenance contractor's inventory (inventory.stations),
-- the official register of what is installed in the street.
CREATE OR REPLACE TABLE analytics.station_occupancy AS
SELECT
  i.station_id,
  i.name,
  i.status,
  i.capacity,
  s.bikes_available,
  ROUND(100 * SAFE_DIVIDE(s.bikes_available, i.capacity)) AS occupancy_pct,
  CURRENT_TIMESTAMP() AS computed_at
FROM inventory.stations AS i
JOIN cdc_public.stations AS s USING (station_id);

-- What the operations team sees on Monday morning
SELECT station_id, name, bikes_available, capacity, occupancy_pct
FROM analytics.station_occupancy
WHERE occupancy_pct > 100 OR occupancy_pct IS NULL
ORDER BY occupancy_pct DESC;
