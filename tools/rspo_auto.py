#!/usr/bin/env python3
"""Automatyczna aktualizacja danych z RSPO (GitHub Actions, codziennie). Wspólny plik mapaprzedszkoli.pl i szkolywokolicy.pl.

1. Pobiera pełny eksport CSV wyszukiwarki rspo.gov.pl (ten sam plik, co przycisk „Pobierz plik CSV z wynikami”).
2. Wybiera działające placówki danego rodzaju i zapisuje je w formacie, który czyta repozytorium:
   - przedszkola: data/rspo.json i data/rspo_ext.json ({kolumny, wiersze}, jak dotąd),
   - szkoly: plik TSV dla scripts/przygotuj_dane.py (--rspo).
   Nigdy nie przenosimy danych osób: bez dyrektora, bez nazw/REGON/NIP organu prowadzącego, bez e-maili w darmowych skrzynkach.
3. Geokoduje w usłudze adresowej GUGiK (UUG) tylko placówki, których nie ma w data/geo.json, i zapisuje plik do
   tools/geo_import.py (format „id:lat,lon;…”, razem ze współrzędnymi już znanymi).
Użycie:
  python3 tools/rspo_auto.py przedszkola
  python3 tools/rspo_auto.py szkoly /tmp/rspo_szkoly.tsv
Na wyjściu (ostatnia linia): ścieżka pliku geokodowania dla tools/geo_import.py.
"""
import csv, io, json, math, re, sys, time, datetime, unicodedata, urllib.request, urllib.parse, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
UA = 'Mozilla/5.0 (aktualizacja danych RSPO; mapaprzedszkoli.pl, szkolywokolicy.pl)'
DARMOWE = ("gmail.com", "googlemail.com", "wp.pl", "o2.pl", "onet.pl", "onet.eu", "op.pl", "vp.pl", "interia.pl", "interia.eu",
           "interia.com", "poczta.fm", "tlen.pl", "yahoo.com", "yahoo.pl", "hotmail.com", "outlook.com", "outlook.pl", "live.com",
           "msn.com", "icloud.com", "me.com", "gazeta.pl", "buziaczek.pl", "autograf.pl", "go2.pl", "int.pl", "spoko.pl",
           "prokonto.pl", "aol.com", "protonmail.com", "proton.me", "poczta.pl", "amorki.pl", "konto.pl")  # jak scripts/dane.py
DZIS = datetime.date.today().isoformat()


