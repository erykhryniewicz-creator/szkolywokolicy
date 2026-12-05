"""Współrzędne szkół z geokodowania adresów w GUGiK (UUG) – data/geo.json (wzór: mapaprzedszkoli.pl, scripts/geo.py).

Rejestr RSPO nie podaje położenia szkół. Adresy geokodowała przeglądarka (usługa adresowa GUGiK, ta sama logika co
site/static/geokoder.js: SW_GEO.geokodujPlacowke). Wynik przychodzi jako tekst „id:lat,lon;id:lat,lon;…” (id = numer RSPO,
WGS84 zaokrąglone do 1e-5, „id:0” = brak wyniku). tools/geo_import.py zamienia go na data/geo.json:

    {"_opis": …, "zrodlo": "GUGiK UUG (usługa geokodowania adresów), geokodowanie <data>", "stan": "<data>",
     "wsp": {"<rspo>": [lat, lon], …}}

Kontrola przy imporcie: szerokość 49–55, długość 14–24,2; punkt w prostokącie województwa szkoły (z zapasem,
WOJ_RAMKI sprawdzone na współrzędnych żłobków z rejestru MRPiPS); punkt nie dalej niż ODSTAJE_KM od środka (mediany)
pozostałych szkół gminy – inaczej to zwykle ta sama ulica w innej miejscowości. Odrzucone wypisujemy.
Build (build.py) dokłada współrzędne do rekordów, gdy plik istnieje; bez pliku wszystko działa jak wcześniej.
"""
import datetime as dt
import json
import math
import re
from collections import defaultdict
from pathlib import Path

PLIK = Path(__file__).resolve().parent.parent / "data" / "geo.json"
ZRODLO = "GUGiK UUG (usługa geokodowania adresów)"
LAT = (49.0, 55.0)
LON = (14.0, 24.2)
ZAPAS = 0.08          # stopnie dookoła prostokąta województwa
ODSTAJE_KM = 35       # dalej od mediany gminy: odrzucamy
MIN_GMINA = 4         # mediana gminy liczona, gdy gmina ma co najmniej tyle punktów

# prostokąty województw (min szer., max szer., min dł., max dł.)
WOJ_RAMKI = {
    "02": (50.09, 51.81, 14.81, 17.80), "04": (52.33, 53.78, 17.24, 19.78), "06": (50.25, 52.29, 21.61, 24.15),
    "08": (51.36, 53.12, 14.53, 16.42), "10": (50.84, 52.40, 18.07, 20.66), "12": (49.17, 50.53, 19.08, 21.42),
    "14": (51.01, 53.48, 19.26, 23.13), "16": (49.97, 51.20, 16.91, 18.72), "18": (49.00, 50.83, 21.14, 23.55),
    "20": (52.28, 54.41, 21.58, 23.95), "22": (53.49, 54.84, 16.70, 19.65), "24": (49.39, 51.10, 18.03, 19.98),
    "26": (50.17, 51.35, 19.70, 21.87), "28": (53.13, 54.46, 19.13, 22.89), "30": (51.10, 53.66, 15.78, 19.10),
    "32": (52.62, 54.57, 14.12, 16.99),
}


def odleglosc_km(lat1, lon1, lat2, lon2):
    """Haversine, R = 6371 km (jak scripts/mapka.py i site/static/odleglosc.js)."""
    la1, lo1, la2, lo2 = map(math.radians, (lat1, lon1, lat2, lon2))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def parsuj(tekst):
    """„id:lat,lon;id:0;…” -> ({rspo: (lat, lon) albo None}, [błędne fragmenty]). Spacje i nowe wiersze są dozwolone."""
    wyn, zle = {}, []
    for kawalek in re.split(r"[;\s]+", tekst.strip()):
        if not kawalek:
            continue
        m = re.fullmatch(r"(\d+):(?:0|(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?))", kawalek)
        if not m:
            zle.append(kawalek)
            continue
        rspo = int(m.group(1))
        wyn[rspo] = None if m.group(2) is None else (round(float(m.group(2)), 5), round(float(m.group(3)), 5))
    return wyn, zle


