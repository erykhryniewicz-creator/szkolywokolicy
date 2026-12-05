#!/usr/bin/env python3
"""Przygotowanie prawdziwych danych do repozytorium: surowe pliki -> data/szkoly.json.gz.

Użycie (pliki od Eryka w surowe/, katalog jest w .gitignore):
  python3 scripts/przygotuj_dane.py \
      --rspo surowe/rspo_szkoly_podstawowe.csv [--rspo surowe/rspo_licea.csv] --stan-rspo 2026-12-05 \
      --wyniki surowe/e8_2026.csv:2026 --wyniki surowe/e8_2025.csv:2025 --wyniki surowe/e8_2024_mat.csv:2024:mat \
      --stan-wynikow 2026-12-05 --zrodlo-wyniki "Mapa wyników egzaminów CIE (mapa.wyniki.edu.pl), eksport CSV"

RSPO: CSV z wyszukiwarki rspo.gov.pl (średnik, cudzysłowy, BOM) albo JSON {kolumny, wiersze} jak w mapaprzedszkoli.pl.
Wyniki: CSV albo XLSX. Kolumny rozpoznajemy po nazwach (wyniki_z_csv): numer RSPO albo kod TERYT jednostki, liczba
zdających, średni wynik, opcjonalnie przedmiot i rok; brakujące rok i przedmiot podaje się po dwukropku przy pliku.
Układ szeroki (kolumny „język polski – średni wynik”, „matematyka – liczba zdających”…) też działa.
Na koniec statystyki: ile szkół, ile z wynikami, ile wyników bez szkoły w RSPO (np. zlikwidowane).
Nigdy nie przenosimy danych osób: adapter czyta tylko pola z listy w scripts/rejestr.py (POLA).
"""
import argparse
import csv
import gzip
import io
import json
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dane as D  # noqa: E402
import rejestr as R  # noqa: E402


# ----------------------------------------------------------------- odczyt plików

def czytaj_csv(f):
    """Plik CSV (ścieżka albo obiekt tekstowy) -> lista słowników. Separator wykrywany (; , tab)."""
    txt = f.read() if hasattr(f, "read") else Path(f).read_bytes().decode("utf-8-sig", errors="replace")
    txt = txt.lstrip("﻿")
    # wiersze komentarza na początku pliku (np. „#zrodlo …” w plikach z przeglądarki) pomijamy
    while txt.startswith("#"):
        txt = txt.split("\n", 1)[1] if "\n" in txt else ""
    prob = txt[:5000]
    sep = max([";", ",", "\t"], key=prob.count)
    # TSV bez cudzysłowów (nazwy szkół mają w sobie znaki "), CSV z RSPO – z cudzysłowami
    r = csv.reader(io.StringIO(txt), delimiter=sep, quoting=csv.QUOTE_NONE if sep == "\t" else csv.QUOTE_MINIMAL)
    rows = [x for x in r if any(c.strip() for c in x)]
    if not rows:
        return []
    head = [h.strip() for h in rows[0]]
    return [dict(zip(head, [_komorka(c) for c in x])) for x in rows[1:]]


def _komorka(c):
    """Wartość komórki bez formuł Excela z eksportu RSPO (="1465058" -> 1465058)."""
    c = c.strip()
    m = re.fullmatch(r'="(.*)"', c)
    return m.group(1).strip() if m else c


