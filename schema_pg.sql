-- Usput — PostgreSQL shema (produkcija, npr. Vercel Postgres / Neon).
-- Lokalno se koristi schema.sql (SQLite). Email se u aplikaciji uvijek normalizira
-- na mala slova, pa je obično UNIQUE dovoljan za jedinstvenost bez razlike u veličini slova.

CREATE TABLE IF NOT EXISTS users (
    id            SERIAL PRIMARY KEY,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS rides (
    id                 SERIAL PRIMARY KEY,
    driver_id          INTEGER NOT NULL REFERENCES users(id),
    origin             TEXT NOT NULL,
    destination        TEXT NOT NULL,
    departure_at       TEXT NOT NULL,
    capacity           INTEGER NOT NULL CHECK(capacity BETWEEN 1 AND 4),
    contribution_cents INTEGER NOT NULL CHECK(contribution_cents BETWEEN 0 AND 1000),
    car                TEXT,
    notes              TEXT,
    status             TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','cancelled')),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS bookings (
    id           SERIAL PRIMARY KEY,
    ride_id      INTEGER NOT NULL REFERENCES rides(id),
    passenger_id INTEGER NOT NULL REFERENCES users(id),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(ride_id, passenger_id)
);

CREATE INDEX IF NOT EXISTS idx_rides_departure_status ON rides(departure_at, status);
CREATE INDEX IF NOT EXISTS idx_bookings_passenger ON bookings(passenger_id);
CREATE INDEX IF NOT EXISTS idx_bookings_ride ON bookings(ride_id);
