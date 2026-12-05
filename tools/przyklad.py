#!/usr/bin/env python3
"""DANE PRZYKŁADOWE do pracy nad wyglądem: python3 tools/przyklad.py -> data/przyklad.json

Zmyślone szkoły (numery RSPO od 990001, ulice o popularnych nazwach, współrzędne w okolicy prawdziwych gmin) i zmyślone
wyniki egzaminu. Plik ma "przyklad": true, więc build dokłada noindex, baner i Disallow w robots.txt, a na Cloudflare
Pages przerywa budowanie. Nigdy nie publikować.
"""
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import dane as D  # noqa: E402

RND = random.Random(2026)
# (TERYT gminy, dzielnica albo "", miejscowość, środek lat, lon, liczba szkół, rodzaj: miasto/podmiejska/wies)
MIEJSCA = [
    ("1465011", "Mokotów", "Warszawa", 52.193, 21.035, 14, "miasto"),
    ("1465011", "Ursynów", "Warszawa", 52.142, 21.048, 10, "miasto"),
    ("1465011", "Wola", "Warszawa", 52.236, 20.970, 9, "miasto"),
    ("1465011", "Śródmieście", "Warszawa", 52.230, 21.012, 7, "miasto"),
    ("1465011", "Bemowo", "Warszawa", 52.252, 20.912, 6, "miasto"),
    ("1261011", "Krowodrza", "Kraków", 50.080, 19.910, 6, "miasto"),
    ("1261011", "Nowa Huta", "Kraków", 50.072, 20.040, 6, "miasto"),
    ("1261011", "Podgórze", "Kraków", 50.030, 19.960, 7, "miasto"),
    ("1261011", "Śródmieście", "Kraków", 50.066, 19.946, 5, "miasto"),
    ("1418043", "", "Piaseczno", 52.081, 21.024, 10, "podmiejska"),
    ("1418032", "", "Lesznowola", 52.069, 20.925, 6, "podmiejska"),
    ("1418023", "", "Konstancin-Jeziorna", 52.093, 21.117, 5, "podmiejska"),
    ("3261011", "", "Koszalin", 54.190, 16.172, 12, "miasto"),
    ("3209073", "", "Sianów", 54.222, 16.291, 4, "wies"),
    ("0201032", "", "Gromadka", 51.370, 15.833, 3, "wies"),
    ("1219053", "", "Wieliczka", 49.987, 20.064, 7, "podmiejska"),
    ("1206172", "", "Zielonki", 50.120, 19.921, 5, "podmiejska"),
]
WIES = {"3209073": ["Sianów", "Dobrzyca", "Węgorzewo Koszalińskie", "Osieki"],
        "0201032": ["Gromadka", "Wierzbowa", "Osła"],
        "1418032": ["Lesznowola", "Mysiadło", "Magdalenka", "Łazy", "Nowa Iwiczna", "Wólka Kosowska"],
        "1206172": ["Zielonki", "Bibice", "Węgrzce", "Garlica Murowana", "Trojanowice"],
        "1418023": ["Konstancin-Jeziorna", "Konstancin-Jeziorna", "Słomczyn", "Czarnów", "Konstancin-Jeziorna"]}
PATRONI = ["im. Marii Konopnickiej", "im. Adama Mickiewicza", "im. Janusza Korczaka", "im. Marii Skłodowskiej-Curie",
           "im. Jana Pawła II", "im. Henryka Sienkiewicza", "im. Mikołaja Kopernika", "im. Tadeusza Kościuszki",
           "im. Jana Brzechwy", "im. Juliana Tuwima", "im. Kornela Makuszyńskiego", "im. Polskich Olimpijczyków",
           "im. Bohaterów Westerplatte", "im. Orła Białego", "im. Ireny Sendlerowej", "im. Fryderyka Chopina", ""]
ULICE = ["Szkolna", "Lipowa", "Klonowa", "Słoneczna", "Kwiatowa", "Polna", "Leśna", "Ogrodowa", "Parkowa", "Akacjowa",
         "Brzozowa", "Jasna", "Spacerowa", "Wiosenna", "Cicha", "Zielona", "Długa", "Krótka", "Sportowa", "Łąkowa"]
