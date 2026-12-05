"""Mapy szkół z ulicami (kafelki OpenStreetMap) na stronach gmin, dzielnic i szkół – kontener dla site/static/mapa.js
(wzór: mapaprzedszkoli.pl, scripts/mapka.py).

Skrypt rysuje kafelki i pinezki sam (CSP: skrypty tylko z naszej domeny, kafelki jako obrazki, img-src w nagłówku).
Mapa wczytuje się dopiero, gdy czytelnik do niej przewinie albo kliknie „Pokaż mapę”. Zasady OSMF: widoczny podpis
„© OpenStreetMap”, zwykłe wczytywanie przez przeglądarkę. Współrzędne szkół: data/geo.json (scripts/geo.py).
"""
import html
import json
import math
from pathlib import Path
from urllib.parse import urlsplit

E = html.escape
_CFG = json.loads((Path(__file__).resolve().parent.parent / "site.json").read_text(encoding="utf-8"))
KAFLE = _CFG.get("kafle", "https://tile.openstreetmap.org/{z}/{x}/{y}.png")
KAFLE_HOST = "{0.scheme}://{0.netloc}".format(urlsplit(KAFLE))


def odleglosc_km(a, b):
    """Haversine między dwoma rekordami szkół (lat, lon), R = 6371 km – jak site/static/odleglosc.js."""
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def punkt(s, href, ten=False, km=None):
    """Pinezka dla mapa.js: [szer, dł, nazwa, adres strony, flagi (1 publiczna, 8 ta szkoła), ocena (0 brak), km (-1 brak)]."""
    return [round(s["lat"], 5), round(s["lon"], 5), s["nazwa"], href, (1 if s["pub"] else 0) | (8 if ten else 0),
            (s.get("oc") or {}).get("t") or 0, -1 if km is None else round(km, 1)]


def mapa_osm(punkty, opis, klasa="", krag=None):
    """Kontener mapy z legendą. krag: (szer, dł, km) – okrąg promienia wokół szkoły. Bez punktów: pusty napis."""
    if not punkty:
        return ""
    # atrybut w apostrofach: cudzysłowy JSON bez zamiany na &quot; (mniej bajtów na każdej stronie)
    dane = E(json.dumps(punkty, ensure_ascii=False, separators=(",", ":")), quote=False).replace("'", "&#39;")
    pub = any(p[4] & 1 and not p[4] & 8 for p in punkty)
    npub = any(not p[4] & 1 and not p[4] & 8 for p in punkty)
    ten = any(p[4] & 8 for p in punkty)
    kr = f' data-krag="{krag[0]},{krag[1]},{krag[2]}"' if krag else ""
    leg = (('<li class="om-l-ten">ta szkoła</li>' if ten else "") + ('<li class="om-l-pub">publiczne</li>' if pub else "")
           + ('<li class="om-l-npub">niepubliczne</li>' if npub else ""))
    return (f'<div class="omap{(" " + klasa) if klasa else ""}" data-omap data-kafle="{E(KAFLE)}" data-opis="{E(opis)}" data-pkt=\'{dane}\'{kr}>'
            '<div class="om-ph"><p>Tu wczyta się mapa z ulicami (OpenStreetMap).</p>'
            '<button type="button" class="btn btn-j" data-omap-start>Pokaż mapę</button></div></div>'
            f'<ul class="om-leg">{leg}<li class="om-l-tip">Kliknij pinezkę: nazwa, odległość i ocena. Odległość w linii prostej.</li></ul>')
