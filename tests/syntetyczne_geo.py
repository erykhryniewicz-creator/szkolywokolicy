#!/usr/bin/env python3
"""Syntetyczny wynik geokodowania szkół w formacie „id:lat,lon;id:0;…” – do testów buildu, zanim przyjdą prawdziwe dane
(wzór: mapaprzedszkoli.pl, tests/syntetyczne_geo.py).

    python3 tests/syntetyczne_geo.py /tmp/geo-test.txt
    python3 tools/geo_import.py /tmp/geo-test.txt --wyjscie data/geo.json   # NIE commitować syntetycznego data/geo.json

Środki gmin: mediana współrzędnych przedszkoli z ../mapaprzedszkoli (data/geo.json i data/rspo.json, tylko odczyt), a bez
nich – środek prostokąta województwa przesunięty o skrót kodu gminy. Wieś: 1,5–5 km od środka gminy, budynek do 1,2 km od
środka miejscowości; ten sam adres – te same współrzędne. Co 12. adres „0” (brak wyniku), kilka punktów celowo poza województwem.
"""
import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import dane as D  # noqa: E402
import geo as G  # noqa: E402
import rejestr as R  # noqa: E402

# przybliżone środki dzielnic (jak CENTRA w site/static/najblizej.js) – placówki miast z dzielnicami wokół nich
DZ = {"Bemowo": (52.254, 20.910), "Białołęka": (52.320, 20.990), "Bielany": (52.290, 20.940), "Mokotów": (52.190, 21.030),
      "Ochota": (52.212, 20.975), "Praga-Południe": (52.240, 21.085), "Praga-Północ": (52.257, 21.035), "Rembertów": (52.258, 21.150),
      "Śródmieście": (52.232, 21.012), "Targówek": (52.285, 21.050), "Ursus": (52.195, 20.885), "Ursynów": (52.140, 21.045),
      "Wawer": (52.200, 21.170), "Wesoła": (52.240, 21.220), "Wilanów": (52.160, 21.090), "Włochy": (52.190, 20.935),
      "Wola": (52.235, 20.960), "Żoliborz": (52.268, 20.985)}
DZ_INNE = {("1261011", "Krowodrza"): (50.080, 19.900), ("1261011", "Nowa Huta"): (50.075, 20.040), ("1261011", "Podgórze"): (50.020, 19.960),
           ("1261011", "Śródmieście"): (50.075, 19.960), ("1061011", "Bałuty"): (51.805, 19.440), ("1061011", "Górna"): (51.730, 19.470),
           ("1061011", "Polesie"): (51.760, 19.400), ("1061011", "Śródmieście"): (51.772, 19.460), ("1061011", "Widzew"): (51.760, 19.530),
           ("3064011", "Grunwald"): (52.390, 16.870), ("3064011", "Jeżyce"): (52.425, 16.880), ("3064011", "Nowe Miasto"): (52.385, 16.990),
           ("3064011", "Stare Miasto"): (52.435, 16.945), ("3064011", "Wilda"): (52.380, 16.925), ("0264011", "Fabryczna"): (51.120, 16.940),
           ("0264011", "Krzyki"): (51.070, 17.010), ("0264011", "Psie Pole"): (51.150, 17.090), ("0264011", "Stare Miasto"): (51.110, 17.030),
           ("0264011", "Śródmieście"): (51.120, 17.060)}


def h(s, n):
    return int(hashlib.sha256(s.encode()).hexdigest()[:8], 16) % n


def przesun(lat, lon, km, az):
    return lat + km * math.cos(math.radians(az)) / 111.2, lon + km * math.sin(math.radians(az)) / (111.32 * math.cos(math.radians(lat)))


PRZEDSZKOLA = ROOT.parent / "mapaprzedszkoli" / "data"


def srodki_gmin():
    """Mediana położenia przedszkoli w gminie (prawdziwe współrzędne z mapaprzedszkoli.pl) – tylko jako tło do testów."""
    geo, rspo = PRZEDSZKOLA / "geo.json", PRZEDSZKOLA / "rspo.json"
    if not geo.exists() or not rspo.exists():
        return {}
    wsp = json.loads(geo.read_text(encoding="utf-8"))["wsp"]
    d = json.loads(rspo.read_text(encoding="utf-8"))
    k = d["kolumny"]
    ir, ig = k.index("Numer RSPO"), k.index("Kod terytorialny gmina")
    gm = R.Gminy()
    pts = defaultdict(list)
    for w in d["wiersze"]:
        p = wsp.get(str(w[ir]).strip())
        if not p:
            continue
        t7, _ = gm.resolve(w[ig])
        if t7:
            pts[t7].append(tuple(p))
    return {t: (G.mediana([p[0] for p in v]), G.mediana([p[1] for p in v])) for t, v in pts.items()}


def generuj(d):
    recs = [dict(s, ul=s.get("ul") or "") for s in d.szkoly]
    gm = d.gm
    sr = srodki_gmin()
    sr_pow = defaultdict(list)
    for t, p in sr.items():
        sr_pow[t[:4]].append(p)
    out, adresy = [], {}
    for r in recs:
        t7, woj = r["t7"], r["t7"][:2]
        klucz = (t7, R.fold(r["m"]), R.fold(r["ul"] or ""), r["nr"])
        if klucz in adresy:
            out.append(f"{r['rspo']}:{adresy[klucz]}")
            continue
        if h(str(klucz), 12) == 0:
            adresy[klucz] = "0"
            out.append(f"{r['rspo']}:0")
            continue
        dzc = DZ.get(r["dz"]) if t7 == "1465011" else DZ_INNE.get((t7, r["dz"]))
        if dzc:
            lat, lon = przesun(dzc[0], dzc[1], h(str(klucz) + "d", 2500) / 1000, h(str(klucz) + "e", 360))
        elif t7 in sr:
            lat, lon = sr[t7]
        elif sr_pow.get(t7[:4]):
            ps = sr_pow[t7[:4]]
            lat, lon = sum(p[0] for p in ps) / len(ps), sum(p[1] for p in ps) / len(ps)
            lat, lon = przesun(lat, lon, 3 + h(t7, 8000) / 1000, h(t7 + "a", 360))
        else:
            b = G.WOJ_RAMKI[woj]
            lat, lon = (b[0] + b[1]) / 2, (b[2] + b[3]) / 2
            lat, lon = przesun(lat, lon, h(t7, 40000) / 1000, h(t7 + "b", 360))
        if not dzc and R.fold(r["m"]) != R.fold(gm.g[t7]["name"]):   # wieś albo inna miejscowość gminy
            lat, lon = przesun(lat, lon, 1.5 + h(r["m"], 3500) / 1000, h(r["m"] + "k", 360))
        lat, lon = przesun(lat, lon, h(str(klucz), 1200) / 1000, h(str(klucz) + "x", 360))
        if h(str(klucz), 997) == 5:       # celowo zły punkt: inne województwo
            lat, lon = 54.4, 18.6 if woj != "22" else 22.0
        v = f"{lat:.5f},{lon:.5f}"
        adresy[klucz] = v
        out.append(f"{r['rspo']}:{v}")
    return ";".join(out)


if __name__ == "__main__":
    d = D.wczytaj()
    Path(sys.argv[1]).write_text(generuj(d), encoding="utf-8")
    print(f"Zapisano {sys.argv[1]}: {len(d.szkoly)} szkół")
