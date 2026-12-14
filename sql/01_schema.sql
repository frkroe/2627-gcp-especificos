-- Ciclova, the bike-sharing system: operational database.
-- Run in Cloud SQL Studio as user `postgres`, database `bikeshare` (Lab 1B).
-- Every table has a primary key: Datastream's merge mode needs one to know which BigQuery row to update.

-- The 275 real stations of Valencia (loaded by `ride-simulator` in seed mode).
-- bikes_available + docks_available = capacity. They change with EVERY rental and return.
CREATE TABLE IF NOT EXISTS stations (
    station_id      INT PRIMARY KEY,
    name            VARCHAR(100) NOT NULL,
    latitude        DOUBLE PRECISION NOT NULL,
    longitude       DOUBLE PRECISION NOT NULL,
    capacity        INT NOT NULL CHECK (capacity > 0),
    bikes_available INT NOT NULL CHECK (bikes_available >= 0),
    docks_available INT NOT NULL CHECK (docks_available >= 0),
    status          VARCHAR(20) NOT NULL DEFAULT 'active',     -- active | maintenance
    updated_at      TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Each bike is docked at a station, or in use (station_id NULL), or in maintenance.
CREATE TABLE IF NOT EXISTS bikes (
    bike_id    SERIAL PRIMARY KEY,
    station_id INT REFERENCES stations (station_id),
    status     VARCHAR(20) NOT NULL,                            -- docked | in_use | maintenance
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Riders: personal data (fake, generated). Day 2 marks this table as PII in the catalog.
CREATE TABLE IF NOT EXISTS riders (
    rider_id   SERIAL PRIMARY KEY,
    full_name  VARCHAR(100) NOT NULL,
    email      VARCHAR(150) NOT NULL UNIQUE,
    phone      VARCHAR(20),
    plan       VARCHAR(10) NOT NULL,                            -- annual | day
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- A trip is INSERTed when a bike is rented and UPDATEd when it is returned.
-- If a rider is deleted (GDPR), their trips stay for statistics, without the rider: ON DELETE SET NULL.
CREATE TABLE IF NOT EXISTS trips (
    trip_id          SERIAL PRIMARY KEY,
    bike_id          INT NOT NULL REFERENCES bikes (bike_id),
    rider_id         INT REFERENCES riders (rider_id) ON DELETE SET NULL,
    start_station_id INT NOT NULL REFERENCES stations (station_id),
    start_time       TIMESTAMP NOT NULL,
    end_station_id   INT REFERENCES stations (station_id),
    end_time         TIMESTAMP,
    status           VARCHAR(12) NOT NULL,                      -- in_progress | completed
    updated_at       TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Check: four tables
SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY 1;
