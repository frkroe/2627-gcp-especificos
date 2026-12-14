-- Lab 3: change the source, watch BigQuery follow.
-- Run ONE block at a time in Cloud SQL Studio (user `postgres`, database `bikeshare`).

-- A. A trip's life: pick one that is still in progress (note its trip_id) ...
SELECT trip_id, bike_id, start_station_id, start_time, status
FROM trips WHERE status = 'in_progress' ORDER BY trip_id LIMIT 3;

-- B1. GDPR: our most active rider asks us to delete their personal data.
--     Who is it, and how many trips do they have? NOTE THE rider_id.
SELECT r.rider_id, r.full_name, r.email, COUNT(t.trip_id) AS trips
FROM riders r JOIN trips t USING (rider_id)
GROUP BY 1, 2, 3 ORDER BY trips DESC, r.rider_id LIMIT 1;

-- B2. Delete them: put the rider_id from B1 instead of 0.
--     ON DELETE SET NULL keeps their trips for statistics, without the rider.
DELETE FROM riders WHERE rider_id = 0 RETURNING rider_id, email;

-- C. How much write-ahead log is the replication slot holding back?
SELECT slot_name, active,
       pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), confirmed_flush_lsn)) AS retained_wal
FROM pg_replication_slots;

-- D. (extras E2) Schema change: a new column ADDED AT THE END of a table
ALTER TABLE bikes ADD COLUMN is_electric BOOLEAN NOT NULL DEFAULT FALSE;
UPDATE bikes SET is_electric = TRUE WHERE bike_id % 5 = 0;
