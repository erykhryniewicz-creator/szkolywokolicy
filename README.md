# szkolywokolicy.pl

Szkoły podstawowe z oficjalnymi wynikami egzaminu ósmoklasisty: strona każdej szkoły, rankingi gmin, dzielnic, województw i Polski, „Szukaj najbliżej” (adres → promień → top 5 według wyników i odległość), porównywarka i jawna metodologia oceny. Strona statyczna: bez serwera, bazy danych i plików cookie.

**Stan (5.12.2026): prawdziwe dane** (RSPO + wyniki E8 2024–2026) w `data/szkoly.json.gz`, repozytorium na GitHubie (erykhryniewicz-creator/szkolywokolicy), domena szkolywokolicy.pl przepięta na Cloudflare; czeka na projekt Pages. Gdyby zabrakło `data/szkoly.json.gz`, build bierze dane przykładowe: noindex, baner „Dane przykładowe”, `Disallow: /`, a na Cloudflare Pages (`CF_PAGES=1`) przerywa budowanie.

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

- `data/szkoly.json.gz` – **prawdziwe dane** (stan 5.12.2026): 14 190 działających szkół podstawowych z RSPO, wyniki E8 2024–2026 dla 12 312 z nich, wyniki gmin, powiatów, województw i kraju, mediany szkół. Tworzy go `scripts/przygotuj_dane.py` z surowych plików w `surowe/` (katalog w .gitignore, nie trafia do repozytorium).
- `data/przyklad.json` – DANE PRZYKŁADOWE (zmyślone szkoły i wyniki, numery RSPO od 990001), generuje `tools/przyklad.py`. Nigdy nie publikować. Build bierze je tylko, gdy nie ma `data/szkoly.json.gz`.
- `data/staniny.json` – przedziały skali staninowej szkół z tabel 6 „Wyniki szkół na skali staninowej” w sprawozdaniach CKE: polski, matematyka, angielski × 2024, 2025, 2026. Wszystkie odczytane bezpośrednio z PDF (widok strony w przeglądarce, 5.12.2026), `sprawdzone: true`, przy każdej tabeli URL, strona i data publikacji.
- `data/gminy.json`, `data/gminy_slugi.json` – podział terytorialny z PRG i stała mapa TERYT → adres strony gminy (te same pliki co w mapaprzedszkoli.pl i czydzialkabudowlana.pl; dzięki temu `/szkoly/<slug>/` ma ten sam slug co `/przedszkola/<slug>/`).
- `data/siec.json` – strony gmin w mapaprzedszkoli.pl, mapazlobkow.pl, indekscenmieszkan.pl i czydzialkabudowlana.pl (tylko istniejące i w mapie strony). Odświeżanie: `python3 tools/siec.py` po zbudowaniu tamtych repozytoriów. Build używa go w sekcji „Zobacz też” na stronach gmin (mapaprzedszkoli.pl linkuje z powrotem do `/szkoly/<slug>/`).

### Skąd są surowe pliki (pobrane 5.12.2026 przeglądarką Eryka, Claude in Chrome)

- `surowe/rspo_szkoly_podstawowe_2026-12-05.tsv` – eksport CSV wyszukiwarki rspo.gov.pl (`/api/Institution/Csv`, typ 3 „Szkoła podstawowa”, 14 190 placówek, wszystkie bez daty likwidacji). Już w przeglądarce usunięte: imię i nazwisko dyrektora, nazwa/REGON/NIP organu prowadzącego, nazwa podmiotu nadrzędnego, REGON/NIP szkoły, e-maile w darmowych skrzynkach (3316), imiona i nazwiska osób w nazwach poza patronami (3 nazwy). Nagłówek `#zrodlo`/`#usuniete` w pliku.
- `surowe/e8_2024_2026_09.tsv` – z plików XLSX Mapy wyników egzaminów CIE `mapa.wyniki.edu.pl/MapaEgzaminow/assets/data/CSV/E8/<rok>/E8_<rok>_<szkoly|gminy|powiaty|wojewodztwa>_09.xlsx` (wersja wrześniowa), przetworzone w przeglądarce do wierszy `S` (szkoła: rok, RSPO, TERYT gminy, rodzaj, publiczna, przedmiot:n,średni,mediana) i `J` (jednostka: rok, poziom, TERYT, przedmiot, n, średni). Szkół: 2024 – 11 171, 2025 – 12 400, 2026 – 12 486. Opis z arkusza „Legenda” w nagłówku pliku.
- `surowe/kawalki/` – kawałki base64 (gzip) przeniesione z karty przeglądarki; `tools/odbierz.py dodaj <wyniki read_page>` sprawdza hash każdego kawałka, `tools/odbierz.py sklej <nazwa> <n> <plik>` składa plik.

