# OBRANA PROJEKTA — Usput (vodič za prezentaciju profesoru)

> Pročitaj ovo jednom u miru i proći ćeš kroz cijeli projekt. Reference tipa `app.py:262` su klikabilne u VS Codeu (Ctrl+klik ili Ctrl+G pa upiši broj) i skaču točno na taj red.

## 0. Rečenica za početak (elevator pitch)
„**Usput** je web-aplikacija za povezivanje vozača i putnika za svakodnevni zajednički prijevoz po Zagrebu. Vozač objavi slobodna mjesta u autu, putnik pretraži i rezervira vožnju. Napravljena je u Pythonu i Flasku, s bazom podataka, prijavom korisnika i serverskim formama. Radi lokalno, a postavljena je i na web."

- **Lokalno:** `python app.py` → http://127.0.0.1:5000
- **Živa verzija (web):** https://usput-three.vercel.app
- **Izvorni kod (GitHub):** https://github.com/hrco69/usput

---

## 1. Gdje je što — mapa projekta
| Datoteka / mapa | Što je unutra |
|---|---|
| `app.py` | Srce aplikacije: sve rute (stranice), prijava, sigurnost, rezervacije |
| `db.py` | Rad s bazom: spajanje, vrijeme (Zagreb), formatiranje, popis lokacija |
| `schema.sql` | Struktura baze za lokalni SQLite (3 tablice) |
| `schema_pg.sql` | Ista struktura za PostgreSQL (web verzija) |
| `seed.py` | Puni bazu demo podacima (3 korisnika, 12 vožnji) |
| `templates/` | HTML stranice (Jinja predlošci) — po jedan za svaki ekran |
| `static/css/style.css` | Cijeli dizajn (boje, raspored, responzivnost) |
| `static/js/app.js` | Malo JavaScripta (zamjena polja, profil izbornik) |
| `tests/test_app.py` | 20 automatiziranih testova |
| `requirements.txt` | Popis Python biblioteka |
| `docs/` | Dokumentacija: ovaj vodič, DEMO, README se nalazi u rootu |

> U VS Codeu lijevo u Exploreru vidiš točno ovu strukturu.

---

## 2. Tehnologije koje sam koristio (i što reći profesoru)
- **Python 3.12** — programski jezik backenda.
- **Flask 3** — web framework (rute, forme, sesije).
- **Jinja2** — predlošci (HTML + ubačeni podaci iz baze).
- **SQLite** — baza podataka lokalno (ugrađena u Python, datoteka na disku).
- **PostgreSQL (Neon)** — baza na webu (jer serverless hosting nema trajni disk za SQLite).
- **Werkzeug** — hashiranje lozinki (dolazi uz Flask).
- **HTML5 + CSS + malo vanilla JavaScripta** — frontend, bez ikakvih framework-a.
- **unittest** — automatizirani testovi (ugrađen u Python).
- **Git + GitHub** — verzioniranje i objava koda.
- **Vercel** — hosting (pokreće Python); **Neon** — PostgreSQL baza na webu.

**Što NISAM koristio (i to je namjerno):** nema Reacta, Dockera, vanjskog ORM-a, plaćanja, karata/GPS-a, chata, admin panela. Projekt je namjerno jednostavan MVP.

---

## 3. Šest glavnih ekrana (ovo profesor traži)
| # | Ekran | Ruta | Kod (funkcija) |
|---|---|---|---|
| 1 | Početna | `/` | `app.py:261` `index()` |
| 2 | Pretraga vožnji | `/rides` | `app.py:266` `rides()` |
| 3 | Detalji vožnje | `/rides/<id>` | `app.py:285` `ride_detail()` |
| 4 | Objava / uređivanje | `/rides/new`, `/rides/<id>/edit` | `app.py:322` `ride_new()`, `app.py:348` `ride_edit()` |
| 5 | Moje vožnje | `/my-rides` | `app.py:460` `my_rides()` |
| 6 | Prijava / registracija | `/login` (`?mode=register`) | `app.py:505` `login()`, `app.py:524` `register()` |

Pripadni HTML: `templates/index.html`, `rides.html`, `ride_detail.html`, `ride_form.html` (isti za objavu i uređivanje!), `my_rides.html`, `auth.html`.

---

## 4. Code tour — gdje točno pokazati u kodu
Kad profesor pita „pokaži mi…", otvori ovo:

**Pokretanje aplikacije (tvornica):** `app.py:48` `create_app()` — stvara Flask app, postavlja bazu, sigurnost i rute. Na dnu `app.py` je `app = create_app()`.

**Baza — spajanje:** `db.py:93` `get_connection()` i klasa `db.py:60` `DbConnection` (radi i sa SQLite i s Postgresom).

**Tri tablice:** `schema.sql` (users, rides, bookings). Veze: vožnja ima vozača (`driver_id`), rezervacija povezuje vožnju i putnika.

**Pretraga vožnji (SQL filteri):** `app.py:222` `search_rides()` — gradi upit po polazištu, odredištu, datumu; prikazuje samo buduće aktivne vožnje sa slobodnim mjestima.

**Slobodna mjesta se RAČUNAJU, ne spremaju:** `app.py:200` `_ride_with_seats_sql()` → `available_seats = capacity − COUNT(bookings)`. (Nema dva broja koja se mogu razići.)

**Rezervacija mjesta (najvažnije za obranu):** `app.py:680` `_book_seat()` — radi u transakciji, ponovno provjeri sve (status, datum, vlasništvo, već postojeću rezervaciju, kapacitet) pa tek onda upiše.

**Sprječavanje dvostruke/prekomjerne rezervacije:** `db.py:142` `begin_immediate()` + `db.py:32` `FOR_UPDATE` (zaključa redak vožnje) i `UNIQUE(ride_id, passenger_id)` u `schema.sql`.

