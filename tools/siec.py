#!/usr/bin/env python3
"""Odświeża data/siec.json: strony gmin w naszych pozostałych serwisach (mapaprzedszkoli.pl, mapazlobkow.pl,
indekscenmieszkan.pl, czydzialkabudowlana.pl), do których będziemy linkować ze stron gmin. Wzór: mapaprzedszkoli.pl.

Do listy trafia tylko strona, która na pewno istnieje: jej adres jest w mapie strony tamtego serwisu
(czyli strona bez noindex) i ma plik w jego dist/. Do tego ta sama gmina musi mieć ten sam adres (slug)
w obu serwisach (wspólna mapa TERYT7 -> slug), a gdy dist/ tego repozytorium jest zbudowany, także stronę tutaj.
Build czyta tylko data/siec.json, więc nie zależy od innych katalogów.

Użycie (najpierw `python3 build.py` w repozytoriach docelowych):
    python3 tools/siec.py              # repozytoria leżą obok tego: ../indekscenmieszkan itd.
    python3 tools/siec.py /katalog     # katalog, w którym leżą repozytoria
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEN = "szkolywokolicy"
CELE = ("mapaprzedszkoli", "mapazlobkow")   # tylko serwisy o tym samym temacie (dzieci), plan 16.12.2026
SERWISY = {  # adres, ścieżka strony gminy, mapa TERYT7 -> slug w repozytorium
    "ilekredytu": ("https://ilekredytu.pl", "/ceny-mieszkan/{slug}/", "data/slugi_miast.json"),
    "indekscenmieszkan": ("https://indekscenmieszkan.pl", "/{slug}/", "data/slugi_miast.json"),
    "czydzialkabudowlana": ("https://czydzialkabudowlana.pl", "/gmina/{slug}/", "data/gminy_slugi.json"),
    "mapaprzedszkoli": ("https://mapaprzedszkoli.pl", "/przedszkola/{slug}/", "data/gminy_slugi.json"),
    "mapazlobkow": ("https://mapazlobkow.pl", "/zlobki/{slug}/", "data/gminy_slugi.json"),
    "szkolywokolicy": ("https://szkolywokolicy.pl", "/szkoly/{slug}/", "data/gminy_slugi.json"),
}
LOC = re.compile(r"<loc>\s*(.*?)\s*</loc>")


def w_mapie_strony(dist):
    """Ścieżki z sitemap.xml (także z części, gdy to indeks map strony)."""
    sm = (dist / "sitemap.xml").read_text(encoding="utf-8")
    locs = LOC.findall(sm)
    if "<sitemapindex" in sm:
        locs = [u for czesc in locs for u in LOC.findall((dist / czesc.rsplit("/", 1)[1]).read_text(encoding="utf-8"))]
    return {re.sub(r"^https?://[^/]+", "", u) for u in locs}


def wykres(html):
    """Strona indekscenmieszkan.pl: 'kw' – wykres kwartalny, 'rok' – ceny rok po roku, None – tylko ostatnie 24 miesiące."""
    if "Przeciętna cena za m² w kwartałach" in html:
        return "kw"
    if 'id="lata"' in html:
        return "rok"
    return None


def main():
    katalog = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT.parent
    wlasne = json.loads((ROOT / SERWISY[TEN][2]).read_text(encoding="utf-8"))
    wlasne_t = {s: t for t, s in wlasne.items()}
    # gdy jest zbudowany dist/ tego serwisu: tylko gminy, które mają tu stronę (mniejszy plik)
    moje = ROOT / "dist"
    tutaj = set(wlasne_t)
    raport = ROOT / "build-raport.json"
    przyklad = not raport.exists() or json.loads(raport.read_text(encoding="utf-8")).get("przyklad", True)
    if (moje / "sitemap.xml").exists() and not przyklad:  # na danych przykładowych nie zawężamy (to tylko kilka gmin)
        tutaj = {s for s in tutaj if (moje / SERWISY[TEN][1].format(slug=s).lstrip("/") / "index.html").exists()}
    out = {"_opis": "Strony gmin w naszych serwisach (tylko istniejące i w mapie strony), do których linkujemy. "
                    "Odświeżanie: python3 tools/siec.py (po zbudowaniu repozytoriów docelowych)."}
    for cel in CELE:
        url, wzor, plik = SERWISY[cel]
        dist = katalog / cel / "dist"
        if not (dist / "sitemap.xml").exists():
            raise SystemExit(f"Brak {dist / 'sitemap.xml'}: najpierw python3 build.py w {katalog / cel}")
        mapa = json.loads((katalog / cel / plik).read_text(encoding="utf-8"))
        sciezki = w_mapie_strony(dist)
        slugi, inny_slug = [], []
        for t, slug in sorted(mapa.items(), key=lambda x: x[1]):
            p = wzor.format(slug=slug)
            if p not in sciezki or not (dist / p.lstrip("/") / "index.html").exists():
                continue
            if wlasne_t.get(slug) != t:
                inny_slug.append(f"{t} {slug}")
                continue
            if slug in tutaj:
                slugi.append(slug)
        wpis = {"url": url, "wzor": wzor, "slugi": slugi}
        if cel == "indekscenmieszkan" and TEN == "ilekredytu":
            rodzaj = {s: wykres((dist / s / "index.html").read_text(encoding="utf-8")) for s in slugi}
            wpis["kwartalnie"] = [s for s in slugi if rodzaj[s] == "kw"]
            wpis["rocznie"] = [s for s in slugi if rodzaj[s] == "rok"]
        out[cel] = wpis
        print(f"{cel}: {len(slugi)} stron gmin" + (f", pominięte (inny adres tej samej gminy): {', '.join(inny_slug)}" if inny_slug else ""))
    if TEN == "czydzialkabudowlana":
        # miejscownik dużych miast („w Warszawie”) do tekstów linków; kopia z indekscenmieszkan.pl (TERYT7 -> slug tego serwisu).
        # mapaprzedszkoli.pl celowo nie odmienia nazw („w mieście X”), ilekredytu.pl i indekscenmieszkan.pl mają własny plik.
        mc = json.loads((katalog / "indekscenmieszkan" / "data" / "miejscowniki.json").read_text(encoding="utf-8"))["miejscownik"]
        out["miejscowniki"] = {wlasne[t]: m for t, m in sorted(mc.items()) if t in wlasne and wlasne[t] in tutaj}
        print(f"miejscowniki: {len(out['miejscowniki'])}")
    (ROOT / "data" / "siec.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Zapisano {ROOT / 'data' / 'siec.json'}")


if __name__ == "__main__":
    main()