Odtworzenie danych: `python3 scripts/przygotuj_dane.py --rspo surowe/rspo_szkoly_podstawowe_2026-12-05.tsv --stan-rspo 2026-12-05 --e8 surowe/e8_2024_2026_09.tsv --stan-wynikow 2026-12-05 --zrodlo-rspo "…" --zrodlo-wyniki "…"`, potem `python3 build.py`, `python3 tools/sprawdz.py`.

Uwagi do wyników: średnia dla Polski = średnia ważona liczbą zdających z 16 województw (pliki CIE nie mają wiersza kraju; po zaokrągleniu zgadza się z CKE: 2026 – 65/55/73, 2025 – 64/50/70). Gminy miejsko-wiejskie: pliki CIE dzielą je na miasto (…4) i obszar wiejski (…5) – łączymy w gminę (…3) średnią ważoną, gdy obie części mają wynik. Gminy, które zmieniły rodzaj (wieś dostała prawa miejskie), przypisujemy do obecnego kodu PRG. Wyniki szkół z mniej niż 5 zdającymi nie są publikowane przez CIE (w pliku tylko liczba zdających).

Sprawdzenie wyrywkowe na mapa.wyniki.edu.pl (5.12.2026, 11 wartości, wszystkie zgodne co do 0,1 pkt proc.): RSPO 17340 Sulejów (2026 pol 45 zd./60,0%, mat 40,0%, ang 60,9%; 2024 pol 34/56,4%), 17537 Czernic (2026 pol 13/71,2%; 2025 mat 12/53,8%), 60142 Wielgomłyny (2026 pol 17/56,4%, ang 64,3%; brak wyników 2024 – na mapie też brak), 38444 Warszawa-Białołęka, niepubliczna (2026 mat 13/80,5%; 2025 ang 6/86,3%), 133623 Warszawa-Wola (2026 pol 69/74,5%; 2025 mat 24/74,6%).

### Stan prac (5.12.2026, przerwane: komputer Eryka wyłączany)

Zrobione: pobranie RSPO i E8 2024–2026 przez przeglądarkę, 9 skal staninowych z PDF, adapter (`--e8`), build na prawdziwych danych (16 749 stron, 16 790 plików, limit 19 500), `tools/sprawdz.py` bez błędów, 23 testy Pythona i 5 testów JS przechodzą, zrzuty 390/1280 w `zrzuty/` (przejrzane: główna, szkoła, gmina Warszawa, porównywarka, szukaj najbliżej). Karta Chrome zamknięta.

Zostało:
- `tools/zrzuty.py`: zaślepka usługi adresowej GUGiK zwraca pusty wynik, więc zrzut „Szukaj najbliżej” pokazuje „brak szkół w promieniu” (dane RSPO nie mają współrzędnych – w przeglądarce adresy szkół geokoduje GUGiK, jak w mapaprzedszkoli.pl). Do poprawy: zaślepka z punktem w EPSG:2180 (format w `site/static/geokoder.js`), żeby zrzut pokazał wyniki.
- Przejrzeć pozostałe zrzuty (ranking, wyniki, województwo, metodologia, bez oceny, dzielnica).
- Drobne: skróty w nazwach z RSPO typu „ks. DR.” zostają wielkimi literami; strona Warszawy ma 516 KB (długi ranking 449 szkół).
- Licea: osobny etap (z liceami ok. +2,3 tys. plików – wtedy podział na dwa projekty Pages albo stronicowanie).

Adapter RSPO (`scripts/dane.py` + `scripts/rejestr.py`, wspólne zasady z mapaprzedszkoli.pl): przypisuje dzielnice Warszawy i delegatury Krakowa, Łodzi, Poznania i Wrocławia do miasta, poprawia nazwy z WIELKICH LITER, usuwa z nazw imiona i nazwiska osób, nie pokazuje e-maili w darmowych skrzynkach ani danych dyrektorów, pomija placówki zlikwidowane.

## Współrzędne szkół (data/geo.json)

RSPO nie podaje położenia szkół. Wynik masowego geokodowania adresów w GUGiK UUG (przeglądarka, `SW_GEO.geokodujPlacowke`) przychodzi jako tekst „id:lat,lon;id:0;…” (id = RSPO, „0” = brak wyniku). Import i build:

    python3 tools/geo_import.py wynik.txt --data RRRR-MM-DD && python3 build.py