**Sigurnost — CSRF token:** `app.py:127` `get_csrf_token()` i `app.py:133` `validate_csrf()` (uspoređuje u konstantnom vremenu).

**Sigurnost — lozinke:** registracija hashira lozinku (`app.py:524` `register()`, `generate_password_hash`), prijava provjerava hash (`app.py:505` `login()`, `check_password_hash`). Lozinke NIKAD nisu u čistom tekstu.

**Autorizacija (tko smije što):** `app.py:156` `login_required` (mora biti prijavljen) i provjere vlasništva u `ride_edit`/`ride_cancel` (samo vozač svoje vožnje).

**Validacija forme vožnje:** `app.py:610` `_parse_ride_form()` — zabranjuje isto polazište/odredište, prošlo vrijeme, nevaljan kapacitet; ne da smanjiti kapacitet ispod broja rezervacija.

**Vremenska zona:** `db.py:170` `local_input_to_utc_iso()` i `db.py:206-224` formatiranje — u bazi se sprema UTC, prikaz je u Europe/Zagreb i hrvatskom formatu (`24. 12. 2026.`, `07:30`, `1,50 €`).

**Demo podaci:** `seed.py` — 3 korisnika (Ana, Marko, Luka), 12 vožnji, 1 rezervacija.

---

## 5. Kako radi baza i zašto dvije (SQLite + PostgreSQL)
- **Lokalno** koristi se **SQLite** (`instance/usput.db`) — jednostavno, datoteka na disku. Shema: `schema.sql`.
- **Na webu (Vercel)** koristi se **PostgreSQL** (Neon) — jer Vercel je „serverless" i nema trajni disk pa SQLite tamo ne bi pamtio podatke. Shema: `schema_pg.sql`.
- Kod sam prepoznaje koju koristi: ako postoji `DATABASE_URL` u okolini → Postgres, inače SQLite (`db.py:26-30`). **Ista aplikacija, ista logika — samo drugi „pogon" baze.**

Ako profesor pita „zašto Postgres na webu?": „Jer serverless platforme nemaju trajni disk za SQLite datoteku, pa za web treba prava baza. Lokalno i za testove ostaje SQLite radi jednostavnosti."

---

## 6. Kako pokrenuti lokalno (ako to traži uživo)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python seed.py          # demo podaci
python app.py           # http://127.0.0.1:5000
```
Prijava: **ana@example.test** / **UsputDemo2026!** (na stranici prijave klik na demo račun popuni podatke).

## 7. Kako je hostano (web)
- **Vercel** pokreće Python/Flask (detektira `app` u `app.py`).
- **Neon** je PostgreSQL baza; spaja se preko tajne varijable `DATABASE_URL` (postavljena u Vercel postavkama, NIJE u kodu).
- `SECRET_KEY` je također tajna varijabla na Vercelu.
- Deploy je rađen Vercel CLI-jem; kod je na GitHubu.

## 8. Demo scenarij (2–4 min)
Detaljni scenarij korak-po-korak je u `docs/DEMO.md`. Ukratko: početna → pretraga Vrapče→Centar → detalji vožnje → prijava kao Ana → rezervacija → Moje vožnje → objava vlastite vožnje → uređivanje.

## 9. Screenshotovi
6 screenshotova svih ekrana je u `predaja/screenshots/` (01–06). Koristi ih u prezentaciji ili ih samo pokaži.

---

## 10. Moguća pitanja profesora + kratki odgovori
**„Kako sprječavaš da dvoje rezervira zadnje mjesto istovremeno?"**
→ Rezervacija je u bazičnoj transakciji sa zaključavanjem retka vožnje (SQLite `BEGIN IMMEDIATE`, Postgres `SELECT ... FOR UPDATE`). Unutar nje ponovno provjerim kapacitet pa tek upišem. Uz to, baza ima `UNIQUE(ride_id, passenger_id)` pa isti putnik ne može dvaput. (`app.py:680`)

**„Gdje su lozinke?"**
→ Hashirane u tablici `users` (Werkzeug `generate_password_hash`). Nikad u čistom tekstu. (`app.py:524`)

**„Što je CSRF i kako si ga riješio?"**
→ Zaštita da tuđa stranica ne pošalje zahtjev u moje ime. Svaka forma ima tajni token iz sesije koji server provjerava. (`app.py:133`)

**„Kako računaš slobodna mjesta?"**
→ `kapacitet − broj rezervacija`, izračunato SQL upitom; ne držim poseban brojač. (`app.py:200`)

**„Zašto Flask, a ne nešto drugo?"**
→ Jednostavan, daje pravi backend, bazu, forme i prijavu bez teškog framework-a — idealno za MVP i za razumjeti.

**„Koliko stranica/ekrana ima?"**
→ Točno 6 glavnih (vidi tablicu gore); objava i uređivanje dijele isti predložak, prijava i registracija isto.

**„Što bi dodao da ima više vremena?"**
→ Npr. uređivanje profila, ocjene vozača, poruke — ali to je svjesno izvan opsega ovog MVP-a.

## 11. Korištenje AI pomoći (budi iskren)
Projekt je izrađen uz pomoć AI alata, u skladu s pravilima kolegija. **Razumijem svaki dio koda** (ovaj vodič ti pomaže to i pokazati) i mogu ga samostalno objasniti i demonstrirati.

---

### Brzi podsjetnik linkova
- Živo: https://usput-three.vercel.app
- GitHub: https://github.com/hrco69/usput
- Lokalno: `python app.py` → http://127.0.0.1:5000
- Demo prijava: ana@example.test / UsputDemo2026!
