# szkolywokolicy.pl

Szkoły podstawowe z oficjalnymi wynikami egzaminu ósmoklasisty: strona każdej szkoły, rankingi gmin, dzielnic, województw i Polski, „Szukaj najbliżej” (adres → promień → top 5 według wyników i odległość), porównywarka i jawna metodologia oceny. Strona statyczna: bez serwera, bazy danych i plików cookie.

**Stan: szkielet na DANYCH PRZYKŁADOWYCH.** Prawdziwych plików z RSPO i z wynikami egzaminu jeszcze nie ma w repozytorium (patrz „Dane” niżej). Na danych przykładowych build zawsze daje noindex, baner „Dane przykładowe” i `Disallow: /` w robots.txt, a na Cloudflare Pages (`CF_PAGES=1`) przerywa budowanie.

## Budowanie

```
python3 build.py
```

Wynik trafia do `dist/`. Python 3.9+, tylko biblioteka standardowa. Na danych przykładowych ułamek sekundy; test skali (ok. 13 tys. zmyślonych szkół we wszystkich gminach) to ok. 15,5 tys. plików i ok. 20 s.

Kontrola po zbudowaniu:

```
python3 tools/sprawdz.py                      # jeden h1, tytuły ≤ 60 i opisy 120–160 znaków, unikalne; linki, kotwice, JSON-LD, brak skryptów i stylów inline
python3 -m unittest discover -s tests         # ocena, ranking bez remisów, staniny, adapter RSPO i plików z wynikami, opisy stron
node --test tests/js/najblizej.test.js        # „Szukaj najbliżej”: top 5, filtry, TERYT z ULDK, odległość, adresy do geokodowania
python3 tools/zrzuty.py                       # zrzuty 390 i 1280 px do zrzuty/ (Playwright; GUGiK i kafelki mapy podstawione)
```

## Publikacja na Cloudflare Pages

1. Workers & Pages → Create → Pages → Connect to Git → to repozytorium.
2. Framework preset: None, build command: `python3 build.py`, output: `dist`.
3. Bez pliku `data/szkoly.json.gz` build na Cloudflare celowo się zatrzyma (dane przykładowe nie mogą trafić do sieci).

Limit Cloudflare Pages: 20 000 plików na wdrożenie. Build przerywa się powyżej 19 500 (`LIMIT_PLIKOW` w build.py). Szacunek dla prawdziwych danych: ok. 13,5 tys. stron szkół + ok. 2,5 tys. gmin + 37 dzielnic + województwa i rankingi + ok. 40 plików stałych ≈ 16,5 tys. Licea dodałyby ok. 2,3 tys. stron (razem blisko limitu): wtedy podział na drugi projekt Pages (np. licea pod osobną ścieżką/poddomeną) albo strony liceów tylko z wynikami.

## Adres bazowy i indeksowanie

Adres docelowy jest w `site.json` (`https://szkolywokolicy.pl`, domena w trakcie zakupu). `SITE_URL` w Cloudflare ma pierwszeństwo. Na `*.pages.dev` każda strona dostaje noindex (meta i nagłówek z `_headers`). `NOINDEX=1` wymusza noindex wszędzie. Mapa strony ma CORS (zgłaszanie do IndexNow); klucz IndexNow jest w `site/root/<klucz>.txt`.

## Dane

- `data/szkoly.json.gz` – **prawdziwe dane (jeszcze nie ma)**: szkoły z RSPO + wyniki szkół i jednostek. Tworzy go `scripts/przygotuj_dane.py` z surowych plików w `surowe/` (katalog w .gitignore). Przykład wywołania jest w nagłówku skryptu.
- `data/przyklad.json` – DANE PRZYKŁADOWE (zmyślone szkoły i wyniki, numery RSPO od 990001), generuje `tools/przyklad.py`. Nigdy nie publikować.
- `data/staniny.json` – przedziały skali staninowej szkół z tabel CKE „Wyniki szkół na skali staninowej” (źródło i data przy każdej tabeli). Na razie: matematyka 2024, matematyka 2025, polski 2025, odczytane przez WebFetch ze sprawozdań CKE (kopie na oke.poznan.pl) – pole `sprawdzone: false`, przed publikacją porównać z PDF. Brakuje: polski 2024, angielski 2024–2025 i całego 2026 (sprawozdania z września 2026). Build wypisuje lata i przedmioty bez skali (`bez_staninow` w build-raport.json).
- `data/gminy.json`, `data/gminy_slugi.json` – podział terytorialny z PRG i stała mapa TERYT → adres strony gminy (te same pliki co w mapaprzedszkoli.pl i czydzialkabudowlana.pl; dzięki temu `/szkoly/<slug>/` ma ten sam slug co `/przedszkola/<slug>/`).
- `data/siec.json` – strony gmin w mapaprzedszkoli.pl, mapazlobkow.pl, indekscenmieszkan.pl i czydzialkabudowlana.pl (tylko istniejące i w mapie strony). Odświeżanie: `python3 tools/siec.py` po zbudowaniu tamtych repozytoriów. Build tego pliku jeszcze nie używa (linki na stronach gmin w obie strony dodamy osobno).

### Czego potrzeba, żeby ruszyć z prawdziwymi danymi

1. **RSPO**: rspo.gov.pl → wyszukiwarka → typ „Szkoła podstawowa”, tylko działające → eksport CSV (osobno „Liceum ogólnokształcące”, jeśli licea).
2. **Wyniki szkół**: mapa.wyniki.edu.pl (Mapa wyników egzaminów, CIE) → egzamin ósmoklasisty → poziom szkół → eksport CSV za 2026, 2025, 2024 (i 2023). Jeśli eksport jest per przedmiot albo per województwo – wszystkie pliki. Gdy mapa nie daje całego kraju: pliki „Wyniki szkół” z 8 OKE.
3. Skale staninowe 2026 (i brakujące) z PDF sprawozdań CKE.

