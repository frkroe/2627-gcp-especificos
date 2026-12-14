-- BigQuery queries on the replicated tables (dataset cdc_public). Run them in BigQuery Studio.
-- Labs 2 and 3 tell you which block to use.

-- R1. Does BigQuery match Cloud SQL? (compare with the same counts in Cloud SQL Studio)
SELECT
  (SELECT COUNT(*) FROM cdc_public.stations) AS stations,
  (SELECT COUNT(*) FROM cdc_public.bikes)    AS bikes,
  (SELECT COUNT(*) FROM cdc_public.riders)   AS riders,
  (SELECT COUNT(*) FROM cdc_public.trips)    AS trips;

-- R2. The rebalancing list: you write it yourself in Lab 2.7.

-- R3. The same on a map. Run it, then open the "Visualization" tab of the results
--     (or BigQuery Geo Viz, https://bigquerygeoviz.appspot.com, with the same query).
SELECT
  name,
  ST_GEOGPOINT(longitude, latitude) AS location,
  bikes_available,
  capacity,
  CASE WHEN bikes_available = 0 THEN 'empty'
       WHEN docks_available = 0 THEN 'full'
       ELSE 'ok' END AS state
FROM cdc_public.stations;

-- R4. Lab 3: one trip's life (put the trip_id you noted in Cloud SQL Studio instead of 0)
SELECT trip_id, status, start_station_id, end_station_id, start_time, end_time,
       datastream_metadata.source_timestamp
FROM cdc_public.trips
WHERE trip_id = 0;

-- R5. Lab 3: the GDPR delete (put the rider_id you deleted instead of 0)
SELECT 'rider row' AS what, COUNT(*) AS n FROM cdc_public.riders WHERE rider_id = 0
UNION ALL
SELECT 'trips still linked to the rider', COUNT(*) FROM cdc_public.trips WHERE rider_id = 0
UNION ALL
SELECT 'anonymous trips', COUNT(*) FROM cdc_public.trips WHERE rider_id IS NULL;
