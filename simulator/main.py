"""Ciclova ride simulator: the operational side of our bike-sharing system.

Runs as a Cloud Run *job* (it does a fixed amount of work and stops).

MODE=seed  Loads the 275 real Valencia stations (stations.csv), creates the bikes and
           some (fake) riders. Does nothing if the stations are already there.
MODE=ride  Rents and returns bikes for MINUTES minutes. Every rental and return is a
           small transaction that UPDATEs a station and a bike and INSERTs/UPDATEs a trip:
           exactly the kind of change stream CDC is made for.
           SCENARIO=morning: people ride from the outskirts into the centre (centre fills up).
           SCENARIO=evening: the other way round (centre empties).

Station data: Ajuntament de València open data, CC BY 4.0. Riders are fake.
"""
import csv
import logging
import math
import os
import random
import sys
import time
import unicodedata

import psycopg2

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s", force=True)
log = logging.getLogger("ride-simulator")

MODE = os.environ.get("MODE", "ride")
SCENARIO = os.environ.get("SCENARIO", "morning")
MINUTES = float(os.environ.get("MINUTES", "10"))
RIDES_PER_MIN = float(os.environ.get("RIDES_PER_MIN", "60"))
TRIP_SECONDS_MIN = int(os.environ.get("TRIP_SECONDS_MIN", "20"))
TRIP_SECONDS_MAX = int(os.environ.get("TRIP_SECONDS_MAX", "90"))
BIKES = int(os.environ.get("BIKES", "2200"))
RIDERS = int(os.environ.get("RIDERS", "400"))
SEED = int(os.environ.get("SEED", "42"))

CENTRE = (39.4699, -0.3763)    # Plaza del Ayuntamiento
HERE = os.path.dirname(os.path.abspath(__file__))

FIRST = ["Lucía", "Hugo", "Martina", "Mateo", "Sofía", "Leo", "Julia", "Pau", "Paula", "Marc",
         "Vicent", "Amparo", "Carla", "Álvaro", "Neus", "Javier", "Elena", "Jordi", "Marta", "Pablo",
         "Laura", "Andreu", "Irene", "Sergio", "Clara", "David", "Noelia", "Raúl", "Inés", "Joan"]
LAST = ["García", "Martínez", "López", "Sánchez", "Pérez", "Gómez", "Ferrer", "Navarro", "Ruiz", "Moreno",
        "Torres", "Domínguez", "Vidal", "Serrano", "Ortega", "Blasco", "Soler", "Castillo", "Giner", "Llorens"]


def connect():
    """HOST_IP is /cloudsql/<connection> on Cloud Run (Unix socket) or a host name locally."""
    conn = psycopg2.connect(host=os.environ["HOST_IP"], port=int(os.environ.get("DB_PORT", "5432")),
                            dbname=os.environ["DB_NAME"], user=os.environ["DB_USER"],
                            password=os.environ["DB_PASSWORD"], connect_timeout=15)
    conn.autocommit = False
    return conn


def km(lat1, lon1, lat2, lon2):
    dy = (lat2 - lat1) * 111.0
    dx = (lon2 - lon1) * 111.0 * math.cos(math.radians(lat1))
    return math.hypot(dx, dy)


