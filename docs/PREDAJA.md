# PREDAJA.md — checklist za predaju web-projekta

> Ograničeno na web-projekt. **Seminar je odgođen za zasebnu buduću sesiju i ne radi se sada.** Konačnu predaju uskladiti s punim profesorovim uputama.

## Status (ispuni kako napreduješ)
- [x] Projekt radi lokalno (`python app.py`), svih 6 ekrana i tokovi funkcioniraju
- [x] Automatizirani testovi prolaze (`python -m unittest discover -s tests -v`)
- [ ] GitHub repo kreiran i postavljen na **Public** (vidi napomenu o računu niže)
- [ ] Video snimljen kao MP4 i prikazuje svih šest ekrana te stvarne tokove
- [ ] YouTube upload i provjera dostupnosti linka u odjavljenom/incognito pregledniku (Public ili Unlisted; Public je sigurniji)
- [ ] TXT s oba stvarna linka i osobnim podacima (predložak: `predaja/Ime Prezime - Naziv predmeta.txt`)
- [ ] Moodle: predan TXT
- [ ] Teams → kanal grupe → Datoteke: TXT s linkovima, video ili dokument s linkom i svih šest PNG-ova
- [ ] 5–6 screenshotova (barem jedan po glavnom ekranu) u `predaja/screenshots/`

## Što još osobno moraš napraviti
1. **Potvrdi GitHub račun** (owner) i način autentikacije — vidi `docs/PROJECT_MEMORY.md` §6. Zatim push na javni repo.
2. **Snimi video** prema `docs/DEMO.md` (2–4 min, desktop web).
3. **Učitaj video na YouTube** i provjeri link u incognito pregledniku.
4. **Napravi screenshotove** svih šest ekrana (1440×900) iz pokrenute aplikacije s demo podacima.
5. **Ispuni TXT** stvarnim imenom, nazivom predmeta i linkovima; predaj na Moodle i Teams.

## Šest ekrana za screenshotove
1. `01-pocetna.png` — `/`
2. `02-pretraga-voznji.png` — `/rides`
3. `03-detalji-voznje.png` — `/rides/<id>`
4. `04-ponudi-voznju.png` — `/rides/new`
5. `05-moje-voznje.png` — `/my-rides`
6. `06-prijava.png` — `/login`

Screenshotovi ne smiju sadržavati stvarna imena, tokene ni privatne podatke. Spremi ih lokalno u `predaja/screenshots/` (mapa `predaja/` je izvan javnog repozitorija).
