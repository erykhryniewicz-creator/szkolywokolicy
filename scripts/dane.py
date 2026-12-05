"""Dane strony: szkoły z RSPO, wyniki egzaminu ósmoklasisty (CKE/OKE/CIE) i skale staninowe CKE.

Wejście (pierwszy istniejący plik):
  1. zmienna środowiskowa SZKOLY_JSON (ścieżka do .json albo .json.gz),
  2. data/szkoly.json.gz – prawdziwe dane przygotowane przez scripts/przygotuj_dane.py (trafia do repozytorium),
  3. data/przyklad.json – DANE PRZYKŁADOWE (zmyślone szkoły i wyniki) do pracy nad wyglądem. Build na nich zawsze daje
     noindex, baner „Dane przykładowe” i robots.txt z Disallow, a na Cloudflare Pages (CF_PAGES=1) przerywa budowanie.

Format pliku (oba warianty takie same, "przyklad": true tylko w danych przykładowych):
{
  "format": "szkolywokolicy-1", "przyklad": false,
  "stan_rspo": "RRRR-MM-DD",              # dzień pobrania wykazu z RSPO
  "stan_wynikow": "RRRR-MM-DD",           # dzień pobrania wyników
  "zrodla": {"rspo": "...", "wyniki": "..."},
  "szkoly": [ {rekord jak z normalizuj_szkole()} ],
  "wyniki": {"<rspo>": {"<rok>": {"pol": [liczba zdających, średni wynik %], "mat": [...], "ang": [...]}}},
  "jednostki": {"kraj": {...}, "w14": {...}, "p1465": {...}, "g1465011": {...}}   # oficjalne wyniki jednostek, ten sam układ
}
Skale staninowe: data/staniny.json (przedziały z tabel „Wyniki szkół na skali staninowej” w sprawozdaniach CKE).
"""
import gzip
import json
import os
import re
from pathlib import Path

import rejestr as R

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
FORMAT = "szkolywokolicy-1"

# przedmioty egzaminu ósmoklasisty: kod -> (nazwa, nazwa krótka, w ocenie)
PRZEDMIOTY = {
    "pol": ("język polski", "polski", True),
    "mat": ("matematyka", "matematyka", True),
    "ang": ("język angielski", "angielski", True),
    "nie": ("język niemiecki", "niemiecki", False),
    "fra": ("język francuski", "francuski", False),
    "his": ("język hiszpański", "hiszpański", False),
    "ros": ("język rosyjski", "rosyjski", False),
    "wlo": ("język włoski", "włoski", False),
}
GLOWNE = ["pol", "mat", "ang"]

# nazwy staninów według CKE (sprawozdania z egzaminu ósmoklasisty)
STANINY = {1: "najniższy", 2: "bardzo niski", 3: "niski", 4: "niżej średni", 5: "średni", 6: "wyżej średni",
           7: "wysoki", 8: "bardzo wysoki", 9: "najwyższy"}


def przedmiot_kod(v):
    t = R.fold(R.txt(v))
    if not t:
        return None
    for k, (n, kr, _) in PRZEDMIOTY.items():
        if t == k or t == R.fold(n) or t == R.fold(kr) or t.startswith(R.fold(kr)[:5]):
            return k
    if t.startswith(("jezyk pol", "polski", "jpol", "j polski")):
        return "pol"
    if t.startswith(("mat",)):
        return "mat"
    return None


def wynik_proc(v):
    """Średni wynik w procentach: „64,89”, „64.89 %”, 0.6489 -> 64.89 (albo None)."""
    if v is None or v == "":
        return None
    try:
        x = float(str(v).replace("%", "").replace(",", ".").strip())
    except ValueError:
        return None
    if 0 < x <= 1 and "." in str(v) and "%" not in str(v):
        x *= 100
    return round(x, 2) if 0 <= x <= 100 else None


def liczba_int(v):
    try:
        n = int(float(str(v).replace(" ", "").replace(" ", "").replace(",", ".")))
    except (TypeError, ValueError):
        return None
    return n if n >= 0 else None


# ----------------------------------------------------------------- szkoły z RSPO