def czytaj_xlsx(path):
    """Pierwszy arkusz XLSX -> lista słowników (biblioteka standardowa: zip + XML). Nagłówek: pierwszy wiersz z ≥ 3 komórkami."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as z:
        wsp = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
                wsp.append("".join(t.text or "" for t in si.iter("{%s}t" % ns["m"])))
        arkusz = sorted(n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n))[0]
        root = ET.fromstring(z.read(arkusz))
    wiersze = []
    for row in root.iter("{%s}row" % ns["m"]):
        komorki = {}
        for c in row.findall("m:c", ns):
            ref = re.match(r"([A-Z]+)", c.get("r", "")).group(1)
            kol = 0
            for ch in ref:
                kol = kol * 26 + ord(ch) - 64
            v = c.find("m:v", ns)
            if c.get("t") == "s" and v is not None:
                val = wsp[int(v.text)]
            elif c.get("t") == "inlineStr":
                val = "".join(t.text or "" for t in c.iter("{%s}t" % ns["m"]))
            else:
                val = v.text if v is not None else ""
            komorki[kol] = (val or "").strip()
        if komorki:
            wiersze.append([komorki.get(i, "") for i in range(1, max(komorki) + 1)])
    start = next(i for i, w in enumerate(wiersze) if sum(1 for c in w if c) >= 3)
    head = wiersze[start]
    return [dict(zip(head, w)) for w in wiersze[start + 1:] if any(w)]


def czytaj(path):
    p = Path(path)
    if p.suffix.lower() == ".xlsx":
        return czytaj_xlsx(p)
    if p.suffix.lower() in (".json", ".gz"):
        raw = gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes()
        obj = json.loads(raw.decode("utf-8"))
        if isinstance(obj, dict) and isinstance(obj.get("kolumny"), list):
            return [dict(zip(obj["kolumny"], w)) for w in obj["wiersze"]]
        return obj if isinstance(obj, list) else next(v for v in obj.values() if isinstance(v, list))
    return czytaj_csv(p)


# ----------------------------------------------------------------- wyniki

def _rodzaj(h):
    """Nagłówek kolumny -> "rspo", "teryt", "n", "sr", "przedmiot", "rok", "nazwa" albo None."""
    f = R.fold(h)
    if "rspo" in f:
        return "rspo"
    if f in ("teryt", "kod teryt", "kod terytorialny", "kod jednostki") or f.startswith("teryt"):
        return "teryt"
    if f in ("count", "n") or ("liczba" in f and ("zdaj" in f or "uczn" in f or "pisz" in f)) or "zdajacych" in f:
        return "n"
    if f in ("avgvalue", "avg", "srednia") or "sredni" in f or "srednia" in f or f.startswith("wynik"):
        return "sr"
    if f.startswith("przedmiot"):
        return "przedmiot"
    if f in ("rok", "rok egzaminu", "sesja"):
        return "rok"
    if f in ("areaname", "nazwa", "nazwa szkoly", "jednostka"):
        return "nazwa"
    return None


def klucz_jednostki(teryt, nazwa=""):
    d = re.sub(r"\D", "", str(teryt or ""))
    if R.fold(nazwa) in ("polska", "kraj") or d in ("0", "00"):
        return "kraj"
    if len(d) == 1:
        d = "0" + d
    if len(d) == 2:
        return "w" + d
    if len(d) == 3:
        d = "0" + d
    if len(d) == 4:
        return "p" + d
    if len(d) == 6:
        return "g" + d + "?"   # gmina bez cyfry rodzaju: rozstrzygamy później (dopasuj_gminy)
    if len(d) == 7:
        return "g" + d
    return None


def wyniki_z_csv(rows, rok=None, przedmiot=None):
    """-> (wyniki szkół {rspo: {rok: {p: [n, %]}}}, wyniki jednostek {klucz: {rok: {p: [n, %]}}}, statystyki)."""
    st = Counter()
    if not rows:
        return {}, {}, st
    head = list(rows[0].keys())
    rodz = {h: _rodzaj(h) for h in head}
    # układ szeroki: kolumny n/sr z nazwą przedmiotu w nagłówku
    szer = {}
    for h, r in rodz.items():
        if r in ("n", "sr"):
            p = None
            for cz in re.split(r"[–\-_|/()]", h):
                p = D.przedmiot_kod(cz.strip()) or p
            if p:
                szer.setdefault(p, {})[r] = h
    kol = {r: h for h, r in rodz.items() if r}
    wyn, jedn = {}, {}
    for row in rows:
        st["wiersze"] += 1
        r_rok = rok or (int(re.sub(r"\D", "", row[kol["rok"]])[:4]) if "rok" in kol and re.search(r"\d{4}", row[kol["rok"]]) else None)
        if not r_rok:
            st["bez_roku"] += 1
            continue
        pary = []
        if szer and not przedmiot and "przedmiot" not in kol:
            for p, hh in szer.items():
                if "sr" in hh:
                    pary.append((p, row.get(hh.get("n", ""), ""), row.get(hh["sr"], "")))
        else:
            p = przedmiot or (D.przedmiot_kod(row.get(kol.get("przedmiot", ""), "")) if "przedmiot" in kol else None)
            if not p:
                st["bez_przedmiotu"] += 1
                continue
            pary.append((p, row.get(kol.get("n", ""), ""), row.get(kol.get("sr", ""), "")))
        if "rspo" in kol:
            cel = wyn.setdefault(re.sub(r"\D", "", row[kol["rspo"]]) or "?", {})
        elif "teryt" in kol:
            k = klucz_jednostki(row[kol["teryt"]], row.get(kol.get("nazwa", ""), ""))
            if not k:
                st["bez_klucza"] += 1
                continue
            cel = jedn.setdefault(k, {})
        else:
            raise SystemExit(f"Nie rozpoznaję kolumny RSPO ani TERYT w nagłówku: {head}")
        for p, n, sr in pary:
            sr = D.wynik_proc(sr)
            n = D.liczba_int(n)
            if sr is None or n is None:
                st["puste"] += 1
                continue
            cel.setdefault(str(r_rok), {})[p] = [n, sr]
    wyn.pop("?", None)
    return wyn, jedn, st


def wyniki_z_e8(path):
    """Plik TSV z przeglądarki (tools/odbierz.py) z danymi z plików XLSX Mapy wyników egzaminów CIE:
    S <rok> <rspo> <teryt gminy> <rodzaj M/D/X> <publiczna> <p:n,średni,mediana>...  – wyniki szkół,
    J <rok> <poziom gminy/powiaty/wojewodztwa> <teryt> <p> <n> <średni>             – wyniki jednostek.
    Gminy miejsko-wiejskie są w pliku CIE rozbite na miasto (…4) i obszar wiejski (…5): łączymy je w gminę (…3) średnią
    ważoną liczbą zdających, tylko gdy obie części mają opublikowany wynik. Kraj: średnia ważona z województw.
    -> (wyniki szkół, mediany szkół, jednostki, statystyki)"""
    st = Counter()
    wyn, med, jedn = {}, {}, {}
    czesci = {}   # g<t6>3 -> rok -> p -> lista (n, sr)
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        f = line.split("\t")
        if f[0] == "S":
            rok = f[1]
            try:
                rspo = str(int(float(f[2])))   # w części plików CIE numer RSPO jest liczbą zmiennoprzecinkową („10000.0”)
            except ValueError:
                st["szkoly_bez_rspo"] += 1
                continue
            st["szkoly_wiersze"] += 1
            for pole in f[6:]:
                p, _, v = pole.partition(":")
                if p not in D.PRZEDMIOTY:
                    continue
                vals = (v.split(",") + ["", "", ""])[:3]
                n, sr = D.liczba_int(vals[0]), D.wynik_proc(vals[1])
                if n is None:
                    continue
                if sr is None:
                    st["szkoly_ponizej_5"] += 1
                    continue
                wyn.setdefault(rspo, {}).setdefault(rok, {})[p] = [n, sr]
                m = D.wynik_proc(vals[2])
                if m is not None:
                    med.setdefault(rspo, {}).setdefault(rok, {})[p] = m
        elif f[0] == "J":
            rok, poziom, teryt, p = f[1], f[2], f[3], f[4]
            n, sr = D.liczba_int(f[5]), D.wynik_proc(f[6] if len(f) > 6 else "")
            if p not in D.PRZEDMIOTY or n is None:
                continue
            if poziom == "wojewodztwa":
                k = "w" + teryt.zfill(2)
            elif poziom == "powiaty":
                k = "p" + teryt.zfill(4)
            elif poziom == "gminy" and len(teryt) == 7 and teryt[6] in "45":
                czesci.setdefault("g" + teryt[:6] + "3", {}).setdefault(rok, {}).setdefault(p, []).append((n, sr))
                continue
            elif poziom == "gminy" and len(teryt) == 7:
                k = "g" + teryt
            else:
                st["jednostki_nieznane"] += 1
                continue
            if sr is None:
                st["jednostki_bez_wyniku"] += 1
                continue
            jedn.setdefault(k, {}).setdefault(rok, {})[p] = [n, sr]
    for k, lata in czesci.items():
        for rok, prz in lata.items():
            for p, cz in prz.items():
                if any(sr is None for _, sr in cz):
                    st["gminy_mw_niepelne"] += 1
                    continue
                n = sum(x for x, _ in cz)
                if n:
                    jedn.setdefault(k, {}).setdefault(rok, {})[p] = [n, round(sum(x * sr for x, sr in cz) / n, 2)]
                    st["gminy_mw_polaczone"] += 1
    kraj = {}
    for k, lata in jedn.items():
        if k.startswith("w"):
            for rok, prz in lata.items():
                for p, (n, sr) in prz.items():
                    a = kraj.setdefault(rok, {}).setdefault(p, [0, 0.0])
                    a[0] += n
                    a[1] += n * sr
    jedn["kraj"] = {rok: {p: [n, round(t / n, 2)] for p, (n, t) in prz.items() if n} for rok, prz in kraj.items()}
    return wyn, med, jedn, st


def dopasuj_gminy(jedn, gm):
    """Klucze „g123456?” (6 cyfr bez rodzaju gminy) -> TERYT7 z PRG, gdy jednoznaczny."""
    out = {}
    for k, v in jedn.items():
        if k.endswith("?"):
            c = gm.by6.get(k[1:7], [])
            if len(c) != 1:
                continue
            k = "g" + c[0]
        out[k] = v
    return out


# ----------------------------------------------------------------- główne

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rspo", action="append", required=True, help="CSV/JSON z RSPO (można kilka razy)")
    ap.add_argument("--wyniki", action="append", default=[], help="plik[:rok[:przedmiot]] (można kilka razy)")
    ap.add_argument("--e8", action="append", default=[], help="TSV z przeglądarki (wiersze S/J, patrz wyniki_z_e8)")
    ap.add_argument("--stan-rspo", required=True)
    ap.add_argument("--stan-wynikow", required=True)
    ap.add_argument("--zrodlo-rspo", default="Rejestr Szkół i Placówek Oświatowych (rspo.gov.pl), wyszukiwarka, eksport CSV")
    ap.add_argument("--zrodlo-wyniki", required=True)
    ap.add_argument("--wyjscie", default=str(D.DATA / "szkoly.json.gz"))
    a = ap.parse_args()
    gm = R.Gminy()
    st = {}
    szkoly, seen = [], set()
    for plik in a.rspo:
        for raw in czytaj(plik):
            s = D.normalizuj_szkole(raw, gm, st)
            if s and s["rspo"] not in seen:
                seen.add(s["rspo"])
                szkoly.append(s)
    wyniki, jedn = {}, {}
    for arg in a.wyniki:
        czesci = arg.split(":")
        rok = int(czesci[1]) if len(czesci) > 1 and czesci[1] else None
        prz = czesci[2] if len(czesci) > 2 else None
        w, j, s_st = wyniki_z_csv(czytaj(czesci[0]), rok, prz)
        print(f"{czesci[0]}: {dict(s_st)}; szkół {len(w)}, jednostek {len(j)}")
        for rspo, lata in w.items():
            for r, prz_ in lata.items():
                wyniki.setdefault(rspo, {}).setdefault(r, {}).update(prz_)
        for k, lata in dopasuj_gminy(j, gm).items():
            for r, prz_ in lata.items():
                jedn.setdefault(k, {}).setdefault(r, {}).update(prz_)
    mediany = {}
    for plik in a.e8:
        w, md, j, s_st = wyniki_z_e8(plik)
        print(f"{plik}: {dict(s_st)}; szkół {len(w)}, jednostek {len(j)}")
        for rspo, lata in w.items():
            for r, prz_ in lata.items():
                wyniki.setdefault(rspo, {}).setdefault(r, {}).update(prz_)
        for rspo, lata in md.items():
            for r, prz_ in lata.items():
                mediany.setdefault(rspo, {}).setdefault(r, {}).update(prz_)
        for k, lata in j.items():
            if k.startswith("g") and k[1:] not in gm.g:
                # gmina zmieniła rodzaj (np. wieś dostała prawa miejskie: …2 -> …3) – ten sam obszar, nowy kod w PRG
                c = gm.by6.get(k[1:7], [])
                if len(c) != 1:
                    print(f"  gmina spoza PRG pominięta: {k}")
                    continue
                k = "g" + c[0]
                if any(r in jedn.get(k, {}) for r in lata):
                    print(f"  gmina {k}: już ma wynik z nowym kodem, stary pominięty")
                    lata = {r: v for r, v in lata.items() if r not in jedn.get(k, {})}
            for r, prz_ in lata.items():
                jedn.setdefault(k, {}).setdefault(r, {}).update(prz_)
    ids = {str(s["rspo"]) for s in szkoly}
    mediany = {k: v for k, v in mediany.items() if k in ids}
    bez_szkoly = sorted(set(wyniki) - ids)
    wyniki = {k: v for k, v in wyniki.items() if k in ids}
    out = {"format": D.FORMAT, "przyklad": False, "stan_rspo": a.stan_rspo, "stan_wynikow": a.stan_wynikow,
           "zrodla": {"rspo": a.zrodlo_rspo, "wyniki": a.zrodlo_wyniki}, "szkoly": szkoly, "wyniki": wyniki, "mediany": mediany, "jednostki": jedn,
           "uwagi": {"kraj": "średnia ważona liczbą zdających z wyników województw (pliki CIE nie mają wiersza dla Polski)",
                     "gminy_miejsko_wiejskie": "średnia ważona z części miejskiej i wiejskiej z plików CIE"}}
    raw = json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    Path(a.wyjscie).write_bytes(gzip.compress(raw, 9, mtime=0))
    typy = Counter(s["typ"] for s in szkoly)
    print(json.dumps(st, ensure_ascii=False, indent=1))
    print(f"Szkoły: {len(szkoly)} {dict(typy)}; publiczne {sum(s['pub'] for s in szkoly)}; specjalne {sum(s['spec'] for s in szkoly)}; "
          f"dla dorosłych {sum(s['dorosli'] for s in szkoly)}; ze współrzędnymi {sum(s['lat'] is not None for s in szkoly)}")
    print(f"Z wynikami: {len(wyniki)}; wyniki bez szkoły w RSPO (pominięte): {len(bez_szkoly)} {bez_szkoly[:10]}")
    print(f"Jednostki z wynikami: {Counter(k[0] if k != 'kraj' else 'kraj' for k in jedn)}; kraj: {'kraj' in jedn}")
    print(f"Zapisano {a.wyjscie} ({len(raw) // 1024} KB przed kompresją)")


if __name__ == "__main__":
    main()