def w_ramce(woj, lat, lon):
    r = WOJ_RAMKI.get(woj)
    return r is None or (r[0] - ZAPAS <= lat <= r[1] + ZAPAS and r[2] - ZAPAS <= lon <= r[3] + ZAPAS)


def mediana(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def waliduj(punkty, rekordy):
    """punkty: {rspo: (lat, lon) | None}; rekordy: {rspo: t7 gminy}.
    -> (dobre {rspo: [lat, lon]}, odrzucone [(rspo, powód)], statystyka)."""
    dobre, odrz = {}, []
    st = {"wejscie": len(punkty), "brak_wyniku": 0, "nieznany_numer": 0}
    for rspo, p in punkty.items():
        if rspo not in rekordy:
            st["nieznany_numer"] += 1
            odrz.append((rspo, "numeru RSPO nie ma w danych"))
            continue
        if p is None:
            st["brak_wyniku"] += 1
            continue
        lat, lon = p
        woj = rekordy[rspo][:2]
        if not (LAT[0] <= lat <= LAT[1] and LON[0] <= lon <= LON[1]):
            odrz.append((rspo, f"poza Polską ({lat}, {lon})"))
        elif not w_ramce(woj, lat, lon):
            odrz.append((rspo, f"poza województwem {woj} ({lat}, {lon})"))
        else:
            dobre[rspo] = [lat, lon]
    # punkty daleko od reszty gminy (ta sama ulica w innej miejscowości)
    gm = defaultdict(list)
    for rspo, (lat, lon) in dobre.items():
        gm[rekordy[rspo]].append(rspo)
    odstaja = []
    for t7, ids in gm.items():
        if len(ids) < MIN_GMINA:
            continue
        mlat, mlon = mediana([dobre[i][0] for i in ids]), mediana([dobre[i][1] for i in ids])
        for i in ids:
            d = odleglosc_km(mlat, mlon, *dobre[i])
            if d > ODSTAJE_KM:
                odstaja.append((i, f"{d:.0f} km od środka pozostałych szkół gminy {t7}"))
    for i, powod in odstaja:
        dobre.pop(i, None)
        odrz.append((i, powod))
    st["dobre"] = len(dobre)
    st["odrzucone"] = len(odrz)
    st["bez_wsp"] = len(set(rekordy) - set(dobre))
    return dobre, odrz, st


def zapisz(dobre, data, plik=PLIK):
    obj = {"_opis": "Współrzędne szkół (WGS84) z geokodowania adresów z RSPO w usłudze adresowej GUGiK. "
                    "Klucz: numer RSPO. Tworzy: python3 tools/geo_import.py <plik>. Szkoły bez wpisu nie mają współrzędnych.",
           "zrodlo": f"{ZRODLO}, geokodowanie {data}", "stan": data,
           "wsp": {str(k): dobre[k] for k in sorted(dobre)}}
    Path(plik).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return obj


def wczytaj(plik=PLIK):
    """-> {"stan", "zrodlo", "wsp": {rspo(int): (lat, lon)}} albo None, gdy pliku nie ma."""
    plik = Path(plik)
    if not plik.exists():
        return None
    obj = json.loads(plik.read_text(encoding="utf-8"))
    return {"stan": obj.get("stan", ""), "zrodlo": obj.get("zrodlo", ZRODLO),
            "wsp": {int(k): (float(v[0]), float(v[1])) for k, v in obj.get("wsp", {}).items()}}


def dolacz(recs, geo):
    """Współrzędne z geo.json do rekordów bez współrzędnych (RSPO ich nie ma; gdyby kiedyś były, mają pierwszeństwo).
    -> statystyka do build-raport.json."""
    if not geo:
        return None
    n = 0
    for r in recs:
        p = geo["wsp"].get(r["rspo"])
        if p and r.get("lat") is None:
            r["lat"], r["lon"] = p
            r["geo"] = "gugik"
            n += 1
    return {"plik": "data/geo.json", "stan": geo["stan"], "zrodlo": geo["zrodlo"], "z_wsp": n,
            "bez_wsp": sum(1 for r in recs if r.get("lat") is None)}


def dzis():
    return dt.date.today().isoformat()
