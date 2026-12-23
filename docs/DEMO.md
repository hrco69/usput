# DEMO.md — scenarij za videosnimku (2–4 min)

Snimaj u svježe pripremljenom demo okruženju. Prije snimanja:
```
python seed.py --reset-demo    # čisti demo podaci s aktualnim datumima
python app.py                  # http://127.0.0.1:5000
```
Konkretne rute/datume prilagodi stvarnim seed podacima (seed radi „sutra” i sljedećih dana). Primjeri niže odgovaraju zadanom seedu.

## Tok snimanja

**0:00–0:15 — Uvod i pokretanje**
Kratko predstavi projekt: „Usput — zajednički prijevoz po Zagrebu.” Pokaži terminal: `python app.py` i otvoren `http://127.0.0.1:5000`.

**0:15–0:35 — Početna i pretraga**
Na početnoj pokaži hero i pretragu. Odaberi **Vrapče → Centar**, datum **sutra**, klikni „Pronađi vožnju”. Pokaži rezultate na `/rides` i filtre.

**0:35–0:55 — Detalji vožnje**
Otvori Markovu vožnju **Vrapče → Centar (07:30)**. Pokaži rutu, vozača, slobodna mjesta i doprinos (1,50 €). Kao gost klikni „Prijavi se za rezervaciju” → vodi na prijavu.

**0:55–1:15 — Prijava i rezervacija**
Prijavi se kao **Ana** (`ana@example.test` / `UsputDemo2026!`, klik na demo račun popuni podatke). Vrati se na Markovu vožnju i klikni „Rezerviraj mjesto”. Pokaži potvrdu i smanjen broj slobodnih mjesta.

**1:15–1:35 — Moje vožnje**
Otvori „Moje vožnje”. Pokaži novu rezervaciju pod „Moje rezervacije”. Opcionalno otkaži rezervaciju i pokaži da se mjesto oslobodilo (pa po želji ponovno rezerviraj za nastavak).

**1:35–2:10 — Objava vlastite vožnje**
Klikni „Ponudi vožnju”. Ispuni npr. **Trešnjevka → Jarun**, datum za nekoliko dana, 3 mjesta, 1,00 €, auto „VW Golf”, kratka napomena. Objavi i pokaži detalje te novu vožnju pod „Vožnje koje nudim”.

**2:10–2:35 — Uređivanje i pretraga**
Uredi upravo objavljenu vožnju (npr. promijeni napomenu ili doprinos). Zatim je pronađi kroz pretragu na `/rides`. (Opcionalno: otkaži vožnju i pokaži status.)

**2:35–2:50 — Kod i GitHub**
Kratko pokaži strukturu projekta (`app.py`, `db.py`, `schema.sql`, `templates/`) i javni GitHub repozitorij. Završi.

## Kratko objašnjenje arhitekture (za pitanja profesora)
- **Tri tablice:** `users`, `rides`, `bookings`. Veze: vožnja ima vozača (`driver_id`), rezervacija povezuje vožnju i putnika.
- **Slobodna mjesta** se računaju: `capacity − COUNT(bookings)` — nema dupliciranog brojača koji bi se mogao razići.
- **Sprječavanje dvostruke rezervacije:** svaka rezervacija radi u SQLite transakciji `BEGIN IMMEDIATE`, ponovno provjeri status, datum, vlasništvo, postojeću rezervaciju i kapacitet, pa tek onda INSERT. Uz to `UNIQUE(ride_id, passenger_id)` na razini baze. Tako dva istovremena zahtjeva ne mogu prekoračiti kapacitet.
- **Sigurnost:** lozinke hashirane (Werkzeug), sve promjene stanja idu POST metodom uz CSRF token i provjeru vlasništva.