def pobierz_csv():
    for proba in range(4):
        try:
            req = urllib.request.Request('https://rspo.gov.pl/api/Institution/Csv', data=b'{}', method='POST',
                                         headers={'Content-Type': 'application/json', 'Accept': '*/*', 'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=600) as r:
                b = r.read()
            t = b.decode('utf-8-sig', 'replace')
            rd = csv.reader(io.StringIO(t), delimiter=';', quotechar='"')
            H = [h.strip() for h in next(rd)]
            wiersze = [dict(zip(H, (czysc(v) for v in w))) for w in rd if len(w) >= len(H) - 2]
            if len(wiersze) < 40000:
                raise RuntimeError(f'za mało wierszy: {len(wiersze)}')
            return H, wiersze
        except Exception as e:
            print('RSPO:', e, file=sys.stderr)
            time.sleep(30 * (proba + 1))
    raise SystemExit('Nie udało się pobrać eksportu RSPO')


def czysc(v):
    v = (v or '').strip()
    m = re.fullmatch(r'="(.*)"', v)
    return m.group(1) if m else v


def email(v):
    dom = (v or '').rsplit('@', 1)[-1].lower()
    return '' if any(dom == d or dom.endswith('.' + d) for d in DARMOWE) or dom.startswith(('yahoo.', 'hotmail.')) else v


def dzialajace(W, typy):
    return [w for w in W if w.get('Typ') in typy and not w.get('Data likwidacji')]


# ------------------------------------------------------------------ przedszkola (format data/rspo.json)
KOL_P = ['Numer RSPO', 'Typ', 'Nazwa', 'Kod terytorialny gmina', 'Kod terytorialny miejscowość', 'Miejscowość', 'Ulica', 'Numer budynku',
         'Numer lokalu', 'Kod pocztowy', 'Telefon', 'E-mail', 'Strona www', 'Publiczność status', 'Specyfika placówki', 'Data założenia',
         'Typ organu prowadzącego', 'Miejsce w strukturze', 'RSPO podmiotu nadrzędnego', 'Liczba uczniów']
KOL_EXT = ['Numer RSPO', 'Rodzaj miejscowości', 'Data rozpoczęcia działalności', 'Tereny sportowe', 'Języki nauczane', 'Czy zatrudnia logopedę',
           'Czy zatrudnia psychologa', 'Czy zatrudnia pedagoga', 'Oddziały podstawowe wg specyfiki', 'Oddziały dodatkowe', 'Data likwidacji']
TYP_P = {'Przedszkole': 'P', 'Punkt przedszkolny': 'PP', 'Zespół wychowania przedszkolnego': 'Z'}


def przedszkola(W):
    P = dzialajace(W, TYP_P)
    if len(P) < 14000:
        raise SystemExit(f'Za mało przedszkoli ({len(P)}) – nie nadpisuję danych')
    stary = json.loads((DATA / 'rspo.json').read_text(encoding='utf-8'))
    if len(P) < 0.9 * len(stary['wiersze']):
        raise SystemExit(f'Spadek {len(stary["wiersze"])} -> {len(P)} – nie nadpisuję danych')
    wiersze = []
    for w in P:
        r = dict(w)
        r['Typ'] = TYP_P[w['Typ']]
        pub = (w.get('Publiczność status') or '').lower()
        r['Publiczność status'] = 'n' if pub.startswith('niepubl') else 'p' if pub.startswith('publ') else pub
        r['Specyfika placówki'] = '' if (w.get('Specyfika placówki') or '').lower() == 'brak specyfiki' else w.get('Specyfika placówki', '')
        r['Data założenia'] = (w.get('Data założenia') or '')[:4]
        r['Miejsce w strukturze'] = '' if (w.get('Miejsce w strukturze') or '').lower() == 'samodzielna' else w.get('Miejsce w strukturze', '')
        r['E-mail'] = email(w.get('E-mail'))
        wiersze.append([r.get(k, '') or '' for k in KOL_P])
    wiersze.sort(key=lambda x: int(re.sub(r'\D', '', x[0]) or 0))
    (DATA / 'rspo.json').write_text(json.dumps({'stan': DZIS, 'zrodlo': 'https://rspo.gov.pl/', 'kolumny': KOL_P, 'wiersze': wiersze},
                                               ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    ext = [[w.get(k, '') or '' for k in KOL_EXT] for w in P]
    ext.sort(key=lambda x: int(re.sub(r'\D', '', x[0]) or 0))
    (DATA / 'rspo_ext.json').write_text(json.dumps({'kolumny': KOL_EXT, 'wiersze': ext}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'przedszkola: {len(wiersze)} (było {len(stary["wiersze"])})')
    return P


# ------------------------------------------------------------------ szkoły (TSV dla przygotuj_dane.py)
KOL_S = ['Numer RSPO', 'Typ', 'Nazwa', 'Kod terytorialny gmina', 'Kod terytorialny miejscowość', 'Województwo', 'Powiat', 'Gmina', 'Miejscowość',
         'Rodzaj miejscowości', 'Ulica', 'Numer budynku', 'Numer lokalu', 'Kod pocztowy', 'Poczta', 'Telefon', 'E-mail', 'Strona www',
         'Publiczność status', 'Kategoria uczniów', 'Specyfika placówki', 'Data założenia', 'Data rozpoczęcia działalności', 'Data likwidacji',
         'Typ organu prowadzącego', 'Miejsce w strukturze', 'RSPO podmiotu nadrzędnego', 'Typ podmiotu nadrzędnego', 'Liczba uczniów',
         'Oddziały podstawowe wg specyfiki', 'Języki nauczane']


def szkoly(W, wyjscie):
    S = dzialajace(W, {'Szkoła podstawowa'})
    if len(S) < 13000:
        raise SystemExit(f'Za mało szkół ({len(S)}) – nie nadpisuję danych')
    with open(wyjscie, 'w', encoding='utf-8', newline='') as f:
        f.write(f'#zrodlo\tRSPO (rspo.gov.pl), eksport CSV wyszukiwarki, typ: Szkoła podstawowa, placówki działające; pobrane {DZIS}\n')
        f.write('#usuniete\tprzy pobraniu: imię i nazwisko dyrektora, nazwa/REGON/NIP organu prowadzącego, nazwa podmiotu nadrzędnego, REGON/NIP szkoły, e-maile filtruje przygotuj_dane.py\n')
        f.write('\t'.join(KOL_S) + '\n')
        for w in S:
            r = dict(w)
            f.write('\t'.join((r.get(k, '') or '').replace('\t', ' ').replace('\n', ' ') for k in KOL_S) + '\n')
    print(f'szkoły podstawowe: {len(S)}')
    return S


# ------------------------------------------------------------------ geokodowanie (UUG GUGiK, układ PUWG 1992 -> WGS84)
def puwg92_do_wgs84(x, y):
    """x = E (easting), y = N (northing) w EPSG:2180 -> (lat, lon)."""
    a, f = 6378137.0, 1 / 298.257222101
    e2 = f * (2 - f)
    k0, lon0, FE, FN = 0.9993, math.radians(19.0), 500000.0, -5300000.0
    ep2 = e2 / (1 - e2)
    M = (y - FN) / k0
    mu = M / (a * (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256))
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    phi1 = mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu) + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu) \
        + (151 * e1 ** 3 / 96) * math.sin(6 * mu) + (1097 * e1 ** 4 / 512) * math.sin(8 * mu)
    C1 = ep2 * math.cos(phi1) ** 2
    T1 = math.tan(phi1) ** 2
    N1 = a / math.sqrt(1 - e2 * math.sin(phi1) ** 2)
    R1 = a * (1 - e2) / (1 - e2 * math.sin(phi1) ** 2) ** 1.5
    D = (x - FE) / (N1 * k0)
    lat = phi1 - (N1 * math.tan(phi1) / R1) * (D ** 2 / 2 - (5 + 3 * T1 + 10 * C1 - 4 * C1 ** 2 - 9 * ep2) * D ** 4 / 24
                                              + (61 + 90 * T1 + 298 * C1 + 45 * T1 ** 2 - 252 * ep2 - 3 * C1 ** 2) * D ** 6 / 720)
    lon = lon0 + (D - (1 + 2 * T1 + C1) * D ** 3 / 6 + (5 - 2 * C1 + 28 * T1 - 3 * C1 ** 2 + 8 * ep2 + 24 * T1 ** 2) * D ** 5 / 120) / math.cos(phi1)
    return math.degrees(lat), math.degrees(lon)


def w_polsce(lat, lon):
    return 48.9 < lat < 55.0 and 14.0 < lon < 24.3


def fold(s):
    s = unicodedata.normalize('NFKD', (s or '').replace('ł', 'l').replace('Ł', 'L')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()


def numer(nr):
    return re.sub(r'\s+', '', re.split(r'\s*(?:/|\\|\bm\.|\blok\.?)\s*', (nr or '').strip(), flags=re.I)[0]).upper()


def bez_przedrostka(ul, wszystkie=False):
    wz = r'^\s*(ul\.?|ulica|al\.?|aleja|aleje|pl\.?|plac|os\.?|osiedle|skwer|rondo)\s+' if wszystkie else r'^\s*(ul\.?|ulica)\s+'
    return re.sub(wz, '', ul or '', flags=re.I).strip()


def uug(adres):
    u = 'https://services.gugik.gov.pl/uug/?' + urllib.parse.urlencode({'request': 'GetAddress', 'address': adres})
    for proba in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=20) as r:
                j = json.loads(r.read().decode('utf-8', 'replace'))
            res = j.get('results') or {}
            res = res if isinstance(res, list) else list(res.values())
            out = []
            for x in res:
                m = re.search(r'POINT\s*\(\s*(-?[\d.]+)\s+(-?[\d.]+)\s*\)', str(x.get('geometry_wkt') or ''), re.I)
                try:
                    a, b = (float(m.group(1)), float(m.group(2))) if m else (float(x.get('x')), float(x.get('y')))
                except (TypeError, ValueError):
                    continue
                p = puwg92_do_wgs84(a, b)
                if not w_polsce(*p):
                    p = puwg92_do_wgs84(b, a)
                    if not w_polsce(*p):
                        continue
                out.append({'lat': round(p[0], 5), 'lon': round(p[1], 5), 'miasto': str(x.get('city') or ''), 'ulica': str(x.get('street') or ''),
                            'nr': str(x.get('number') or ''), 'kod': str(x.get('code') or ''), 'teryt': re.sub(r'\D', '', str(x.get('teryt') or '')),
                            'acc': float(x.get('accuracy') or 0) if str(x.get('accuracy') or '').replace('.', '', 1).isdigit() else 0})
            return out
        except Exception:
            time.sleep(2 + 3 * proba)
    return None


def wybierz(lista, p):
    nr, m, kod, g6 = numer(p['nr']), fold(p['m']), p['kod'], (p['t7'] or '')[:6]
    nr_bez = re.sub(r'^(\d+)[A-Z]+$', r'\1', nr)
    ok = [w for w in lista if not (g6 and w['teryt'] and w['teryt'][:6] != g6) and w['nr'] and numer(w['nr']) in (nr, nr_bez)
          and (not w['miasto'] or fold(w['miasto']) == m or fold(w['miasto']).startswith(m) or m.startswith(fold(w['miasto'])))]
    if p['ul'] and len(ok) > 1:
        u = fold(bez_przedrostka(p['ul'], True))
        zu = [w for w in ok if fold(w['ulica']) and u and (fold(w['ulica']) in u or u in fold(w['ulica']))]
        ok = zu or ok
    if len(ok) > 1 and kod:
        ok = [w for w in ok if w['kod'] == kod] or ok
    if not ok:
        return None
    ok.sort(key=lambda w: -w['acc'])
    a = ok[0]
    for w in ok[1:]:
        if w['acc'] == a['acc'] and math.hypot((w['lat'] - a['lat']) * 111, (w['lon'] - a['lon']) * 68) > 0.3:
            return None
    return a


def kandydaci(p):
    nr, m = numer(p['nr']), (p['m'] or '').strip()
    if not m or not nr:
        return []
    c = []
    if p['ul']:
        u1, u2 = bez_przedrostka(p['ul']), bez_przedrostka(p['ul'], True)
        c.append(f'{m}, {u1} {nr}')
        if u2 != u1:
            c.append(f'{m}, {u2} {nr}')
        elif re.search(r'^\d.*[A-Z]$', nr):
            c.append(f'{m}, {u1} {re.sub(r"[A-Z]+$", "", nr)}')
    else:
        c += [f'{m} {nr}', f'{m}, {nr}']
    return list(dict.fromkeys(re.sub(r'\s+', ' ', x) for x in c))[:2]


def geokoduj(P, limit=1500):
    geo_p = DATA / 'geo.json'
    stare = json.loads(geo_p.read_text(encoding='utf-8'))['wsp'] if geo_p.exists() else {}
    pam_p = DATA / 'geo_brak.json'  # adresy, których UUG nie znalazł (nie pytamy codziennie od nowa)
    brak_pam = json.loads(pam_p.read_text(encoding='utf-8')) if pam_p.exists() else {}
    rek = []
    for w in P:
        rid = re.sub(r'\D', '', w.get('Numer RSPO', ''))
        if not rid or rid in stare:
            continue
        p = {'id': rid, 'm': w.get('Miejscowość', ''), 'ul': w.get('Ulica', ''), 'nr': w.get('Numer budynku', ''), 'kod': w.get('Kod pocztowy', ''),
             'kod_t': w.get('Kod terytorialny gmina', ''), 't7': re.sub(r'\D', '', w.get('Kod terytorialny gmina', ''))}
        klucz = '|'.join([fold(p['m']), fold(p['ul']), numer(p['nr'])])
        if brak_pam.get(rid) == klucz:
            continue
        p['klucz'] = klucz
        rek.append(p)
    rek = rek[:limit]
    nowe, lock = {}, threading.Lock()

    def jeden(p):
        for adr in kandydaci(p):
            lista = uug(adr)
            if lista is None:
                return
            hit = wybierz(lista, p)
            if hit:
                with lock:
                    nowe[p['id']] = (hit['lat'], hit['lon'])
                return
            time.sleep(0.2)
        with lock:
            brak_pam[p['id']] = p['klucz']
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(jeden, rek))
    pam_p.write_text(json.dumps(brak_pam, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    wsz = {**{k: tuple(v) for k, v in stare.items()}, **nowe}
    plik = Path('/tmp/geo_wynik.txt')
    plik.write_text(';'.join(f'{k}:{v[0]},{v[1]}' for k, v in wsz.items()), encoding='utf-8')
    print(f'geokodowanie: do sprawdzenia {len(rek)}, znalezione {len(nowe)}, znane wcześniej {len(stare)}')
    return plik


def main():
    tryb = sys.argv[1]
    _, W = pobierz_csv()
    if tryb == 'przedszkola':
        P = przedszkola(W)
    elif tryb == 'szkoly':
        P = szkoly(W, sys.argv[2])
    else:
        raise SystemExit('tryb: przedszkola | szkoly')
    print(geokoduj(P))


if __name__ == '__main__':
    main()
