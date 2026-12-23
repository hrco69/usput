# Usput — vozi se usput

**Usput** je studentska web-aplikacija za povezivanje vozača i putnika radi svakodnevnog zajedničkog prijevoza unutar Zagreba. Vozač objavi slobodna mjesta u svom automobilu, a putnik pronađe i rezervira vožnju za željenu rutu i datum.

> Slogan: „Vozi se usput.” · Poruka: „Pronađi prijevoz kroz Zagreb ili ponudi slobodno mjesto u svom automobilu.”

**🌐 Živa verzija:** https://usput-three.vercel.app · **Demo prijava:** `ana@example.test` / `UsputDemo2026!`

Ovo je **web-aplikacija za standardni internetski preglednik** (desktop, uz responzivnost za mobilne preglednike). Nije mobilna/native/PWA aplikacija. Namjerno mali MVP za demonstraciju, ne produkcijska platforma.

## Problem i rješenje
Mnogo ljudi svakodnevno putuje između sličnih zagrebačkih kvartova, a automobili često voze s praznim sjedalima. Usput spaja vozače sa slobodnim mjestima i putnike na istoj ruti te im omogućuje podjelu troška puta.

## Funkcije
- Pretraga vožnji po polazištu, odredištu i datumu, uz filtre (besplatne, prikaz popunjenih).
- Detalji vožnje s rutom, vozačem, slobodnim mjestima i predloženim doprinosom.
- Rezervacija jednog mjesta po korisniku, s otkazivanjem i oslobađanjem mjesta.
- Objava, uređivanje i otkazivanje vlastite vožnje (sa zaštitom kad postoje rezervacije).
- Pregled „Moje vožnje”: vlastite rezervacije i objavljene vožnje s imenima putnika.
- Registracija i prijava (hashirane lozinke), CSRF zaštita svih akcija.

## Tehnologije
- **Python 3.11+** (testirano na 3.12), **Flask 3**, **Jinja2**, **Werkzeug**
- **SQLite** preko ugrađenog `sqlite3` modula
- HTML5, jedan CSS (`static/css/style.css`), minimalan vanilla JS (`static/js/app.js`)
- Testovi: standardni `unittest` + Flask test client
- Vremenska zona: `zoneinfo` + `tzdata` (Europe/Zagreb)

Bez React/Next/Docker/vanjskog DB-a/ORM-a. Svi resursi su lokalni; font Manrope učitava se s Google Fonts uz fallback na `system-ui` ako nema mreže.

## Pokretanje

### Windows (PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python seed.py                 # demo podaci (idempotentno)
python app.py                  # http://127.0.0.1:5000
```

### macOS / Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python seed.py
python app.py                  # http://127.0.0.1:5000
```

Prvo pokretanje automatski kreira `instance/usput.db` i primjenjuje shemu. Aplikacija se po defaultu veže na `127.0.0.1:5000` bez debug moda.

## Demo računi (fiktivni, samo za lokalni prikaz)
| Ime | Email | Lozinka |
|-----|-------|---------|
| Ana Horvat | `ana@example.test` | `UsputDemo2026!` |
| Marko Kovač | `marko@example.test` | `UsputDemo2026!` |
| Luka Marić | `luka@example.test` | `UsputDemo2026!` |

Na stranici prijave klik na demo račun automatski popuni podatke. Računi su izmišljeni i ne smiju se koristiti u produkciji. Novi korisnik registrira se na `/login?mode=register`.

## Shema baze
Tri tablice (detalji u `schema.sql`):

| Tablica | Ključni stupci |
|---------|----------------|
| `users` | `id, name, email (UNIQUE NOCASE), password_hash, created_at` |
| `rides` | `id, driver_id→users, origin, destination, departure_at (ISO UTC), capacity (1–4), contribution_cents (0–1000), car, notes, status (active/cancelled)` |
| `bookings` | `id, ride_id→rides, passenger_id→users, created_at, UNIQUE(ride_id, passenger_id)` |