NIEPUBL = ["Niepubliczna Szkoła Podstawowa „Odkrywcy”", "Społeczna Szkoła Podstawowa nr {k} STO",
           "Szkoła Podstawowa Montessori „Mały Świat”", "Prywatna Szkoła Podstawowa „Akademia Młodych”",
           "Niepubliczna Szkoła Podstawowa „Kompas”", "Katolicka Szkoła Podstawowa im. św. Jadwigi Królowej",
           "Szkoła Podstawowa „Dwujęzyczna Przystań”"]
# średnie krajowe w danych przykładowych (zmyślone na potrzeby wyglądu)
KRAJ = {2024: {"pol": 66.0, "mat": 52.0, "ang": 69.0, "nie": 60.0},
        2025: {"pol": 64.0, "mat": 50.0, "ang": 70.0, "nie": 61.0},
        2026: {"pol": 65.0, "mat": 55.0, "ang": 73.0, "nie": 62.0}}
CENTYLE_STANINOW = [4, 11, 23, 40, 60, 77, 89, 96]   # ten sam podział co w skali staninowej CKE


def tel():
    return [{"tel": "+4822" + "".join(str(RND.randint(0, 9)) for _ in range(7)), "pokaz": "22 " + f"{RND.randint(100, 999)} {RND.randint(10, 99)} {RND.randint(10, 99)}"}]


