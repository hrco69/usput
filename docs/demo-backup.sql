-- Usput demo backup (ISKLJUCIVO fiktivni demo podaci).
-- Demonstracijski primjer; svjezi 'python seed.py' uvijek daje aktualne datume.
-- NE ucitavati preko postojece baze sa stvarnim podacima.

BEGIN TRANSACTION;
CREATE TABLE bookings (
    id           INTEGER PRIMARY KEY,
    ride_id      INTEGER NOT NULL REFERENCES rides(id),
    passenger_id INTEGER NOT NULL REFERENCES users(id),
    created_at   TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(ride_id, passenger_id)
);
INSERT INTO "bookings" VALUES(1,3,1,'2026-12-23 01:21:44');
CREATE TABLE rides (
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
INSERT INTO "rides" VALUES(1,2,'Vrapče','Centar','2026-12-24T06:30:00+00:00',2,150,'Toyota Yaris','Slušamo radio, bez pušenja.','active','2026-12-23 01:21:44');
INSERT INTO "rides" VALUES(2,1,'Špansko','Borongaj','2026-12-24T07:00:00+00:00',3,200,'VW Golf','Mogu stati kod Jaruna.','active','2026-12-23 01:21:44');
INSERT INTO "rides" VALUES(3,3,'Dubrava','Glavni kolodvor','2026-12-24T06:45:00+00:00',1,0,'Opel Corsa',NULL,'active','2026-12-23 01:21:44');
INSERT INTO "rides" VALUES(4,2,'Trešnjevka','Novi Zagreb','2026-12-25T16:15:00+00:00',2,100,'Toyota Yaris','Povratak s posla.','active','2026-12-23 01:21:44');
INSERT INTO "rides" VALUES(5,3,'Gajnice','Črnomerec','2026-12-25T07:15:00+00:00',3,100,'Škoda Fabia',NULL,'active','2026-12-23 01:21:44');
INSERT INTO "rides" VALUES(6,1,'Maksimir','Studentski centar','2026-12-25T08:00:00+00:00',2,150,'VW Golf','Idemo na faks.','active','2026-12-23 01:21:44');
INSERT INTO "rides" VALUES(7,2,'Novi Zagreb','Kvaternikov trg','2026-12-26T06:50:00+00:00',3,200,'Toyota Yaris',NULL,'active','2026-12-23 01:21:44');
INSERT INTO "rides" VALUES(8,3,'Jarun','Centar','2026-12-26T07:30:00+00:00',2,100,'Škoda Fabia','Mjesto za jedan manji kofer.','active','2026-12-23 01:21:44');
INSERT INTO "rides" VALUES(9,2,'Črnomerec','Borongaj','2026-12-27T06:40:00+00:00',4,150,'Toyota Yaris','Ima mjesta za ekipu.','active','2026-12-23 01:21:44');
INSERT INTO "rides" VALUES(10,1,'Savski most','Maksimir','2026-12-27T15:45:00+00:00',2,100,'VW Golf',NULL,'active','2026-12-23 01:21:44');
INSERT INTO "rides" VALUES(11,3,'Trnje','Vrapče','2026-12-28T17:00:00+00:00',3,0,'Opel Corsa','Besplatno, usput mi je.','active','2026-12-23 01:21:44');
INSERT INTO "rides" VALUES(12,2,'Centar','Špansko','2026-12-28T14:30:00+00:00',2,150,'Toyota Yaris',NULL,'active','2026-12-23 01:21:44');
CREATE TABLE users (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);
INSERT INTO "users" VALUES(1,'Ana Horvat','ana@example.test','scrypt:32768:8:1$o5agkleohyS5b3I5$852610f9460037666dc51abeaf7e39b9bd3d47e8f74012fcde2b4f98cf033882f70f7c4d42cfb371a77d7988417b3549c6932fd70f719e88cf3f3884fae3ee06','2026-12-23 01:21:44');
INSERT INTO "users" VALUES(2,'Marko Kovač','marko@example.test','scrypt:32768:8:1$o5agkleohyS5b3I5$852610f9460037666dc51abeaf7e39b9bd3d47e8f74012fcde2b4f98cf033882f70f7c4d42cfb371a77d7988417b3549c6932fd70f719e88cf3f3884fae3ee06','2026-12-23 01:21:44');
INSERT INTO "users" VALUES(3,'Luka Marić','luka@example.test','scrypt:32768:8:1$o5agkleohyS5b3I5$852610f9460037666dc51abeaf7e39b9bd3d47e8f74012fcde2b4f98cf033882f70f7c4d42cfb371a77d7988417b3549c6932fd70f719e88cf3f3884fae3ee06','2026-12-23 01:21:44');
CREATE INDEX idx_rides_departure_status ON rides(departure_at, status);
CREATE INDEX idx_bookings_passenger ON bookings(passenger_id);
CREATE INDEX idx_bookings_ride ON bookings(ride_id);
COMMIT;