`available_seats = capacity − COUNT(bookings)` (računato, nikad duplicirano). Rezervacije i izmjene kapaciteta rade u transakciji `BEGIN IMMEDIATE` radi sprječavanja prekomjerne rezervacije.

## Glavne rute
| Ruta | Metoda | Opis |
|------|--------|------|
| `/` | GET | Početna: hero, pretraga, 3 nadolazeće vožnje |
| `/rides` | GET | Pretraga i rezultati s filterima |
| `/rides/<id>` | GET | Detalji vožnje + rezervacijski panel |
| `/rides/new` | GET/POST | Objava vožnje (auth) |
| `/rides/<id>/edit` | GET/POST | Uređivanje (samo vlasnik) |
| `/rides/<id>/cancel` | POST | Otkaz vožnje (vlasnik) |
| `/rides/<id>/book` | POST | Rezervacija mjesta (auth) |
| `/bookings/<id>/cancel` | POST | Otkaz rezervacije (putnik) |
| `/my-rides` | GET | Moje rezervacije i moje vožnje (auth) |
| `/login` (`?mode=register`) | GET/POST | Prijava / registracija |
| `/logout` | POST | Odjava |

## Testovi
```bash
python -m unittest discover -s tests -v
```
Testovi koriste odvojenu privremenu SQLite bazu (nikad radnu/demo bazu) i pokrivaju: učitavanje stranica, registraciju/login i duplikat emaila, zabranu za goste, kreiranje i pretragu vožnji, filtre po lokaciji i datumu, rezervaciju i smanjenje mjesta, odbijanje dvostruke/vlastite/pune rezervacije, otkaz rezervacije, autorizaciju i CSRF, nevaljana stanja te postojanost podataka.

## Demo backup i reprodukcija podataka
- `python seed.py` je **idempotentan**: ponovno pokretanje ne duplicira ponude niti briše korisničke podatke. Datumi se računaju relativno na dan pokretanja (sutra i sljedećih dana).
- `python seed.py --reset-demo` briše i ponovno puni **samo demo bazu** (jasno označena destruktivna opcija).
- `docs/demo-backup.sql` je demonstracijski SQL dump s isključivo fiktivnim podacima. Svježi `seed.py` uvijek daje aktualne datume; backup služi kao primjer i ne učitava se automatski preko postojeće baze.

## Hosting (živa verzija)
Aplikacija je postavljena na **Vercel** (pokreće Flask), s **PostgreSQL** bazom na **Neon**.
- Kod sam bira backend: ako je postavljen `DATABASE_URL`/`POSTGRES_URL` → PostgreSQL (`schema_pg.sql`), inače lokalni SQLite (`schema.sql`). Vidi `db.py`.
- Tajne (`DATABASE_URL`, `SECRET_KEY`) su Vercel environment varijable, nisu u kodu.
- Živi URL: https://usput-three.vercel.app
- Za školsku predaju dovoljan je i lokalni prikaz; hosting je dodatak.

## Ograničenja MVP-a (namjerno izostavljeno)
Nema stvarnih uplata, GPS-a/karata, optimizacije rute, chata, notifikacija, recenzija, admin panela, više gradova, serijskih ponavljajućih vožnji, potvrde e-maila, reset lozinke, vanjskog logina ni deploymenta. Doprinos je informativan prijedlog podjele troška, ne naplata.

## Resursi i licence
- Font **Manrope** (Google Fonts, SIL Open Font License), učitan s Google Fonts CDN-a uz `system-ui` fallback.
- Sve ilustracije (wordmark, hero kompozicija) izrađene su CSS-om; nema preuzetih slika ni tuđih logotipa.

## Napomena o korištenju AI pomoći
Projekt je izrađen uz pomoć AI programerskog alata, u skladu s pravilima kolegija. Student razumije kod i može ga samostalno demonstrirati i objasniti.