`scripts/geo.py` sprawdza zakres, prostokąt województwa i odległość od środka gminy (35 km) i wypisuje odrzucone. Gdy `data/geo.json` jest: współrzędne w kolumnach 15–16 `/dane/woj/<w>.json`, prostokąty województw w `data-zasieg` na `/szukaj-najblizej/` (wtedy bez pytania o dzielnicę i bez ULDK – w GUGiK tylko adres odwiedzającego i szkoły bez współrzędnych z okolicy), „Najbliższe szkoły” i mapa okolicy na stronie szkoły, mapa na stronach gmin i dzielnic. Bez pliku wszystko działa jak wcześniej. Test bez prawdziwych danych: `python3 tests/syntetyczne_geo.py /tmp/geo.txt && python3 tools/geo_import.py /tmp/geo.txt` (syntetycznego `data/geo.json` nie commitować). Wzór: mapaprzedszkoli.pl (commity 23cffeb, dc756be).

## Poradniki

`/poradniki/` i 14 artykułów w `site/pages/poradnik-*.html` (lista: `site/pages/poradniki.html`): egzamin ósmoklasisty 2027, punkty do liceum i technikum (rekrutacja 2027, dodany 7.12.2026), edukacja domowa (dodany 9.12.2026), trzy poradniki z danych – najlepsze szkoły w miastach, szkoły z paskiem, miasto czy wieś (10.12.2026), ferie zimowe 2027 i kalendarz roku szkolnego 2026/2027 (dodany 11.12.2026), zmiana szkoły w trakcie roku (dodany 14.12.2026), świadectwo z paskiem (dodany 16.12.2026), wyniki 2026, stanin, jak wybrać szkołę, szkoła obwodowa, publiczna/niepubliczna. Każda liczba z naszych danych wchodzi do tekstu przez token `{{P_…}}` liczony w `scripts/poradniki.py`, więc po aktualizacji danych tekst i tabele się nie rozjadą. Meta `"artykul"` dodaje JSON-LD Article, `"faq": true` – FAQPage z widocznych pytań. Przepisy i daty sprawdzone 5.12.2026 w tekstach ustaw (Prawo oświatowe Dz.U. 2026 poz. 820, ustawa o systemie oświaty Dz.U. 2025 poz. 881) i dokumentach CKE/MEN; źródła pod każdym tekstem. Dokładnych dni egzaminu 2027 nie podajemy: komunikatu CKE o harmonogramie nie dało się otworzyć bez przeglądarki (w tekście są miesiące z komunikatu CKE o dostosowaniach). Test: `tests/test_dane.py` (klasa Poradniki).

## Ocena i ranking (scripts/ocena.py, opis na /jak-liczymy-ocene/)

- Lata: ostatnie trzy z danych, wagi 1, 2, 3. Przedmioty: polski i matematyka (wymagane), angielski (gdy co najmniej 5 zdających).
- Przedmiot w roku liczony od 5 zdających (próg CKE dla wyników szkół). Różnica od średniej krajowej z tego roku i przedmiotu, pomnożona przez n / (n + 10) (ostrożność przy małych szkołach).
- Ocena względna: 1 + 9 × odsetek ocenianych szkół w Polsce z niższym wskaźnikiem (najlepsza = 10,0). Bez oceny: szkoły specjalne, dla dorosłych, bez wyników, mniej niż 10 zdających łącznie. Plakietka „mało zdających”: średnio < 15 na rok.
- Ranking numerowany kolejno, remisy rozstrzyga: liczba zdających, suma polski + matematyka w ostatnim roku, nazwa, RSPO.
- Staniny: z tabel CKE (wynik szkoły zaokrąglony do całości); do oceny nie wchodzą.

## Struktura

