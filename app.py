"""Usput — Flask aplikacija za povezivanje vozača i putnika (zajednički prijevoz po Zagrebu).

Pokretanje (lokalno):
    python app.py            -> http://127.0.0.1:5000

Arhitektura:
- create_app(test_config) tvornica aplikacije radi odvojene testne baze,
- server-side forme + validacija, CSRF zaštita session tokenom,
- SQLite s transakcijama (BEGIN IMMEDIATE) za sigurne rezervacije bez prekomjerne rezervacije.
"""

from __future__ import annotations

import hmac
import os
import secrets
import sqlite3
from datetime import date, datetime
from functools import wraps
from pathlib import Path
from urllib.parse import urlparse

from flask import (
    Flask, abort, flash, g, redirect, render_template, request, session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

import db as dbmod
from db import (
    LOCATIONS, format_date_hr, format_datetime_long_hr, format_price_hr,
    format_time_hr, initials, local_day_bounds_utc, local_input_to_utc_iso,
    now_utc, parse_utc_iso, to_local,
)

MAX_NOTES = 300
DEMO_PASSWORD = "UsputDemo2026!"
DEMO_ACCOUNTS = [
    {"name": "Ana Horvat", "email": "ana@example.test"},
    {"name": "Marko Kovač", "email": "marko@example.test"},
    {"name": "Luka Marić", "email": "luka@example.test"},
]


# ---------------------------------------------------------------------------
# Tvornica aplikacije
# ---------------------------------------------------------------------------

def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)

    instance_path = Path(app.instance_path)
    try:
        instance_path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass  # serverless FS može biti read-only; tada koristimo env varijable

    default_db = str(instance_path / "usput.db")
    app.config.update(
        DATABASE=default_db,
        SECRET_KEY=_load_secret_key(instance_path),
        DEMO_MODE=True,  # lokalni demo: prikaži fiktivne račune na prijavi
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config:
        app.config.update(test_config)

    # Shema: lokalno (SQLite) kreiraj pri pokretanju; na Postgresu se primjenjuje
    # jednom preko seed.py (izbjegavamo spor cold-start i utrke pri svakom zahtjevu).
    if not dbmod.USE_POSTGRES:
        dbmod.init_db(app.config["DATABASE"])

    _register_teardown(app)
    _register_template_filters(app)
    _register_context(app)
    _register_routes(app)
    return app


def _load_secret_key(instance_path: Path) -> str:
    """SECRET_KEY iz okoline ili nasumično generiran lokalni secret u instance direktoriju.

    Na produkciji (Vercel) postavlja se preko env varijable; lokalni zapis u datoteku
    je u try/except jer serverless FS može biti read-only.
    """
    env_key = os.environ.get("SECRET_KEY") or os.environ.get("USPUT_SECRET_KEY")
    if env_key:
        return env_key
    key_file = instance_path / "secret_key.txt"
    try:
        if key_file.exists():
            return key_file.read_text(encoding="utf-8").strip()
        key = secrets.token_hex(32)
        key_file.write_text(key, encoding="utf-8")
        return key
    except OSError:
        return secrets.token_hex(32)  # fallback kad FS nije zapisiv


# ---------------------------------------------------------------------------
# Konekcija po zahtjevu
# ---------------------------------------------------------------------------

def get_db():
    if "db" not in g:
        g.db = dbmod.get_connection(_current_app_db_path())
    return g.db


def _current_app_db_path() -> str:
    from flask import current_app
    return current_app.config["DATABASE"]


def _register_teardown(app: Flask) -> None:
    @app.teardown_appcontext
    def close_db(exc):  # noqa: ANN001
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()


# ---------------------------------------------------------------------------
# CSRF (session token, usporedba u konstantnom vremenu)
# ---------------------------------------------------------------------------

def get_csrf_token() -> str:
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


def validate_csrf() -> None:
    sent = request.form.get("csrf_token", "")
    expected = session.get("csrf_token", "")
    if not expected or not hmac.compare_digest(sent, expected):
        abort(400, description="Nevaljan CSRF token. Osvježite stranicu i pokušajte ponovno.")


# ---------------------------------------------------------------------------
# Korisnik / autorizacija
# ---------------------------------------------------------------------------

def current_user():
    uid = session.get("user_id")
    if uid is None:
        return None
    if "user" not in g or g.get("user_id") != uid:
        g.user = get_db().execute(
            "SELECT id, name, email FROM users WHERE id = ?", (uid,)
        ).fetchone()
        g.user_id = uid
    return g.user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            flash("Za tu radnju potrebna je prijava.", "error")
            return redirect(url_for("login", next=request.full_path))
        return view(*args, **kwargs)
    return wrapped


def is_safe_next(target: str | None) -> bool:
    """Spriječi otvoreni redirect: dozvoli samo lokalne putanje."""
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc and target.startswith("/")


# ---------------------------------------------------------------------------
# Jinja filteri i globalni kontekst
# ---------------------------------------------------------------------------

def _register_template_filters(app: Flask) -> None:
    app.jinja_env.filters["date_hr"] = format_date_hr
    app.jinja_env.filters["time_hr"] = format_time_hr
    app.jinja_env.filters["datetime_hr"] = format_datetime_long_hr
    app.jinja_env.filters["price_hr"] = format_price_hr
    app.jinja_env.filters["initials"] = initials


def _register_context(app: Flask) -> None:
    @app.context_processor
    def inject_globals():
        return {
            "current_user": current_user(),
            "csrf_token": get_csrf_token(),
            "locations": LOCATIONS,
        }


# ---------------------------------------------------------------------------
# Upiti nad vožnjama
# ---------------------------------------------------------------------------

def _ride_with_seats_sql(where: str = "", order: str = "") -> str:
    return f"""
        SELECT r.*, u.name AS driver_name,
               r.capacity - COALESCE((
                   SELECT COUNT(*) FROM bookings b WHERE b.ride_id = r.id
               ), 0) AS available_seats,
               COALESCE((
                   SELECT COUNT(*) FROM bookings b WHERE b.ride_id = r.id
               ), 0) AS booked_count
        FROM rides r
        JOIN users u ON u.id = r.driver_id
        {where}
        {order}
    """


def fetch_ride(ride_id: int):
    return get_db().execute(
        _ride_with_seats_sql("WHERE r.id = ?"), (ride_id,)
    ).fetchone()


def search_rides(origin="", destination="", day_str="", free_only=False,
                 available_only=True):
    """Pretraga budućih aktivnih vožnji s filterima. Vraća listu Row objekata."""
    clauses = ["r.status = 'active'", "r.departure_at >= ?"]
    params: list = [now_utc().isoformat()]

    if origin:
        clauses.append("r.origin = ?")
        params.append(origin)
    if destination:
        clauses.append("r.destination = ?")
        params.append(destination)
    if day_str:
        try:
            day = datetime.strptime(day_str, "%Y-%m-%d").date()
            start, end = local_day_bounds_utc(day)
            clauses.append("r.departure_at BETWEEN ? AND ?")
            params.extend([start, end])
        except ValueError:
            pass  # nevaljan datum -> ignoriraj filtar
    if free_only:
        clauses.append("r.contribution_cents = 0")

    where = "WHERE " + " AND ".join(clauses)
    order = "ORDER BY r.departure_at ASC"
    rows = get_db().execute(_ride_with_seats_sql(where, order), params).fetchall()

    if available_only:
        rows = [r for r in rows if r["available_seats"] > 0]
    return rows


# ---------------------------------------------------------------------------
# Rute
# ---------------------------------------------------------------------------

def _register_routes(app: Flask) -> None:

    @app.route("/")
    def index():
        upcoming = search_rides()[:3]
        return render_template("index.html", upcoming=upcoming)

    @app.route("/rides")
    def rides():
        origin = request.args.get("origin", "").strip()
        destination = request.args.get("destination", "").strip()
        day_str = request.args.get("date", "").strip()
        free_only = request.args.get("free") == "1"
        available_only = request.args.get("available", "1") != "0"

        results = search_rides(origin, destination, day_str, free_only, available_only)
        return render_template(
            "rides.html",
            results=results,
            origin=origin,
            destination=destination,
            date=day_str,
            free_only=free_only,
            available_only=available_only,
        )

    @app.route("/rides/<int:ride_id>")
    def ride_detail(ride_id):
        ride = fetch_ride(ride_id)
        if ride is None:
            abort(404)

        user = current_user()
        booking = None
        is_owner = False
        if user:
            is_owner = ride["driver_id"] == user["id"]
            booking = get_db().execute(
                "SELECT id FROM bookings WHERE ride_id = ? AND passenger_id = ?",
                (ride_id, user["id"]),
            ).fetchone()

        is_past = parse_utc_iso(ride["departure_at"]) <= now_utc()
        passengers = []
        if is_owner:
            passengers = get_db().execute(
                """SELECT u.name FROM bookings b JOIN users u ON u.id = b.passenger_id
                   WHERE b.ride_id = ? ORDER BY b.created_at""",
                (ride_id,),
            ).fetchall()

        return render_template(
            "ride_detail.html",
            ride=ride,
            is_owner=is_owner,
            has_booking=booking is not None,
            is_past=is_past,
            passengers=passengers,
        )

    # --- Objava / uređivanje vožnje ---------------------------------------

    @app.route("/rides/new", methods=["GET", "POST"])
    @login_required
    def ride_new():
        if request.method == "POST":
            validate_csrf()
            data, errors = _parse_ride_form()
            if errors:
                return render_template(
                    "ride_form.html", mode="new", errors=errors, form=request.form,
                ), 400
            new_id = dbmod.insert_returning_id(
                get_db(),
                """INSERT INTO rides
                   (driver_id, origin, destination, departure_at, capacity,
                    contribution_cents, car, notes)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (current_user()["id"], data["origin"], data["destination"],
                 data["departure_at"], data["capacity"], data["contribution_cents"],
                 data["car"], data["notes"]),
            )
            get_db().commit()
            flash("Vožnja je objavljena.", "success")
            return redirect(url_for("ride_detail", ride_id=new_id))

        return render_template("ride_form.html", mode="new", errors={}, form={})

    @app.route("/rides/<int:ride_id>/edit", methods=["GET", "POST"])
    @login_required
    def ride_edit(ride_id):
        ride = fetch_ride(ride_id)
        if ride is None:
            abort(404)
        if ride["driver_id"] != current_user()["id"]:
            abort(403)
        if ride["status"] != "active":
            flash("Otkazana vožnja ne može se uređivati.", "error")
            return redirect(url_for("ride_detail", ride_id=ride_id))

        has_bookings = ride["booked_count"] > 0

        if request.method == "POST":
            validate_csrf()
            # Ako vožnja ima rezervacije, zaključaj rutu/datum/vrijeme.
            data, errors = _parse_ride_form(
                lock_route=has_bookings, existing=ride, min_capacity=ride["booked_count"],
            )
            if errors:
                return render_template(
                    "ride_form.html", mode="edit", ride=ride, errors=errors,
                    form=request.form, has_bookings=has_bookings,
                ), 400

            get_db().execute(
                """UPDATE rides SET origin=?, destination=?, departure_at=?,
                   capacity=?, contribution_cents=?, car=?, notes=? WHERE id=?""",
                (data["origin"], data["destination"], data["departure_at"],
                 data["capacity"], data["contribution_cents"], data["car"],
                 data["notes"], ride_id),
            )
            get_db().commit()
            flash("Vožnja je ažurirana.", "success")
            return redirect(url_for("ride_detail", ride_id=ride_id))

        # GET: popuni formu iz postojeće vožnje.
        local = to_local(parse_utc_iso(ride["departure_at"]))
        form = {
            "origin": ride["origin"],
            "destination": ride["destination"],
            "date": local.strftime("%Y-%m-%d"),
            "time": local.strftime("%H:%M"),
            "capacity": str(ride["capacity"]),
            "contribution": f"{ride['contribution_cents'] / 100:.2f}".replace(".", ","),
            "car": ride["car"] or "",
            "notes": ride["notes"] or "",
        }
        return render_template(
            "ride_form.html", mode="edit", ride=ride, errors={}, form=form,
            has_bookings=has_bookings,
        )

    @app.route("/rides/<int:ride_id>/cancel", methods=["POST"])
    @login_required
    def ride_cancel(ride_id):
        validate_csrf()
        conn = get_db()
        try:
            dbmod.begin_immediate(conn)
            ride = conn.execute(
                f"SELECT * FROM rides WHERE id = ?{dbmod.FOR_UPDATE}", (ride_id,)
            ).fetchone()
            if ride is None:
                conn.rollback()
                abort(404)
            if ride["driver_id"] != current_user()["id"]:
                conn.rollback()
                abort(403)
            # Otkaz cijele vožnje: status cancelled; veze (bookings) ostaju radi povijesti,
            # ali vožnja više nije aktivna pa rezervacije nisu aktivne.
            conn.execute("UPDATE rides SET status = 'cancelled' WHERE id = ?", (ride_id,))
            conn.commit()
        except dbmod.DbError:
            conn.rollback()
            raise
        flash("Vožnja je otkazana.", "success")
        return redirect(url_for("my_rides"))

    # --- Rezervacije -------------------------------------------------------

    @app.route("/rides/<int:ride_id>/book", methods=["POST"])
    @login_required
    def ride_book(ride_id):
        validate_csrf()
        user = current_user()
        conn = get_db()
        message, category = _book_seat(conn, ride_id, user["id"])
        flash(message, category)
        return redirect(url_for("ride_detail", ride_id=ride_id))

    @app.route("/bookings/<int:booking_id>/cancel", methods=["POST"])
    @login_required
    def booking_cancel(booking_id):
        validate_csrf()
        conn = get_db()
        booking = conn.execute(
            "SELECT * FROM bookings WHERE id = ?", (booking_id,)
        ).fetchone()
        if booking is None:
            abort(404)
        if booking["passenger_id"] != current_user()["id"]:
            abort(403)
        conn.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
        conn.commit()
        flash("Rezervacija je otkazana, mjesto je oslobođeno.", "success")
        return redirect(request.form.get("next") if is_safe_next(
            request.form.get("next")) else url_for("my_rides"))

    # --- Moje vožnje -------------------------------------------------------

    @app.route("/my-rides")
    @login_required
    def my_rides():
        uid = current_user()["id"]
        conn = get_db()
        my_bookings = conn.execute(
            _ride_with_seats_sql(
                "JOIN bookings b2 ON b2.ride_id = r.id AND b2.passenger_id = ?",
                "ORDER BY r.departure_at ASC",
            ),
            (uid,),
        ).fetchall()
        # Dohvati booking id i za svaku rezervaciju.
        booking_ids = {
            row["ride_id"]: row["id"]
            for row in conn.execute(
                "SELECT id, ride_id FROM bookings WHERE passenger_id = ?", (uid,)
            ).fetchall()
        }

        my_offered = conn.execute(
            _ride_with_seats_sql("WHERE r.driver_id = ?", "ORDER BY r.departure_at ASC"),
            (uid,),
        ).fetchall()
        # Imena putnika po vožnji (samo za vlastite vožnje).
        passengers_by_ride: dict[int, list[str]] = {}
        for ride in my_offered:
            names = conn.execute(
                """SELECT u.name FROM bookings b JOIN users u ON u.id = b.passenger_id
                   WHERE b.ride_id = ? ORDER BY b.created_at""",
                (ride["id"],),
            ).fetchall()
            passengers_by_ride[ride["id"]] = [n["name"] for n in names]

        nowv = now_utc()
        return render_template(
            "my_rides.html",
            my_bookings=my_bookings,
            booking_ids=booking_ids,
            my_offered=my_offered,
            passengers_by_ride=passengers_by_ride,
            now_iso=nowv.isoformat(),
        )

    # --- Autentikacija -----------------------------------------------------

    @app.route("/login", methods=["GET", "POST"])
    def login():
        mode = request.args.get("mode", "login")
        if request.method == "POST":
            validate_csrf()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            user = get_db().execute(
                "SELECT * FROM users WHERE email = ?", (email,)
            ).fetchone()
            if user is None or not check_password_hash(user["password_hash"], password):
                flash("Neispravan email ili lozinka.", "error")
                return render_template("auth.html", mode="login", form=request.form), 401
            session.clear()
            session["user_id"] = user["id"]
            flash(f"Dobro došli natrag, {user['name'].split()[0]}!", "success")
            return _redirect_after_auth()
        return render_template("auth.html", mode=mode, form={})

    @app.route("/register", methods=["POST"])
    def register():
        validate_csrf()
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        errors = {}
        if not (2 <= len(name) <= 60):
            errors["name"] = "Ime mora imati između 2 i 60 znakova."
        if "@" not in email or "." not in email.split("@")[-1]:
            errors["email"] = "Unesite ispravnu email adresu."
        if len(password) < 8:
            errors["password"] = "Lozinka mora imati najmanje 8 znakova."
        if not errors:
            existing = get_db().execute(
                "SELECT 1 FROM users WHERE email = ?", (email,)
            ).fetchone()
            if existing:
                errors["email"] = "Taj email je već registriran."
        if errors:
            return render_template(
                "auth.html", mode="register", form=request.form, errors=errors
            ), 400

        new_id = dbmod.insert_returning_id(
            get_db(),
            "INSERT INTO users (name, email, password_hash) VALUES (?,?,?)",
            (name, email, generate_password_hash(password)),
        )
        get_db().commit()
        session.clear()
        session["user_id"] = new_id
        flash("Račun je stvoren. Dobro došli u Usput!", "success")
        return _redirect_after_auth()

    @app.route("/logout", methods=["POST"])
    def logout():
        validate_csrf()
        session.clear()
        flash("Odjavljeni ste.", "success")
        return redirect(url_for("index"))

    # --- Error handleri ----------------------------------------------------

    @app.errorhandler(403)
    def forbidden(e):  # noqa: ANN001
        return render_template("error.html", code=403,
                               message="Nemate ovlasti za tu radnju."), 403

    @app.errorhandler(404)
    def not_found(e):  # noqa: ANN001
        return render_template("error.html", code=404,
                               message="Tražena stranica ili vožnja ne postoji."), 404

    @app.errorhandler(400)
    def bad_request(e):  # noqa: ANN001
        msg = getattr(e, "description", "Neispravan zahtjev.")
        return render_template("error.html", code=400, message=msg), 400


# ---------------------------------------------------------------------------
# Pomoćne: redirect, parsiranje forme, rezervacija
# ---------------------------------------------------------------------------

def _redirect_after_auth():
    target = request.args.get("next") or request.form.get("next")
    if is_safe_next(target):
        return redirect(target)
    return redirect(url_for("my_rides"))


def _parse_contribution(raw: str) -> tuple[int | None, str | None]:
    """Decimalni unos (npr. '1,50') -> centi, bez float zaokružnih grešaka."""
    raw = (raw or "").strip().replace(",", ".")
    if raw == "":
        return 0, None
    try:
        from decimal import Decimal, InvalidOperation
        value = Decimal(raw)
    except Exception:
        return None, "Doprinos mora biti broj."
    if value < 0 or value > 10:
        return None, "Doprinos mora biti između 0 i 10 €."
    cents = int((value * 100).to_integral_value())
    return cents, None


def _parse_ride_form(lock_route=False, existing=None, min_capacity=0):
    """Validira i parsira formu vožnje. Vraća (data, errors)."""
    f = request.form
    errors: dict[str, str] = {}

    origin = f.get("origin", "").strip()
    destination = f.get("destination", "").strip()
    date_str = f.get("date", "").strip()
    time_str = f.get("time", "").strip()
    car = f.get("car", "").strip()
    notes = f.get("notes", "").strip()

    if lock_route and existing is not None:
        # Rezervirana vožnja: zadrži originalnu rutu i vrijeme.
        origin = existing["origin"]
        destination = existing["destination"]
        departure_at = existing["departure_at"]
    else:
        if origin not in LOCATIONS:
            errors["origin"] = "Odaberite polazište."
        if destination not in LOCATIONS:
            errors["destination"] = "Odaberite odredište."
        if origin and origin == destination:
            errors["destination"] = "Polazište i odredište ne mogu biti isti."
        departure_at = None
        if not date_str or not time_str:
            errors["date"] = "Unesite datum i vrijeme polaska."
        else:
            try:
                departure_at = local_input_to_utc_iso(date_str, time_str)
                if parse_utc_iso(departure_at) <= now_utc():
                    errors["date"] = "Vrijeme polaska mora biti u budućnosti."
            except ValueError:
                errors["date"] = "Neispravan datum ili vrijeme."

    # Kapacitet
    capacity = None
    try:
        capacity = int(f.get("capacity", ""))
        if capacity < 1 or capacity > 4:
            errors["capacity"] = "Broj slobodnih mjesta mora biti između 1 i 4."
        elif capacity < min_capacity:
            errors["capacity"] = (
                f"Kapacitet ne može biti manji od broja rezervacija ({min_capacity})."
            )
    except (ValueError, TypeError):
        errors["capacity"] = "Odaberite broj slobodnih mjesta."

    # Doprinos
    cents, c_err = _parse_contribution(f.get("contribution", ""))
    if c_err:
        errors["contribution"] = c_err

    if len(notes) > MAX_NOTES:
        errors["notes"] = f"Napomena može imati najviše {MAX_NOTES} znakova."

    if errors:
        return {}, errors

    return {
        "origin": origin,
        "destination": destination,
        "departure_at": departure_at,
        "capacity": capacity,
        "contribution_cents": cents,
        "car": car or None,
        "notes": notes or None,
    }, {}


def _book_seat(conn, ride_id: int, user_id: int):
    """Rezervacija mjesta u jednoj transakciji sa zaključavanjem retka.

    SQLite: BEGIN IMMEDIATE. Postgres: SELECT ... FOR UPDATE. Vraća (poruka, kategorija).
    """
    try:
        dbmod.begin_immediate(conn)
        ride = conn.execute(
            f"SELECT * FROM rides WHERE id = ?{dbmod.FOR_UPDATE}", (ride_id,)
        ).fetchone()
        if ride is None:
            conn.rollback()
            abort(404)
        if ride["status"] != "active":
            conn.rollback()
            return "Vožnja je otkazana i ne može se rezervirati.", "error"
        if parse_utc_iso(ride["departure_at"]) <= now_utc():
            conn.rollback()
            return "Vožnja je već prošla i ne može se rezervirati.", "error"
        if ride["driver_id"] == user_id:
            conn.rollback()
            return "Ne možete rezervirati mjesto u vlastitoj vožnji.", "error"
        existing = conn.execute(
            "SELECT 1 FROM bookings WHERE ride_id = ? AND passenger_id = ?",
            (ride_id, user_id),
        ).fetchone()
        if existing:
            conn.rollback()
            return "Već imate rezervaciju za ovu vožnju.", "error"
        booked = conn.execute(
            "SELECT COUNT(*) AS c FROM bookings WHERE ride_id = ?", (ride_id,)
        ).fetchone()["c"]
        if booked >= ride["capacity"]:
            conn.rollback()
            return "Nažalost, vožnja je popunjena.", "error"
        conn.execute(
            "INSERT INTO bookings (ride_id, passenger_id) VALUES (?, ?)",
            (ride_id, user_id),
        )
        conn.commit()
        return "Mjesto je rezervirano! Vidimo se usput.", "success"
    except dbmod.IntegrityError:
        conn.rollback()
        return "Već imate rezervaciju za ovu vožnju.", "error"
    except dbmod.DbError:
        conn.rollback()
        raise


app = create_app()


if __name__ == "__main__":
    # Default: localhost, bez debug moda osim ako je izričito uključen.
    debug = os.environ.get("USPUT_DEBUG") == "1"
    app.run(host="127.0.0.1", port=5000, debug=debug)
