#!/usr/bin/env python3
"""Odbiór danych przeniesionych z przeglądarki (Claude in Chrome) w kawałkach.

W karcie przeglądarki dane (tekst) są kompresowane gzipem, kodowane base64 i dzielone na kawałki. Każdy kawałek strona
wyświetla jako „BEGIN<nazwa>-<i>|<base64>|END<hash>” w liniach po 100 znaków, a narzędzie read_page (albo
get_page_text) zapisuje wynik do pliku JSON.
Użycie:
  python3 tools/odbierz.py dodaj <plik.json>...        # wyciąga kawałek, sprawdza hash (ten sam co w przeglądarce), zapisuje do surowe/kawalki/
  python3 tools/odbierz.py sklej <nazwa> <n> <wyjście>  # skleja n kawałków, dekoduje i zapisuje tekst
"""
import base64
import gzip
import json
import re
import sys
from pathlib import Path

KAT = Path(__file__).resolve().parent.parent / "surowe" / "kawalki"


def h31(s):
    h = 0
    for ch in s:
        h = (h * 31 + ord(ch)) & 0xFFFFFFFF
    return h


def dodaj(pliki):
    KAT.mkdir(parents=True, exist_ok=True)
    for p in pliki:
        obj = json.loads(Path(p).read_text(encoding="utf-8"))
        txt = "\n".join(x.get("text", "") for x in obj) if isinstance(obj, list) else str(obj)
        # format read_page: każda linia „generic "<fragment>" [ref_N]”; inaczej (get_page_text) – czysty tekst
        frag = re.findall(r'^\s*(?:\[read_page\]\s*)?generic "(.*)" \[ref_\d+\]\s*$', txt, re.M)
        if frag:
            txt = "".join(f.replace('\\"', '"').replace("\\\\", "\\") for f in frag)
        else:
            txt = txt.split("---", 1)[-1]
        txt = re.sub(r"\s+", "", txt)
        ramki = list(re.finditer(r"BEGIN([A-Za-z0-9_]+)-(\d+)\|([A-Za-z0-9+/=]*)\|END(\d+)", txt))
        if not ramki:
            print(p, "BRAK RAMKI")
        for m in ramki:  # wynik browser_batch może zawierać kilka kawałków
            nazwa, i, body, h = m.group(1), int(m.group(2)), m.group(3), int(m.group(4))
            ok = h31(body) == h
            if ok:
                (KAT / f"{nazwa}-{i:03d}.b64").write_text(body)
            print(f"{nazwa}-{i}: {len(body)} znaków, hash {'OK' if ok else 'ZŁY'}")


def sklej(nazwa, n, wyj):
    czesci = []
    for i in range(int(n)):
        f = KAT / f"{nazwa}-{i:03d}.b64"
        if not f.exists():
            raise SystemExit(f"brak kawałka {f.name}")
        czesci.append(f.read_text())
    raw = gzip.decompress(base64.b64decode("".join(czesci)))
    Path(wyj).write_bytes(raw)
    print(f"{wyj}: {len(raw)} bajtów")


if __name__ == "__main__":
    if sys.argv[1] == "dodaj":
        dodaj(sys.argv[2:])
    else:
        sklej(*sys.argv[2:5])