def normalizuj_szkole(raw, gm, stat):
    """Rekord RSPO (dowolny wariant nazw pól, także wiersz CSV z wyszukiwarki rspo.gov.pl) -> rekord strony albo None."""
    lik = R.pole(raw, "likw")
    if lik and (R.data_iso(lik) or "zlikwid" in R.fold(R.txt(lik)) or lik is True):
        stat["zlikwidowane"] = stat.get("zlikwidowane", 0) + 1
        return None
    try:
        rspo = int(re.sub(r"\D", "", R.txt(R.pole(raw, "rspo"))))
    except ValueError:
        stat["bez_rspo"] = stat.get("bez_rspo", 0) + 1
        return None
    typ = R.typ_kod(R.pole(raw, "typ"))
    if not typ:
        k = R.txt(R.pole(raw, "typ"))[:60]
        stat.setdefault("typy_pominiete", {})
        stat["typy_pominiete"][k] = stat["typy_pominiete"].get(k, 0) + 1
        return None
    pub = R.publiczna(R.pole(raw, "publicznosc"))
    if pub is None:
        pub = "niepubl" not in R.fold(R.txt(R.pole(raw, "nazwa")))
        stat["publicznosc_zgadnieta"] = stat.get("publicznosc_zgadnieta", 0) + 1
    t7, dz = gm.resolve(R.pole(raw, "gmina_teryt"), R.pole(raw, "gmina"), R.pole(raw, "powiat"))
    if not t7:
        stat["bez_gminy"] = stat.get("bez_gminy", 0) + 1
        return None
    lat, lon = R.wsp(R.pole(raw, "lat")), R.wsp(R.pole(raw, "lon"))
    if lat is not None and lon is not None and not (48.9 < lat < 55.0 and 14.0 < lon < 24.3):
        lat, lon = (lon, lat) if (48.9 < lon < 55.0 and 14.0 < lat < 24.3) else (None, None)
    if lat is None or lon is None:
        lat = lon = None
    nr = R.txt(R.pole(raw, "nr"))
    lok = R.txt(R.pole(raw, "lokal"))
    if lok:
        nr = f"{nr}/{lok}" if nr else lok
    m = R.txt(R.pole(raw, "miejscowosc"))
    if dz:
        cn = gm.g[t7]["name"]
        z_m = re.sub(rf"^{re.escape(cn)}\s*[-–]\s*", "", m).strip()
        if z_m and R.fold(z_m) != R.fold(cn):
            dz = z_m
        m = cn
    kod = R.txt(R.pole(raw, "kod"))
    if re.fullmatch(r"\d{5}", kod):
        kod = kod[:2] + "-" + kod[2:]
    nazwa, osoba = R.nazwa_czysta(R.pole(raw, "nazwa"), z_osoba=True)
    if osoba:
        stat["nazwy_z_osoba"] = stat.get("nazwy_z_osoba", 0) + 1
    em_raw = R.txt(R.pole(raw, "email"))
    em = R.email_ok(em_raw)
    if em_raw and not em:
        stat["email_ukryty"] = stat.get("email_ukryty", 0) + 1
    zal = R.txt(R.pole(raw, "zal"))
    struktura = R.fold(R.txt(R.pole(raw, "struktura")))
    kat = R.fold(R.txt(R.pole(raw, "kategoria")))
    uczniowie = liczba_int(R.pole(raw, "dzieci"))
    spec_txt = R.fold(R.txt(R.pole(raw, "specyfika")))
    return {
        "rspo": rspo,
        "nazwa": nazwa,
        "rejestr": "" if osoba else R.txt(R.pole(raw, "nazwa")),
        "typ": typ,
        "pub": pub,
        "organ": R.organ_kod(R.pole(raw, "organ")),
        "spec": "specjaln" in spec_txt,
        "dorosli": "doros" in kat and "dziec" not in kat,
        "zespol": "filia" if "filia" in struktura else ("zespol" if "sklad" in struktura else ""),
        "nadrz": re.sub(r"\D", "", R.txt(R.pole(raw, "nadrzedny"))),
        "t7": t7,
        "dz": dz,
        "m": m or gm.g[t7]["name"],
        "ul": R.ulica_ok(R.pole(raw, "ulica")),
        "nr": nr,
        "kod": kod if re.fullmatch(r"\d{2}-\d{3}", kod) else "",
        "tel": R.telefony(R.pole(raw, "telefon")),
        "email": em,
        "www": R.www_ok(R.pole(raw, "www")),
        "lat": round(lat, 6) if lat is not None else None,
        "lon": round(lon, 6) if lon is not None else None,
        "zal": R.data_iso(zal) or (zal if re.fullmatch(r"(18|19|20)\d\d", zal) else ""),
        "uczniowie": uczniowie if uczniowie else None,
    }


# ----------------------------------------------------------------- wczytanie