def main():
    szkoly, wyniki = [], {}
    rspo = 990000
    nr_w_miescie = {}
    for t7, dz, miasto, lat0, lon0, ile, rodzaj in MIEJSCA:
        for i in range(ile):
            rspo += 1
            k = nr_w_miescie[miasto] = nr_w_miescie.get(miasto, 0) + RND.randint(1, 9)
            m = miasto
            if t7 in WIES:
                m = WIES[t7][i % len(WIES[t7])]
            pub = RND.random() > (0.2 if rodzaj == "miasto" else 0.08)
            spec = rspo in (990004, 990061)
            dorosli = rspo == 990027
            if spec:
                nazwa = f"Specjalna Szkoła Podstawowa nr {k}"
            elif dorosli:
                nazwa = f"Szkoła Podstawowa dla Dorosłych nr {k}"
            elif pub:
                pat = RND.choice(PATRONI)
                if rodzaj == "wies":
                    nazwa = f"Szkoła Podstawowa {pat or 'im. Orła Białego'}"
                else:
                    nazwa = f"Szkoła Podstawowa nr {k}" + (f" {pat}" if pat else "")
            else:
                nazwa = RND.choice(NIEPUBL).format(k=RND.randint(1, 9))
            r = RND.random() * (1.6 if rodzaj == "miasto" else 2.4)
            a = RND.random() * 2 * math.pi
            lat = lat0 + r / 111 * math.cos(a)
            lon = lon0 + r / (111 * math.cos(math.radians(lat0))) * math.sin(a)
            zal = str(RND.choice([1905, 1924, 1937, 1958, 1964, 1972, 1985, 1999, 2004, 2011, 2017]))
            nowa = rspo in (990015, 990044, 990090)
            if nowa:
                zal = "2023-09-01"
            ul = f"ul. {RND.choice(ULICE)}"
            s = {"rspo": rspo, "nazwa": nazwa, "rejestr": nazwa.upper(), "typ": "sp", "pub": pub,
                 "organ": ("miasto na prawach powiatu" if rodzaj == "miasto" else "gmina") if pub else RND.choice(["stowarzyszenie", "fundacja", "spółka", "organizacja wyznaniowa"]),
                 "spec": spec, "dorosli": dorosli, "zespol": "zespol" if RND.random() < 0.2 else "", "nadrz": "",
                 "t7": t7, "dz": dz, "m": m, "ul": ul, "nr": str(RND.randint(1, 120)), "kod": f"{RND.randint(0, 99):02d}-{RND.randint(0, 999):03d}",
                 "tel": tel(), "email": f"sekretariat@sp{rspo % 1000}.przyklad.pl", "www": {"url": f"https://sp{rspo % 1000}.przyklad.pl", "pokaz": f"sp{rspo % 1000}.przyklad.pl"},
                 "lat": round(lat, 6), "lon": round(lon, 6), "zal": zal,
                 "uczniowie": None}
            # wyniki
            if nowa and rspo != 990044:
                s["uczniowie"] = RND.randint(40, 160)
                szkoly.append(s)
                continue
            efekt = RND.gauss(0, 7) + {"miasto": 3, "podmiejska": 1, "wies": -4}[rodzaj] + (5 if not pub else 0) - (12 if spec else 0)
            rozmiar = {"miasto": RND.randint(28, 115), "podmiejska": RND.randint(20, 80), "wies": RND.randint(5, 16)}[rodzaj]
            if not pub:
                rozmiar = RND.randint(8, 40)
            if spec or dorosli:
                rozmiar = RND.randint(5, 12)
            s["uczniowie"] = rozmiar * 8 + RND.randint(-15, 25)
            w = {}
            lata = [2026] if rspo == 990044 else [2024, 2025, 2026]
            for rok in lata:
                n = max(1, int(rozmiar * RND.uniform(0.85, 1.12)))
                rok_szum = RND.gauss(0, 3)
                prz = {}
                for p, mn in (("pol", 1.0), ("mat", 1.35), ("ang", 1.15)):
                    sr = KRAJ[rok][p] + mn * efekt + rok_szum + RND.gauss(0, 2.5 if n > 20 else 5)
                    if p == "ang" and rodzaj == "miasto":
                        sr += 4
                    prz[p] = [n if p != "ang" else max(1, n - (2 if rspo % 7 == 0 else 0)), round(min(97, max(12, sr)), 1)]
                if rspo % 7 == 0:
                    prz["nie"] = [2 + rspo % 3, round(KRAJ[rok]["nie"] + RND.gauss(0, 8), 1)]
                w[str(rok)] = prz
            wyniki[str(rspo)] = w
            szkoly.append(s)
    # skale staninowe do brakujących lat i przedmiotów: z rozkładu średnich szkół w danych przykładowych
    st_oficjalne = json.loads((ROOT / "data" / "staniny.json").read_text(encoding="utf-8"))["lata"]
    st_przyklad = {}
    for rok in KRAJ:
        for p in ("pol", "mat", "ang"):
            if p in st_oficjalne.get(str(rok), {}):
                continue
            sr = sorted(int(v[str(rok)][p][1] + 0.5) for v in wyniki.values() if str(rok) in v and p in v[str(rok)] and v[str(rok)][p][0] >= 5)
            cut = [sr[min(len(sr) - 1, int(len(sr) * c / 100))] for c in CENTYLE_STANINOW]
            przedz, od = [], min(sr)
            for i, c in enumerate(cut):
                do = max(od, c - 1)
                przedz.append([i + 1, od, do])
                od = do + 1
            przedz.append([9, od, max(od, max(sr))])
            st_przyklad.setdefault(str(rok), {})[p] = przedz
    jedn = {"kraj": {str(rok): {p: [380000, v] for p, v in prz.items()} for rok, prz in KRAJ.items()}}
    out = {"format": D.FORMAT, "przyklad": True, "stan_rspo": "2026-12-05", "stan_wynikow": "2026-12-05",
           "zrodla": {"rspo": "DANE PRZYKŁADOWE (zmyślone)", "wyniki": "DANE PRZYKŁADOWE (zmyślone)"},
           "szkoly": szkoly, "wyniki": wyniki, "jednostki": jedn, "staniny_przyklad": st_przyklad}
    (ROOT / "data" / "przyklad.json").write_text(json.dumps(out, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(f"data/przyklad.json: {len(szkoly)} szkół, {len(wyniki)} z wynikami (DANE PRZYKŁADOWE)")


if __name__ == "__main__":
    main()
