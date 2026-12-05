#!/usr/bin/env python3
"""Import współrzędnych szkół z geokodowania w GUGiK -> data/geo.json (wzór: mapaprzedszkoli.pl, tools/geo_import.py).

Użycie:
    python3 tools/geo_import.py wynik.txt [--data 2026-12-05] [--wyjscie data/geo.json]
    python3 tools/geo_import.py - < wynik.txt
    python3 build.py

Wejście: tekst „id:lat,lon;id:lat,lon;…” (id = numer RSPO, r[0] w /dane/woj/<w>.json; WGS84 do 1e-5; „id:0” = brak wyniku).
Kontrola: zakres szerokości i długości, prostokąt województwa szkoły, odległość od środka gminy (scripts/geo.py).
Wypisuje: ile dobrych, ile bez wyniku, ile szkół z danych nie ma współrzędnych, listę odrzuconych.
Build dołącza współrzędne, gdy data/geo.json istnieje; bez pliku strona działa jak wcześniej (geokodowanie w przeglądarce).
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import dane as D  # noqa: E402
import geo as G  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plik", help="plik tekstowy z wynikiem geokodowania albo - (standardowe wejście)")
    ap.add_argument("--data", default=G.dzis(), help="data geokodowania (RRRR-MM-DD), domyślnie dziś")
    ap.add_argument("--wyjscie", default=str(G.PLIK), help="plik wynikowy, domyślnie data/geo.json")
    ap.add_argument("--dane", default=None, help="plik danych szkół (domyślnie jak w build.py)")
    a = ap.parse_args(argv)
    tekst = sys.stdin.read() if a.plik == "-" else Path(a.plik).read_text(encoding="utf-8")
    punkty, zle = G.parsuj(tekst)
    d = D.wczytaj(a.dane)
    if d.przyklad:
        print("UWAGA: dane przykładowe (data/przyklad.json) – numery RSPO nie będą pasować do prawdziwego geokodowania.")
    rekordy = {s["rspo"]: s["t7"] for s in d.szkoly}
    dobre, odrz, st = G.waliduj(punkty, rekordy)
    G.zapisz(dobre, a.data, a.wyjscie)
    brak_w_pliku = len(set(rekordy) - set(punkty))
    print(f"Wpisów w pliku: {st['wejscie']} (niezrozumiałych fragmentów: {len(zle)})")
    print(f"Ze współrzędnymi: {st['dobre']} z {len(rekordy)} szkół ({100 * st['dobre'] / max(1, len(rekordy)):.1f}%)")
    print(f"Bez wyniku w GUGiK („0”): {st['brak_wyniku']}; szkół, których nie ma w pliku: {brak_w_pliku}; "
          f"odrzuconych: {st['odrzucone']}; bez współrzędnych razem: {st['bez_wsp']}")
    for rspo, powod in sorted(odrz):
        print(f"  odrzucone {rspo}: {powod}")
    for z in zle[:20]:
        print(f"  niezrozumiałe: {z[:80]}")
    print(f"Zapisano {a.wyjscie}. Teraz: python3 build.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
