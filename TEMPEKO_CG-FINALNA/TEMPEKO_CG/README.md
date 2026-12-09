# TEMPEKO CG
Studentski projekat – Savremene tehnologije / Zelena agenda.

## Pokretanje jednim klikom (Windows)
1. Raspakujte cijeli ZIP u poseban folder.
2. U folderu TEMPEKO_CG dvaput kliknite POKRENI.bat. Python mora biti instaliran. Nedostajuće biblioteke se instaliraju automatski.
3. Sačekajte da se otvori pregledač. Ostavite komandni prozor otvoren.
4. Za zaustavljanje pritisnite Ctrl+C u komandnom prozoru.
Ako je port 5000 zauzet, prvo zaustavite staru verziju aplikacije.
Ručno pokretanje: `py -m pip install -r requirements.txt`, `py app.py`, u drugom terminalu `py collector.py`.

## Podaci
- ZHMS HTML/JS: preuzimanje posljednje dostupne vrijednosti, bez izmišljanja. Uključeni originalni snimak koji je korisnica dostavila, 27.11.2026, jasno označen kao arhivski. Provjeriti dozvolu za automatizovano preuzimanje i redistribuciju prije javne objave; po potrebi ukloniti snimak i prilagoditi inicijalizaciju.
- Open-Meteo Historical API: prošli period, modelirani podaci. Uvesti npr. 01–31.07.2026 za svaki grad posebno. Nema prognoze. Uvoz uključuje naredni dan radi završetka posljednje noći.
- ZHMS zapis ne sadrži relativnu vlažnost. Eko asistent traži ručni unos spoljašnje i unutrašnje vlažnosti; bez aktuelnih mjerenja ne daje preporuku.
- SQLite: jedinstveni grad/vrijeme/izvor; lokalni dnevnik aktivnosti. Nije predviđen za više korisnika na javnom serveru.
- Grafikon je jednostavni JavaScript Canvas bez spoljne biblioteke. Pragovi 20/5 °C i pravila eko asistenta su projektni, zahtijevaju obrazloženje. Ušteda je scenario, ne dokaz.

## Predaja
Provjeriti oba mrežna izvora na svom računaru, uvesti istoriju, testirati sve stranice, napraviti snimke ekrana i postaviti kod na GitHub. Ne objavljivati privatne podatke domaćinstva ni bazu. U dokumentaciji navesti šta je zaista testirano. Izvorni kod ili javna aplikacija do 11.12.2026. u 23:59 prema zadatku. Word i poster u originalnim obrascima 48h prije ispita prema dodatnim uputstvima.

## Dopuna
Preuzeti HTML dokumenti su sačuvani kao tekst u data/istrazivanje, ne kao izvršni kod. Dugme Uvezi ZHMS grafikon uvozi temperaturu, vlagu, vjetar i padavine sa jednakim vremenskim oznakama. Grafikon je odvojen od aktuelnih mjerenja jer vremenska konvencija nije potvrđena. Ne koristi se za klasifikaciju noći ili Eko asistent. Sedmodnevni zahtjev nije vratio sedam dana. Collector se zaustavlja sa Ctrl+C bez tracebacka. Za pokretanje na Windowsu: py -m pip install -r requirements.txt, py app.py, u drugom terminalu py collector.py.
