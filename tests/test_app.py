"""Automatizirani testovi za Usput.

Koriste odvojenu privremenu SQLite bazu (nikad radnu/demo bazu).
Pokretanje: python -m unittest discover -s tests -v
"""

import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

# Omogući import iz roota projekta.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import db as dbmod  # noqa: E402
from app import create_app  # noqa: E402
from db import ZAGREB  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402


def future_iso(days=1, hour=8, minute=0):
    target = datetime.now(ZAGREB) + timedelta(days=days)
    local = datetime(target.year, target.month, target.day, hour, minute, tzinfo=ZAGREB)
    return local.astimezone(timezone.utc).isoformat()


def past_iso(days=1):
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


class UsputTestCase(unittest.TestCase):
    def setUp(self):
        self.db_fd, self.db_path = tempfile.mkstemp(suffix=".db")
        dbmod.init_db(self.db_path)
        self.app = create_app({
            "TESTING": True,
            "DATABASE": self.db_path,
            "SECRET_KEY": "test-secret",
            "WTF_CSRF_ENABLED": False,
        })
        self.client = self.app.test_client()
        self._seed_users()

    def tearDown(self):
        os.close(self.db_fd)
        os.unlink(self.db_path)

    # ---- pomoćne -----------------------------------------------------
    def _conn(self):
        return dbmod.get_connection(self.db_path)

    def _seed_users(self):
        conn = self._conn()
        pwd = generate_password_hash("lozinka123")
        for name, email in [("Ana Horvat", "ana@test.hr"),
                            ("Marko Kovač", "marko@test.hr"),
                            ("Luka Marić", "luka@test.hr")]:
            conn.execute("INSERT INTO users (name, email, password_hash) VALUES (?,?,?)",
                         (name, email, pwd))
        conn.commit()
        conn.close()

    def _csrf(self):
        with self.client.session_transaction() as sess:
            sess["csrf_token"] = "testtoken"
        return "testtoken"

    def login(self, email="ana@test.hr", password="lozinka123"):
        token = self._csrf()
        return self.client.post("/login", data={
            "email": email, "password": password, "csrf_token": token,
        }, follow_redirects=True)

    def logout(self):
        token = self._csrf()
        return self.client.post("/logout", data={"csrf_token": token}, follow_redirects=True)

    def create_ride(self, origin="Vrapče", destination="Centar", days=1, hour=8,
                    minute=0, capacity=2, contribution="1,50", car="Toyota Yaris", notes=""):
        token = self._csrf()
        target = datetime.now(ZAGREB) + timedelta(days=days)
        return self.client.post("/rides/new", data={
            "csrf_token": token, "origin": origin, "destination": destination,
            "date": target.strftime("%Y-%m-%d"), "time": f"{hour:02d}:{minute:02d}",
            "capacity": str(capacity), "contribution": contribution, "car": car, "notes": notes,
        }, follow_redirects=True)

    def insert_ride(self, driver_email, departure_at=None, capacity=2,
                    origin="Vrapče", destination="Centar", status="active",
                    contribution_cents=150):
        conn = self._conn()
        driver = conn.execute("SELECT id FROM users WHERE email=?", (driver_email,)).fetchone()
        if departure_at is None:
            departure_at = future_iso()
        cur = conn.execute(
            """INSERT INTO rides (driver_id, origin, destination, departure_at,
               capacity, contribution_cents, status) VALUES (?,?,?,?,?,?,?)""",
            (driver["id"], origin, destination, departure_at, capacity,
             contribution_cents, status))
        conn.commit()
        rid = cur.lastrowid
        conn.close()
        return rid

    # ---- 1. osnovne stranice ----------------------------------------
    def test_public_pages_load(self):
        self.insert_ride("marko@test.hr")
        for path in ["/", "/rides", "/login", "/login?mode=register"]:
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_ride_detail_and_404(self):
        rid = self.insert_ride("marko@test.hr")
        self.assertEqual(self.client.get(f"/rides/{rid}").status_code, 200)
        self.assertEqual(self.client.get("/rides/99999").status_code, 404)

    # ---- 2. registracija / login ------------------------------------
    def test_register_and_duplicate_email(self):
        token = self._csrf()
        r = self.client.post("/register", data={
            "csrf_token": token, "name": "Nova Osoba",
            "email": "nova@test.hr", "password": "tajnalozinka"}, follow_redirects=True)
        self.assertEqual(r.status_code, 200)
        # duplikat emaila
        token = self._csrf()
        r2 = self.client.post("/register", data={
            "csrf_token": token, "name": "Druga",
            "email": "nova@test.hr", "password": "tajnalozinka"})
        self.assertEqual(r2.status_code, 400)
        self.assertIn("već registriran".encode(), r2.data)

    def test_login_wrong_password(self):
        token = self._csrf()
        r = self.client.post("/login", data={
            "email": "ana@test.hr", "password": "krivo", "csrf_token": token})
        self.assertEqual(r.status_code, 401)

    # ---- 3. gost ne može objaviti/rezervirati -----------------------
    def test_guest_cannot_publish(self):
        r = self.client.get("/rides/new")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login", r.headers["Location"])

    def test_guest_cannot_book(self):
        rid = self.insert_ride("marko@test.hr")
        token = self._csrf()
        r = self.client.post(f"/rides/{rid}/book", data={"csrf_token": token})
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login", r.headers["Location"])

    # ---- 4. vozač kreira vožnju -------------------------------------
    def test_driver_creates_ride_visible(self):
        self.login("marko@test.hr")
        self.create_ride(origin="Špansko", destination="Borongaj")
        r = self.client.get("/rides?origin=Špansko&destination=Borongaj")
        self.assertIn("Špansko".encode(), r.data)
        self.assertIn("Borongaj".encode(), r.data)
        my = self.client.get("/my-rides")
        self.assertIn("Borongaj".encode(), my.data)

    # ---- 5. filteri -------------------------------------------------
    def _card(self, location):
        """Marker lokacije unutar kartice vožnje (ne dropdown opcije)."""
        return f'route-dot"></span>{location}'.encode()

    def test_filters_location_and_date(self):
        self.insert_ride("marko@test.hr", origin="Vrapče", destination="Centar",
                         departure_at=future_iso(days=1))
        self.insert_ride("luka@test.hr", origin="Dubrava", destination="Jarun",
                         departure_at=future_iso(days=3))
        r = self.client.get("/rides?origin=Vrapče")
        self.assertIn(self._card("Vrapče"), r.data)
        self.assertNotIn(self._card("Dubrava"), r.data)
        # datumski filtar na dan 3
        day = (datetime.now(ZAGREB) + timedelta(days=3)).strftime("%Y-%m-%d")
        r2 = self.client.get(f"/rides?date={day}")
        self.assertIn(self._card("Dubrava"), r2.data)
        self.assertNotIn(self._card("Vrapče"), r2.data)

    # ---- 6. rezervacija smanjuje mjesta -----------------------------
    def test_booking_reduces_seats(self):
        rid = self.insert_ride("marko@test.hr", capacity=2)
        self.login("ana@test.hr")
        token = self._csrf()
        self.client.post(f"/rides/{rid}/book", data={"csrf_token": token}, follow_redirects=True)
        conn = self._conn()
        cnt = conn.execute("SELECT COUNT(*) c FROM bookings WHERE ride_id=?", (rid,)).fetchone()["c"]
        conn.close()
        self.assertEqual(cnt, 1)
        my = self.client.get("/my-rides")
        self.assertIn("Rezervirano".encode(), my.data)

    # ---- 7. odbijene rezervacije ------------------------------------
    def test_double_booking_rejected(self):
        rid = self.insert_ride("marko@test.hr", capacity=2)
        self.login("ana@test.hr")
        token = self._csrf()
        self.client.post(f"/rides/{rid}/book", data={"csrf_token": token}, follow_redirects=True)
        token = self._csrf()
        self.client.post(f"/rides/{rid}/book", data={"csrf_token": token}, follow_redirects=True)
        conn = self._conn()
        cnt = conn.execute("SELECT COUNT(*) c FROM bookings WHERE ride_id=?", (rid,)).fetchone()["c"]
        conn.close()
        self.assertEqual(cnt, 1)

    def test_cannot_book_own_ride(self):
        self.login("marko@test.hr")
        rid = self.insert_ride("marko@test.hr")
        token = self._csrf()
        r = self.client.post(f"/rides/{rid}/book", data={"csrf_token": token}, follow_redirects=True)
        self.assertIn("vlastitoj vožnji".encode(), r.data)

    def test_full_ride_rejected(self):
        rid = self.insert_ride("marko@test.hr", capacity=1)
        # Luka rezervira prvi (popuni).
        self.login("luka@test.hr")
        token = self._csrf()
        self.client.post(f"/rides/{rid}/book", data={"csrf_token": token}, follow_redirects=True)
        self.logout()
        # Ana pokušava.
        self.login("ana@test.hr")
        token = self._csrf()
        r = self.client.post(f"/rides/{rid}/book", data={"csrf_token": token}, follow_redirects=True)
        self.assertIn("popunjena".encode(), r.data)

    # ---- 8. otkaz rezervacije oslobađa sjedalo ----------------------
    def test_cancel_booking_frees_seat(self):
        rid = self.insert_ride("marko@test.hr", capacity=1)
        self.login("ana@test.hr")
        token = self._csrf()
        self.client.post(f"/rides/{rid}/book", data={"csrf_token": token}, follow_redirects=True)
        conn = self._conn()
        bid = conn.execute("SELECT id FROM bookings WHERE ride_id=?", (rid,)).fetchone()["id"]
        conn.close()
        token = self._csrf()
        self.client.post(f"/bookings/{bid}/cancel", data={"csrf_token": token}, follow_redirects=True)
        conn = self._conn()
        cnt = conn.execute("SELECT COUNT(*) c FROM bookings WHERE ride_id=?", (rid,)).fetchone()["c"]
        conn.close()
        self.assertEqual(cnt, 0)

    # ---- 9. autorizacija i CSRF -------------------------------------
    def test_cannot_edit_others_ride(self):
        rid = self.insert_ride("marko@test.hr")
        self.login("ana@test.hr")
        self.assertEqual(self.client.get(f"/rides/{rid}/edit").status_code, 403)
        token = self._csrf()
        r = self.client.post(f"/rides/{rid}/cancel", data={"csrf_token": token})
        self.assertEqual(r.status_code, 403)

    def test_csrf_required(self):
        rid = self.insert_ride("marko@test.hr")
        self.login("ana@test.hr")
        # kriv token
        r = self.client.post(f"/rides/{rid}/book", data={"csrf_token": "krivo"})
        self.assertEqual(r.status_code, 400)

    # ---- 10. nevaljana stanja / input -------------------------------
    def test_cannot_book_past_ride(self):
        rid = self.insert_ride("marko@test.hr", departure_at=past_iso())
        self.login("ana@test.hr")
        token = self._csrf()
        r = self.client.post(f"/rides/{rid}/book", data={"csrf_token": token}, follow_redirects=True)
        self.assertIn("prošla".encode(), r.data)

    def test_cannot_book_cancelled_ride(self):
        rid = self.insert_ride("marko@test.hr", status="cancelled")
        self.login("ana@test.hr")
        token = self._csrf()
        r = self.client.post(f"/rides/{rid}/book", data={"csrf_token": token}, follow_redirects=True)
        self.assertIn("otkazana".encode(), r.data)

    def test_invalid_ride_input_rejected(self):
        self.login("marko@test.hr")
        token = self._csrf()
        # isto polazište i odredište
        r = self.client.post("/rides/new", data={
            "csrf_token": token, "origin": "Centar", "destination": "Centar",
            "date": (datetime.now(ZAGREB) + timedelta(days=1)).strftime("%Y-%m-%d"),
            "time": "08:00", "capacity": "2", "contribution": "1,00"})
        self.assertEqual(r.status_code, 400)

    def test_cannot_reduce_capacity_below_bookings(self):
        rid = self.insert_ride("marko@test.hr", capacity=2)
        # Ana rezervira.
        self.login("ana@test.hr")
        token = self._csrf()
        self.client.post(f"/rides/{rid}/book", data={"csrf_token": token}, follow_redirects=True)
        self.logout()
        # Marko pokušava smanjiti kapacitet na 0 (ispod 1 rezervacije i ispod minimuma).
        self.login("marko@test.hr")
        token = self._csrf()
        r = self.client.post(f"/rides/{rid}/edit", data={
            "csrf_token": token, "capacity": "1", "contribution": "1,00"})
        # ruta/datum zaključani (ima rezervaciju); kapacitet 1 == broj rezervacija je OK,
        # ali probajmo 0 -> nevaljano preko select-a nema 0, pa šaljemo ručno
        r0 = self.client.post(f"/rides/{rid}/edit", data={
            "csrf_token": token, "capacity": "0", "contribution": "1,00"})
        self.assertEqual(r0.status_code, 400)

    # ---- 11. postojanost nakon ponovnog otvaranja -------------------
    def test_data_persists_across_app_instances(self):
        self.login("marko@test.hr")
        self.create_ride(origin="Jarun", destination="Trnje")
        self.logout()
        # Nova instanca aplikacije nad istom bazom.
        app2 = create_app({"TESTING": True, "DATABASE": self.db_path,
                           "SECRET_KEY": "test-secret"})
        client2 = app2.test_client()
        r = client2.get("/rides?origin=Jarun")
        self.assertIn("Jarun".encode(), r.data)


if __name__ == "__main__":
    unittest.main()