- `build.py` – generator: strony z `site/pages/` i z modelu, mapa strony, robots.txt, `_headers` (CSP bez inline, noindex dla pages.dev, CORS na sitemap.xml), dane dla skryptów w `dist/dane/` (`woj/<kod>.json`, `porownaj.json`, `szukaj.json`, `miejsca.json` – gminy z TERYT z liczbą szkół: gdy usługa adresowa zwraca kilka miejscowości o tej samej nazwie, `/szukaj-najblizej/` od razu wybiera miasto, a wsie opisuje gminą, powiatem i województwem), ikony SVG, raport `build-raport.json`.
- `scripts/strony.py` – model i strony: szkoła (`/szkola/<rspo>-<slug>/`), gmina (`/szkoly/<slug>/`), dzielnica (`/szkoly/<miasto>/<dzielnica>/`), województwo (`/szkoly/<woj>/`), kraj (`/szkoly/`), rankingi (`/ranking/`, `/ranking/<woj>/`), wyniki egzaminu (`/wyniki-egzaminu-osmoklasisty/`).
- `scripts/dane.py` – wczytanie danych, wyniki jednostek (oficjalne albo liczone jako średnia ważona, oznaczone gwiazdką), staniny. `scripts/rejestr.py` – pomocnicze funkcje RSPO/PRG z mapaprzedszkoli.pl. `scripts/ocena.py` – ocena i ranking. `scripts/przygotuj_dane.py` – surowe pliki → data/szkoly.json.gz.
- `site/pages/` – strona główna, szukaj najbliżej, porównaj, szukaj po nazwie, jak liczymy ocenę, źródła danych, polityka prywatności, 404. Nagłówek `<!--meta {...} -->` na górze pliku.
- `site/static/` – `style.css`, `najblizej.js` (przeniesiony z mapaprzedszkoli.pl i przerobiony dla szkół; używa współrzędnych z danych, gdy są), `geokoder.js`, `odleglosc.js`, `mapa.js` (z mapaprzedszkoli.pl), `najblizej-pole.js`, `porownaj.js`, `szukaj.js`, `nav.js`, fonty (DM Sans i Barlow Semi Condensed, OFL, z indekscenmieszkan.pl i czydzialkabudowlana.pl), ikony.
- `scripts/glowna.py` – liczniki, karta najlepszych szkół i ciekawostki na stronie głównej.
- `tools/` – `sprawdz.py`, `zrzuty.py`, `przyklad.py`, `siec.py`, `grafiki.py` (favicon, apple-touch-icon, og.png; Playwright + Pillow).

## Wygląd

Zeszyt, zakreślacz i świadectwo: atrament (granat #2338B0) do linków i przycisków, żółty zakreślacz (#FFD23F) pod tytułami sekcji i w haśle strony głównej, ciepłe tła (kartka w kratkę w żółtym świetle) w nagłówkach strony głównej, gmin, dzielnic, szkół i rankingów, czerwony pasek świadectwa w znaku i przy ocenie 9,0+. Skala staninów rozbieżna: ochra poniżej średniej, szary środek, atrament powyżej (każde ramię sprawdzone walidatorem palet); stanin zawsze także liczbą i nazwą, nie samym kolorem.

- Ocena 1–10 to pierścień (`conic-gradient`): klasa `g10`…`g100` (ocena w dziesiątych) ustawia wypełnienie, `oc-hi`/`oc-mid`/`oc-lo` kolor (od 7,0 / od 4,0 / niżej), `oc-pasek` od 9,0 ukośny czerwony pasek. Te same klasy nadają `najblizej.js` i `porownaj.js`. Pierścień napełnia się od zera (`@property --p`).
- Strona główna (`scripts/glowna.py`): wyszukiwarka adresu i nazwy na pierwszym ekranie, liczniki (liczą w górę w `nav.js`), karta „Najlepsze szkoły podstawowe” (top 5: Cała Polska albo województwo z listy, przełącza `nav.js`; bez skryptu Polska i linki do rankingów województw; „Pełny ranking” i „Szkoły w Twojej okolicy”), ciekawostki z danych (największy skok wyników r/r w gminie z ≥ 100 zdającymi, matematyka w 10 największych miastach, odsetek szkół powyżej średniej w trzech przedmiotach), kafle miast, „Zobacz też” z ikonami.
- Gminy i dzielnice: nagłówek z liczbami i najwyżej ocenianą szkołą („Porównaj 3 najlepsze”), wykres wyników z 3 lat na tle Polski (`wykres_lat`, inline SVG bez stylów), „Zobacz też” z ikonami. Szkoła: nagłówek z pierścieniem i miejscami w rankingach, wykres 3 lat, „Porównaj z najbliższą/sąsiednią szkołą”, „Szkoły w pobliżu”. Rankingi: podium pierwszej trójki.
- Ruch z umiarem: wejścia przy pojawieniu się na ekranie przez `animation-timeline: view()` (bez skryptu; animacja kończy się, zanim element jest cały widoczny), w innych przeglądarkach krótka animacja przy wczytaniu, przy `prefers-reduced-motion` i w druku bez ruchu. Mikrointerakcje: przyciski i karty unoszą się przy wskazaniu, „+ Porównaj” i promień „pykają” po wyborze.
- `tools/zrzuty.py` robi pierwszy ekran z ruchem, a całą stronę przy `prefers-reduced-motion` (zrzut całej strony nie przewija, więc wejścia przy przewijaniu stałyby w stanie początkowym).

## Przed publikacją

- Prawdziwe dane (`data/szkoly.json.gz`) i sprawdzone skale staninowe (`sprawdzone: true` w data/staniny.json).
- Domena: `url` w site.json już wskazuje docelową; do czasu podpięcia działa noindex na pages.dev.
- Linki „Zobacz też” między stronami gmin: zrobione (data/siec.json).
