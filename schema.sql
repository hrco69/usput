-- Usput — SQLite shema baze
-- Tri tablice: users, rides, bookings.
-- Pokreće se automatski pri prvom pokretanju aplikacije i iz seed.py.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS rides (
    id                INTEGER PRIMARY KEY,
    driver_id         INTEGER NOT NULL REFERENCES users(id),
    origin            TEXT NOT NULL,
    destination       TEXT NOT NULL,
    departure_at      TEXT NOT NULL,                     -- ISO 8601 UTC, npr. 2026-12-24T06:30:00+00:00
    capacity          INTEGER NOT NULL CHECK(capacity BETWEEN 1 AND 4),
    contribution_cents INTEGER NOT NULL CHECK(contribution_cents BETWEEN 0 AND 1000),
    car               TEXT,
    notes             TEXT,
    status            TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','cancelled')),
    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS bookings (
    id           INTEGER PRIMARY KEY,
    ride_id      INTEGER NOT NULL REFERENCES rides(id),
    passenger_id INTEGER NOT NULL REFERENCES users(id),
    created_at   TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(ride_id, passenger_id)
);

-- Indeksi za pretragu i brzi dohvat rezervacija.
CREATE INDEX IF NOT EXISTS idx_rides_departure_status ON rides(departure_at, status);
CREATE INDEX IF NOT EXISTS idx_bookings_passenger ON bookings(passenger_id);
CREATE INDEX IF NOT EXISTS idx_bookings_ride ON bookings(ride_id);
