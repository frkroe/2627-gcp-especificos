-- Run in Cloud SQL Studio as user `postgres`, database `bikeshare` (Lab 1B), right after 01_schema.sql.
-- The simulator connects as `ciclova_app` (created with gcloud in Lab 1B): it only needs to read and write these tables.
-- (Users created with gcloud get Cloud SQL's default role cloudsqlsuperuser; production would use a narrower role.)
GRANT USAGE ON SCHEMA public TO ciclova_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO ciclova_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ciclova_app;