def ascii_lower(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


# ---------------------------------------------------------------- seed

def seed(conn):
    rng = random.Random(SEED)
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM stations")
        if cur.fetchone()[0] > 0:
            log.info("Stations already loaded: nothing to seed (running seed twice is harmless).")
            return
        with open(os.path.join(HERE, "stations.csv"), encoding="utf-8") as fh:
            stations = list(csv.DictReader(fh))
        capacity = sum(int(s["capacity"]) for s in stations)
        fill = min(BIKES / capacity, 0.9)
        n_bikes = 0
        for s in stations:
            cap = int(s["capacity"])
            bikes = max(0, min(cap, round(cap * fill * rng.uniform(0.6, 1.4))))
            cur.execute(
                "INSERT INTO stations (station_id, name, latitude, longitude, capacity, bikes_available, docks_available)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (int(s["station_id"]), s["name"], float(s["latitude"]), float(s["longitude"]), cap, bikes, cap - bikes))
            cur.executemany("INSERT INTO bikes (station_id, status) VALUES (%s, 'docked')",
                            [(int(s["station_id"]),)] * bikes)
            n_bikes += bikes
        for i in range(1, RIDERS + 1):
            first, last = rng.choice(FIRST), rng.choice(LAST)
            cur.execute(
                "INSERT INTO riders (full_name, email, phone, plan) VALUES (%s, %s, %s, %s)",
                (f"{first} {last}", f"{ascii_lower(first)}.{ascii_lower(last)}{i}@example.com",
                 f"+34 000 {rng.randint(100000, 999999)}", "annual" if rng.random() < 0.7 else "day"))
    conn.commit()
    log.info("Seeded %d stations, %d bikes and %d riders.", len(stations), n_bikes, RIDERS)


# ---------------------------------------------------------------- ride

class City:
    def __init__(self, conn, rng):
        self.conn, self.rng = conn, rng
        with conn.cursor() as cur:
            cur.execute("SELECT station_id, latitude, longitude FROM stations WHERE status = 'active'")
            rows = cur.fetchall()
            cur.execute("SELECT MIN(rider_id), MAX(rider_id) FROM riders")
            self.rider_range = cur.fetchone()
        if not rows:
            sys.exit("No stations found: run the job with MODE=seed first.")
        self.ids = [r[0] for r in rows]
        dist = [km(CENTRE[0], CENTRE[1], r[1], r[2]) for r in rows]
        outskirts = [(0.3 + d) ** 1.5 for d in dist]        # likes to be far from the centre
        centre = [1 / (0.3 + d) ** 3 for d in dist]         # likes to be close to the centre
        self.origin_w, self.dest_w = (outskirts, centre) if SCENARIO == "morning" else (centre, outskirts)

    def pick(self, weights, k=8):
        return self.rng.choices(self.ids, weights=weights, k=k)

    def start_trip(self):
        rng = self.rng
        with self.conn.cursor() as cur:
            for station in self.pick(self.origin_w):
                cur.execute("SELECT bike_id FROM bikes WHERE station_id = %s AND status = 'docked' "
                            "LIMIT 1 FOR UPDATE SKIP LOCKED", (station,))
                row = cur.fetchone()
                if not row:
                    continue                                  # empty station: a rider walks away
                bike = row[0]
                lo, hi = self.rider_range
                rider = rng.randint(lo, hi) if lo else None
                cur.execute("SELECT 1 FROM riders WHERE rider_id = %s", (rider,))
                if not cur.fetchone():
                    rider = None                              # deleted rider (GDPR): anonymous rental
                cur.execute("UPDATE bikes SET status = 'in_use', station_id = NULL, updated_at = NOW() "
                            "WHERE bike_id = %s", (bike,))
                cur.execute("UPDATE stations SET bikes_available = bikes_available - 1, "
                            "docks_available = docks_available + 1, updated_at = NOW() WHERE station_id = %s",
                            (station,))
                cur.execute("INSERT INTO trips (bike_id, rider_id, start_station_id, start_time, status) "
                            "VALUES (%s, %s, %s, NOW(), 'in_progress') RETURNING trip_id", (bike, rider, station))
                trip = cur.fetchone()[0]
                self.conn.commit()
                return trip
        self.conn.rollback()
        return None

    def end_trip(self, trip):
        with self.conn.cursor() as cur:
            cur.execute("SELECT bike_id FROM trips WHERE trip_id = %s AND status = 'in_progress' FOR UPDATE", (trip,))
            row = cur.fetchone()
            if not row:
                self.conn.rollback()
                return True                                   # already ended elsewhere
            bike = row[0]
            for station in self.pick(self.dest_w):
                cur.execute("UPDATE stations SET bikes_available = bikes_available + 1, "
                            "docks_available = docks_available - 1, updated_at = NOW() "
                            "WHERE station_id = %s AND docks_available > 0", (station,))
                if cur.rowcount == 0:
                    continue                                  # full station: ride on to the next one
                cur.execute("UPDATE bikes SET status = 'docked', station_id = %s, updated_at = NOW() "
                            "WHERE bike_id = %s", (station, bike))
                cur.execute("UPDATE trips SET status = 'completed', end_station_id = %s, end_time = NOW(), "
                            "updated_at = NOW() WHERE trip_id = %s", (station, trip))
                self.conn.commit()
                return True
        self.conn.rollback()
        return False                                          # every candidate was full: try again later

    def new_rider(self, n):
        first, last = self.rng.choice(FIRST), self.rng.choice(LAST)
        with self.conn.cursor() as cur:
            cur.execute("INSERT INTO riders (full_name, email, phone, plan) VALUES (%s, %s, %s, 'day') "
                        "ON CONFLICT (email) DO NOTHING",
                        (f"{first} {last}", f"{ascii_lower(first)}.{ascii_lower(last)}.{int(time.time())}{n}@example.com",
                         f"+34 000 {self.rng.randint(100000, 999999)}"))
            cur.execute("SELECT MIN(rider_id), MAX(rider_id) FROM riders")
            self.rider_range = cur.fetchone()
        self.conn.commit()

    def snapshot(self):
        with self.conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FILTER (WHERE bikes_available = 0), COUNT(*) FILTER (WHERE docks_available = 0), "
                        "(SELECT COUNT(*) FROM trips WHERE status = 'in_progress') FROM stations")
            row = cur.fetchone()
        self.conn.commit()
        return row


def ride(conn):
    rng = random.Random()
    city = City(conn, rng)
    now = time.monotonic()
    # Trips left in progress by an earlier execution end during this one
    with conn.cursor() as cur:
        cur.execute("SELECT trip_id FROM trips WHERE status = 'in_progress'")
        pending = {t: now + rng.uniform(5, TRIP_SECONDS_MAX) for (t,) in cur.fetchall()}
    conn.commit()
    log.info("Scenario %s for %g min, about %.0f rentals per minute (%d trips still in progress).",
             SCENARIO, MINUTES, RIDES_PER_MIN, len(pending))

    end_at = now + MINUTES * 60
    next_report = now + 60
    started = ended = 0
    while time.monotonic() < end_at:
        t = time.monotonic()
        for trip in [k for k, v in pending.items() if v <= t]:
            if city.end_trip(trip):
                del pending[trip]
                ended += 1
            else:
                pending[trip] = t + 15
        trip = city.start_trip()
        if trip:
            pending[trip] = t + rng.uniform(TRIP_SECONDS_MIN, TRIP_SECONDS_MAX)
            started += 1
        if rng.random() < 0.04:
            city.new_rider(started)
        if t >= next_report:
            empty, full, riding = city.snapshot()
            log.info("rentals %d · returns %d · riding now %d · empty stations %d · full stations %d",
                     started, ended, riding, empty, full)
            next_report += 60
        time.sleep(rng.expovariate(RIDES_PER_MIN / 60))

    empty, full, riding = city.snapshot()
    log.info("Done: %d rentals, %d returns. Riding now: %d. Empty stations: %d. Full stations: %d.",
             started, ended, riding, empty, full)


def main():
    if MODE not in ("seed", "ride"):
        sys.exit(f"Unknown MODE={MODE!r}: use seed or ride.")
    if SCENARIO not in ("morning", "evening"):
        sys.exit(f"Unknown SCENARIO={SCENARIO!r}: use morning or evening.")
    conn = connect()
    try:
        seed(conn) if MODE == "seed" else ride(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