class Dane:
    """Wszystko, z czego buduje się strona."""

    def __init__(self, obj, path, gm=None):
        self.path = Path(path)
        self.przyklad = bool(obj.get("przyklad"))
        self.gm = gm or R.Gminy()
        self.stan_rspo = obj.get("stan_rspo") or ""
        self.stan_wynikow = obj.get("stan_wynikow") or ""
        self.zrodla = obj.get("zrodla") or {}
        # na razie tylko szkoły podstawowe; licea (typ "lo", wyniki matury) to osobny etap – patrz README
        self.szkoly = [s for s in obj["szkoly"] if s["t7"] in self.gm.g and s.get("typ", "sp") == "sp"]
        self.wyniki = {}
        for rspo, lata in (obj.get("wyniki") or {}).items():
            out = {}
            for rok, prz in lata.items():
                w = {p: (int(v[0]), float(v[1])) for p, v in prz.items() if p in PRZEDMIOTY and v and v[1] is not None}
                if w:
                    out[int(rok)] = w
            if out:
                self.wyniki[int(rspo)] = out
        self.jedn_oficjalne = {}
        for k, lata in (obj.get("jednostki") or {}).items():
            self.jedn_oficjalne[k] = {int(rok): {p: (int(v[0]), float(v[1])) for p, v in prz.items() if p in PRZEDMIOTY}
                                      for rok, prz in lata.items()}
        self.lata = sorted({rok for w in self.wyniki.values() for rok in w} |
                           {rok for j in self.jedn_oficjalne.values() for rok in j})
        st = json.loads((DATA / "staniny.json").read_text(encoding="utf-8"))
        self.staniny = {int(rok): v for rok, v in st["lata"].items()}
        self.staniny_zrodla = st.get("zrodla", {})
        if self.przyklad:  # skale do danych przykładowych: brakujące lata i przedmioty wyliczone z danych przykładowych
            for rok, prz in (obj.get("staniny_przyklad") or {}).items():
                for p, przedz in prz.items():
                    self.staniny.setdefault(int(rok), {}).setdefault(p, {"przedzialy": przedz, "przyklad": True})

    @property
    def rok(self):
        """Ostatni rok z wynikami."""
        return self.lata[-1] if self.lata else None

    def stanin(self, rok, p, sr):
        """Stanin średniego wyniku szkoły według tabeli CKE dla roku i przedmiotu (wynik zaokrąglony do całości)."""
        t = (self.staniny.get(rok) or {}).get(p)
        if not t or sr is None:
            return None
        x = int(sr + 0.5)
        for s, od, do in t["przedzialy"]:
            if od <= x <= do:
                return s
        if x < t["przedzialy"][0][1]:
            return 1
        if x > t["przedzialy"][-1][2]:
            return 9
        return None


def plik_danych():
    env = os.environ.get("SZKOLY_JSON")
    if env:
        return Path(env)
    for p in (DATA / "szkoly.json.gz", DATA / "szkoly.json"):
        if p.exists():
            return p
    return DATA / "przyklad.json"


def wczytaj(path=None):
    path = Path(path) if path else plik_danych()
    raw = gzip.decompress(path.read_bytes()) if str(path).endswith(".gz") else path.read_bytes()
    obj = json.loads(raw.decode("utf-8"))
    if obj.get("format") != FORMAT:
        raise SystemExit(f"{path}: nieznany format (oczekiwano {FORMAT}); surowe pliki przygotuj przez scripts/przygotuj_dane.py")
    return Dane(obj, path)


# ----------------------------------------------------------------- wyniki jednostek

def klucze_jednostek(s):
    """Jednostki, do których należy szkoła: gmina (i dzielnica), powiat, województwo, kraj."""
    t7 = s["t7"]
    out = [("g" + t7, "gmina")]
    if s.get("dz"):
        out.insert(0, ("d" + t7 + ":" + s["dz"], "dzielnica"))
    out += [("p" + t7[:4], "powiat"), ("w" + t7[:2], "województwo"), ("kraj", "Polska")]
    return out


def policz_jednostki(d):
    """Wyniki jednostek: oficjalne, gdy są w pliku; brakujące liczymy jako średnią ważoną liczbą zdających ze szkół w danych
    (oznaczone "liczone": True, bo pomijają szkoły bez opublikowanego wyniku)."""
    suma = {}
    for s in d.szkoly:
        w = d.wyniki.get(s["rspo"])
        if not w:
            continue
        for k, _ in klucze_jednostek(s):
            for rok, prz in w.items():
                for p, (n, sr) in prz.items():
                    a = suma.setdefault(k, {}).setdefault(rok, {}).setdefault(p, [0, 0.0])
                    a[0] += n
                    a[1] += n * sr
    out = {}
    for k, lata in suma.items():
        for rok, prz in lata.items():
            for p, (n, tot) in prz.items():
                if n:
                    out.setdefault(k, {}).setdefault(rok, {})[p] = {"n": n, "sr": round(tot / n, 2), "liczone": True}
    for k, lata in d.jedn_oficjalne.items():
        for rok, prz in lata.items():
            for p, (n, sr) in prz.items():
                out.setdefault(k, {}).setdefault(rok, {})[p] = {"n": n, "sr": sr, "liczone": False}
    return out
