"""Seed skripta za Usput — idempotentno puni demo podatke.

Pokretanje:
    python seed.py                 # kreira shemu i demo podatke ako ne postoje (sigurno)
    python seed.py --reset-demo    # SAMO za demo bazu: briše i ponovno puni sve

Pravila:
- Idempotentno: ponovno pokretanje ne duplicira ponude ni ne briše korisničke podatke.
- Datumi se računaju relativno na dan pokretanja (sutra i sljedećih nekoliko dana).
- Isključivo izmišljeni podaci. Demo lozinka služi samo za lokalni demo, ne za produkciju.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone

from werkzeug.security import generate_password_hash

import db as dbmod
from db import ZAGREB, get_connection

DB_PATH = "instance/usput.db"
DEMO_PASSWORD = "UsputDemo2026!"

DEMO_USERS = [
    ("Ana Horvat", "ana@example.test"),
    ("Marko Kovač", "marko@example.test"),
    ("Luka Marić", "luka@example.test"),
]

# (vozač_email, polazište, odredište, dana_od_danas, sat, min, kapacitet, centi, auto, napomena)
DEMO_RIDES = [
    ("marko@example.test", "Vrapče", "Centar", 1, 7, 30, 2, 150, "Toyota Yaris", "Slušamo radio, bez pušenja."),
    ("ana@example.test", "Špansko", "Borongaj", 1, 8, 0, 3, 200, "VW Golf", "Mogu stati kod Jaruna."),
    ("luka@example.test", "Dubrava", "Glavni kolodvor", 1, 7, 45, 1, 0, "Opel Corsa", None),
    ("marko@example.test", "Trešnjevka", "Novi Zagreb", 2, 17, 15, 2, 100, "Toyota Yaris", "Povratak s posla."),
    ("luka@example.test", "Gajnice", "Črnomerec", 2, 8, 15, 3, 100, "Škoda Fabia", None),
    ("ana@example.test", "Maksimir", "Studentski centar", 2, 9, 0, 2, 150, "VW Golf", "Idemo na faks."),
    ("marko@example.test", "Novi Zagreb", "Kvaternikov trg", 3, 7, 50, 3, 200, "Toyota Yaris", None),
    ("luka@example.test", "Jarun", "Centar", 3, 8, 30, 2, 100, "Škoda Fabia", "Mjesto za jedan manji kofer."),
    ("marko@example.test", "Črnomerec", "Borongaj", 4, 7, 40, 4, 150, "Toyota Yaris", "Ima mjesta za ekipu."),
    ("ana@example.test", "Savski most", "Maksimir", 4, 16, 45, 2, 100, "VW Golf", None),
    ("luka@example.test", "Trnje", "Vrapče", 5, 18, 0, 3, 0, "Opel Corsa", "Besplatno, usput mi je."),
    ("marko@example.test", "Centar", "Špansko", 5, 15, 30, 2, 150, "Toyota Yaris", None),
]


def _departure_iso(days_from_now: int, hour: int, minute: int) -> str:
    """Lokalni (Zagreb) datum/vrijeme -> ISO UTC string."""
    today_local = datetime.now(ZAGREB).date()
    target = today_local + timedelta(days=days_from_now)
    local_dt = datetime(target.year, target.month, target.day, hour, minute, tzinfo=ZAGREB)
    return local_dt.astimezone(timezone.utc).isoformat()


def ensure_users(conn) -> dict[str, int]:
    pwd_hash = generate_password_hash(DEMO_PASSWORD)
    ids: dict[str, int] = {}
    for name, email in DEMO_USERS:
        row = conn.execute(
            "SELECT id FROM users WHERE email = ?", (email,)
        ).fetchone()
        if row:
            ids[email] = row["id"]
        else:
            ids[email] = dbmod.insert_returning_id(
                conn,
                "INSERT INTO users (name, email, password_hash) VALUES (?,?,?)",
                (name, email, pwd_hash),
            )
    return ids


def ensure_rides(conn, user_ids: dict[str, int]) -> None:
    """Dodaj demo vožnje samo ako ista (vozač, ruta, vrijeme) još ne postoji."""
    for (email, origin, dest, days, hour, minute, cap, cents, car, notes) in DEMO_RIDES:
        driver_id = user_ids[email]
        departure = _departure_iso(days, hour, minute)
        exists = conn.execute(
            """SELECT 1 FROM rides WHERE driver_id=? AND origin=? AND destination=?
               AND departure_at=?""",
            (driver_id, origin, dest, departure),
        ).fetchone()
        if not exists:
            conn.execute(
                """INSERT INTO rides
                   (driver_id, origin, destination, departure_at, capacity,
                    contribution_cents, car, notes)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (driver_id, origin, dest, departure, cap, cents, car, notes),
            )


def ensure_sample_booking(conn, user_ids: dict[str, int]) -> None:
    """Ana ima jednu rezervaciju na Lukinoj vožnji (Dubrava -> Glavni kolodvor)."""
    ana = user_ids["ana@example.test"]
    ride = conn.execute(
        """SELECT id FROM rides WHERE driver_id=? AND origin=? AND destination=?
           ORDER BY departure_at LIMIT 1""",
        (user_ids["luka@example.test"], "Dubrava", "Glavni kolodvor"),
    ).fetchone()
    if ride:
        if dbmod.USE_POSTGRES:
            conn.execute(
                "INSERT INTO bookings (ride_id, passenger_id) VALUES (?, ?) ON CONFLICT DO NOTHING",
                (ride["id"], ana),
            )
        else:
            conn.execute(
                "INSERT OR IGNORE INTO bookings (ride_id, passenger_id) VALUES (?, ?)",
                (ride["id"], ana),
            )


def reset_demo(conn) -> None:
    print("--reset-demo: brišem sve demo podatke i ponovno punim.")
    conn.execute("DELETE FROM bookings")
    conn.execute("DELETE FROM rides")
    conn.execute("DELETE FROM users")
    conn.commit()


def main(argv: list[str]) -> int:
    dbmod.init_db(DB_PATH)
    conn = get_connection(DB_PATH)
    try:
        if "--reset-demo" in argv:
            reset_demo(conn)
        user_ids = ensure_users(conn)
        ensure_rides(conn, user_ids)
        ensure_sample_booking(conn, user_ids)
        conn.commit()

        users = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
        rides = conn.execute("SELECT COUNT(*) AS c FROM rides").fetchone()["c"]
        bookings = conn.execute("SELECT COUNT(*) AS c FROM bookings").fetchone()["c"]
        print(f"Seed gotov: {users} korisnika, {rides} vožnji, {bookings} rezervacija.")
        print(f"Demo prijava: ana@example.test / {DEMO_PASSWORD}")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
