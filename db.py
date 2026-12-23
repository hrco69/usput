"""Podatkovni sloj aplikacije Usput.

Sadrži:
- otvaranje SQLite konekcije (foreign_keys=ON, Row factory),
- inicijalizaciju sheme,
- pomoćne funkcije za vremensku zonu Europe/Zagreb i formatiranje,
- popis dozvoljenih lokacija (kvartova/čvorišta) u Zagrebu.

Prikaz i unos su u lokalnom zagrebačkom vremenu; u bazi se pohranjuje ISO 8601 UTC.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone, date
from pathlib import Path
from zoneinfo import ZoneInfo

ZAGREB = ZoneInfo("Europe/Zagreb")

# ---------------------------------------------------------------------------
# Odabir backenda: lokalno SQLite, produkcija (Vercel) PostgreSQL.
# Ako je postavljen DATABASE_URL / POSTGRES_URL u okolini -> Postgres.
# ---------------------------------------------------------------------------
DATABASE_URL = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
if DATABASE_URL:
    # Ukloni eventualni BOM i razmake (npr. kad vrijednost dođe s BOM-om kroz CLI pipe).
    DATABASE_URL = DATABASE_URL.replace("﻿", "").strip()
USE_POSTGRES = bool(DATABASE_URL)
# Dodatak za zaključavanje retka u transakciji (Postgres) — SQLite koristi BEGIN IMMEDIATE.
FOR_UPDATE = " FOR UPDATE" if USE_POSTGRES else ""

# Unaprijed definirana mjesta (kvartovi i čvorišta). Nema geocodera; biranje iz selecta.
LOCATIONS = [
    "Vrapče",
    "Gajnice",
    "Črnomerec",
    "Trešnjevka",
    "Špansko",
    "Dubrava",
    "Maksimir",
    "Kvaternikov trg",
    "Glavni kolodvor",
    "Novi Zagreb",
    "Savski most",
    "Trnje",
    "Jarun",
    "Centar",
    "Borongaj",
    "Studentski centar",
]

HR_MONTHS = [
    "", "siječnja", "veljače", "ožujka", "travnja", "svibnja", "lipnja",
    "srpnja", "kolovoza", "rujna", "listopada", "studenoga", "prosinca",
]


class DbConnection:
    """Tanki omotač koji ujednačuje sqlite3 i psycopg3.

    - prevodi `?` placeholdere u `%s` za Postgres,
    - izlaže execute/commit/rollback/close jednako za oba backenda,
    - `row["stupac"]` radi na oba (sqlite3.Row odnosno psycopg dict_row).
    """

    def __init__(self, raw, is_postgres: bool):
        self._raw = raw
        self.is_postgres = is_postgres

    def execute(self, sql: str, params=()):
        if self.is_postgres:
            sql = sql.replace("?", "%s")
        return self._raw.execute(sql, params)

    def commit(self):
        self._raw.commit()

    def rollback(self):
        self._raw.rollback()

    def close(self):
        self._raw.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def get_connection(db_path: str | None = None) -> "DbConnection":
    """Otvori konekciju prema odabranom backendu."""
    if USE_POSTGRES:
        import psycopg
        from psycopg.rows import dict_row
        raw = psycopg.connect(DATABASE_URL, row_factory=dict_row, autocommit=False)
        return DbConnection(raw, True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return DbConnection(conn, False)


def init_db(db_path: str | None = None, schema_path: str | None = None) -> None:
    """Primijeni shemu (idempotentno) na odgovarajući backend."""
    if USE_POSTGRES:
        schema = Path(__file__).with_name("schema_pg.sql").read_text(encoding="utf-8")
        conn = get_connection()
        try:
            for stmt in [s.strip() for s in schema.split(";") if s.strip()]:
                conn.execute(stmt)
            conn.commit()
        finally:
            conn.close()
        return
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    if schema_path is None:
        schema_path = str(Path(__file__).with_name("schema.sql"))
    conn = get_connection(db_path)
    try:
        conn._raw.executescript(Path(schema_path).read_text(encoding="utf-8"))
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Pomoćne funkcije koje skrivaju razlike između backenda
# ---------------------------------------------------------------------------

def insert_returning_id(conn: "DbConnection", sql: str, params=()) -> int:
    """INSERT koji vraća id novog retka (RETURNING na Postgresu, lastrowid na SQLite)."""
    if conn.is_postgres:
        cur = conn.execute(sql + " RETURNING id", params)
        return cur.fetchone()["id"]
    cur = conn.execute(sql, params)
    return cur.lastrowid


def begin_immediate(conn: "DbConnection") -> None:
    """Započni transakciju sa zaključavanjem za pisanje.

    SQLite: BEGIN IMMEDIATE. Postgres: transakcija se automatski otvara
    (autocommit=False); zaključavanje retka radi se s `... FOR UPDATE` (vidi FOR_UPDATE).
    """
    if not conn.is_postgres:
        conn.execute("BEGIN IMMEDIATE")


# Iznimke po backendu (koristi se u logici rezervacija).
if USE_POSTGRES:
    import psycopg as _psycopg
    IntegrityError = _psycopg.errors.UniqueViolation
    DbError = _psycopg.Error
else:
    IntegrityError = sqlite3.IntegrityError
    DbError = sqlite3.Error


# ---------------------------------------------------------------------------
# Vrijeme: pretvorbe lokalno (Zagreb) <-> UTC, parsiranje i formatiranje
# ---------------------------------------------------------------------------

def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def local_input_to_utc_iso(date_str: str, time_str: str) -> str:
    """Pretvori lokalni datum (YYYY-MM-DD) i vrijeme (HH:MM) u ISO UTC string.

    Diže ValueError za nevaljan unos.
    """
    naive = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
    local_dt = naive.replace(tzinfo=ZAGREB)
    return local_dt.astimezone(timezone.utc).isoformat()


def parse_utc_iso(value: str) -> datetime:
    """Parsiraj pohranjeni ISO UTC string u aware datetime (UTC)."""
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def to_local(dt: datetime) -> datetime:
    return dt.astimezone(ZAGREB)


def local_day_bounds_utc(day: date) -> tuple[str, str]:
    """Vrati (početak, kraj) lokalnog zagrebačkog dana izražen u ISO UTC stringovima."""
    start_local = datetime(day.year, day.month, day.day, 0, 0, tzinfo=ZAGREB)
    end_local = datetime(day.year, day.month, day.day, 23, 59, 59, tzinfo=ZAGREB)
    return (
        start_local.astimezone(timezone.utc).isoformat(),
        end_local.astimezone(timezone.utc).isoformat(),
    )


# ---------------------------------------------------------------------------
# Formatiranje za prikaz (hrvatski)
# ---------------------------------------------------------------------------

def format_date_hr(dt_utc_iso: str) -> str:
    """'23. 12. 2026.' u lokalnom vremenu."""
    local = to_local(parse_utc_iso(dt_utc_iso))
    return f"{local.day}. {local.month}. {local.year}."


def format_time_hr(dt_utc_iso: str) -> str:
    """'07:30' u lokalnom vremenu."""
    local = to_local(parse_utc_iso(dt_utc_iso))
    return local.strftime("%H:%M")


def format_datetime_long_hr(dt_utc_iso: str) -> str:
    """'24. prosinca 2026. u 07:30'."""
    local = to_local(parse_utc_iso(dt_utc_iso))
    return f"{local.day}. {HR_MONTHS[local.month]} {local.year}. u {local.strftime('%H:%M')}"


def format_price_hr(contribution_cents: int) -> str:
    """'1,50 €' ili 'Besplatno'."""
    if not contribution_cents:
        return "Besplatno"
    euros = contribution_cents / 100
    return f"{euros:.2f}".replace(".", ",") + " €"


def initials(name: str) -> str:
    parts = [p for p in name.strip().split() if p]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][0].upper()
    return (parts[0][0] + parts[-1][0]).upper()