Potem: `python3 scripts/przygotuj_dane.py --rspo … --wyniki plik:rok[:przedmiot] … --stan-rspo RRRR-MM-DD --stan-wynikow RRRR-MM-DD --zrodlo-wyniki "…"`, `python3 build.py`, `python3 tools/sprawdz.py`. Adapter rozpoznaje kolumny po nazwach (RSPO/TERYT, liczba zdających, średni wynik, przedmiot, rok; także układ szeroki „język polski – średni wynik”). Po dostaniu prawdziwych plików trzeba sprawdzić statystyki adaptera i ewentualnie dopisać warianty nazw kolumn w `_rodzaj()`.

Adapter RSPO (`scripts/dane.py` + `scripts/rejestr.py`, wspólne zasady z mapaprzedszkoli.pl): przypisuje dzielnice Warszawy i delegatury Krakowa, Łodzi, Poznania i Wrocławia do miasta, poprawia nazwy z WIELKICH LITER, usuwa z nazw imiona i nazwiska osób, nie pokazuje e-maili w darmowych skrzynkach ani danych dyrektorów, pomija placówki zlikwidowane.

## Ocena i ranking (scripts/ocena.py, opis na /jak-liczymy-ocene/)

- Lata: ostatnie trzy z danych, wagi 1, 2, 3. Przedmioty: polski i matematyka (wymagane), angielski (gdy co najmniej 5 zdających).
- Przedmiot w roku liczony od 5 zdających (próg CKE dla wyników szkół). Różnica od średniej krajowej z tego roku i przedmiotu, pomnożona przez n / (n + 10) (ostrożność przy małych szkołach).
- Ocena względna: 1 + 9 × odsetek ocenianych szkół w Polsce z niższym wskaźnikiem (najlepsza = 10,0). Bez oceny: szkoły specjalne, dla dorosłych, bez wyników, mniej niż 10 zdających łącznie. Plakietka „mało zdających”: średnio < 15 na rok.
- Ranking numerowany kolejno, remisy rozstrzyga: liczba zdających, suma polski + matematyka w ostatnim roku, nazwa, RSPO.
- Staniny: z tabel CKE (wynik szkoły zaokrąglony do całości); do oceny nie wchodzą.

## Struktura

- `build.py` – generator: strony z `site/pages/` i z modelu, mapa strony, robots.txt, `_headers` (CSP bez inline, noindex dla pages.dev, CORS na sitemap.xml), dane dla skryptów w `dist/dane/` (`woj/<kod>.json`, `porownaj.json`, `szukaj.json`), ikony SVG, raport `build-raport.json`.
- `scripts/strony.py` – model i strony: szkoła (`/szkola/<rspo>-<slug>/`), gmina (`/szkoly/<slug>/`), dzielnica (`/szkoly/<miasto>/<dzielnica>/`), województwo (`/szkoly/<woj>/`), kraj (`/szkoly/`), rankingi (`/ranking/`, `/ranking/<woj>/`), wyniki egzaminu (`/wyniki-egzaminu-osmoklasisty/`).
- `scripts/dane.py` – wczytanie danych, wyniki jednostek (oficjalne albo liczone jako średnia ważona, oznaczone gwiazdką), staniny. `scripts/rejestr.py` – pomocnicze funkcje RSPO/PRG z mapaprzedszkoli.pl. `scripts/ocena.py` – ocena i ranking. `scripts/przygotuj_dane.py` – surowe pliki → data/szkoly.json.gz.
- `site/pages/` – strona główna, szukaj najbliżej, porównaj, szukaj po nazwie, jak liczymy ocenę, źródła danych, polityka prywatności, 404. Nagłówek `<!--meta {...} -->` na górze pliku.
- `site/static/` – `style.css`, `najblizej.js` (przeniesiony z mapaprzedszkoli.pl i przerobiony dla szkół; używa współrzędnych z danych, gdy są), `geokoder.js`, `odleglosc.js`, `mapa.js` (z mapaprzedszkoli.pl), `najblizej-pole.js`, `porownaj.js`, `szukaj.js`, `nav.js`, fonty (DM Sans i Barlow Semi Condensed, OFL, z indekscenmieszkan.pl i czydzialkabudowlana.pl), ikony.
- `tools/` – `sprawdz.py`, `zrzuty.py`, `przyklad.py`, `siec.py`, `grafiki.py` (favicon, apple-touch-icon, og.png; Playwright + Pillow).

## Wygląd

Zeszyt i świadectwo: atrament (granat #2338B0) do linków i przycisków, czerwony pasek świadectwa w znaku i przy ocenie 9,0+, kartka w linie z czerwonym marginesem na stronie głównej. Główny element: „linijka staninowa” (9 pól, pole szkoły wsuwa się po wczytaniu; bez animacji przy `prefers-reduced-motion`). Skala staninów rozbieżna: ochra poniżej średniej, szary środek, atrament powyżej (każde ramię sprawdzone walidatorem palet: jednolity odcień, rosnąca jasność, kontrast jasnego końca ≥ 2:1); stanin zawsze także liczbą i nazwą, nie samym kolorem.

## Przed publikacją

- Prawdziwe dane (`data/szkoly.json.gz`) i sprawdzone skale staninowe (`sprawdzone: true` w data/staniny.json).
- Domena: `url` w site.json już wskazuje docelową; do czasu podpięcia działa noindex na pages.dev.
- Linki „Zobacz też” między stronami gmin (data/siec.json gotowe).
