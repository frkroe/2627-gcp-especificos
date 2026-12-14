-- Run in Cloud SQL Studio as user `postgres`, database `bikeshare` (Lab 2.1).
-- Print it with your password filled in:  sed "s/CHANGE_ME/$DS_PASSWORD/" sql/03_datastream_prep.sql
-- Prepares the database for Datastream change data capture (CDC).

-- 0. On Cloud SQL, `postgres` is not a superuser: it needs the REPLICATION attribute to create the slot
ALTER USER postgres WITH REPLICATION;

-- 1. Publication: WHICH tables are published as a stream of changes
CREATE PUBLICATION ciclova_pub
  FOR TABLE public.stations, public.bikes, public.riders, public.trips;

-- 2. Replication slot: a bookmark in the write-ahead log (WAL) for ONE consumer (our stream).
--    Postgres keeps every WAL file the slot has not confirmed yet. Remember this in Lab 3!
SELECT PG_CREATE_LOGICAL_REPLICATION_SLOT('datastream_slot', 'pgoutput');

-- 3. A dedicated, read-only user for Datastream
CREATE USER datastream WITH REPLICATION LOGIN PASSWORD 'CHANGE_ME';
GRANT USAGE ON SCHEMA public TO datastream;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO datastream;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO datastream;

-- Check: 4 published tables and 1 slot
SELECT * FROM pg_publication_tables;
SELECT slot_name, plugin, active FROM pg_replication_slots;
