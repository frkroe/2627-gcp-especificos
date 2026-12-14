-- Run AFTER deleting the Datastream stream(s) (cleanup at the end of day 1).
-- A slot nobody reads keeps the WAL forever: the disk fills up and the database stops.
SELECT pg_drop_replication_slot('datastream_slot');
-- (extras E3) only if you created the append-only history stream:
-- SELECT pg_drop_replication_slot('history_slot');
DROP PUBLICATION ciclova_pub;
SELECT slot_name FROM pg_replication_slots;   -- must return no rows
