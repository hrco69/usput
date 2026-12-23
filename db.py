"""Podatkovni sloj aplikacije Usput.

Sadrži:
- otvaranje SQLite konekcije (foreign_keys=ON, Row factory),
- inicijalizaciju sheme,
- pomoćne funkcije za vremensku zonu Europe/Zagreb i formatiranje,
- popis dozvoljenih lokacija (kvartova/čvorišta) u Zagrebu.

Prikaz i unos su u lokalnom zagrebačkom vremenu; u bazi se pohranjuje ISO 8601 UTC.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone, date
from pathlib import Path
from zoneinfo import ZoneInfo

ZAGREB = ZoneInfo("Europe/Zagreb")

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


def get_connection(db_path: str) -> sqlite3.Connection:
    """Otvori SQLite konekciju s uključenim foreign keyevima i Row factoryjem."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: str, schema_path: str | None = None) -> None:
    """Kreiraj potrebne direktorije i primijeni shemu (idempotentno)."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    if schema_path is None:
        schema_path = str(Path(__file__).with_name("schema.sql"))
    with get_connection(db_path) as conn:
        with open(schema_path, "r", encoding="utf-8") as fh:
            conn.executescript(fh.read())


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
