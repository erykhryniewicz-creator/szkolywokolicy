#!/usr/bin/env python3
"""Czy dane naprawdę się zmieniły (pomija datę stanu)? Porównuje wskazane klucze plików JSON (.json albo .json.gz) z wersją w HEAD.
Użycie: python3 tools/czy_zmiany.py data/rspo.json:wiersze data/geo.json:wsp ...  -> wypisuje jest=1 albo jest=0"""
import gzip, json, subprocess, sys


def wczytaj(b, nazwa):
    if nazwa.endswith('.gz'):
        b = gzip.decompress(b)
    return json.loads(b.decode('utf-8'))


zmiana = False
for arg in sys.argv[1:]:
    plik, _, klucz = arg.partition(':')
    try:
        stare = subprocess.run(['git', 'show', 'HEAD:' + plik], capture_output=True, check=True).stdout
    except subprocess.CalledProcessError:
        zmiana = True
        continue
    a, b = wczytaj(stare, plik), wczytaj(open(plik, 'rb').read(), plik)
    if klucz:
        a, b = a.get(klucz), b.get(klucz)
    if a != b:
        print(f'zmiana: {arg}', file=sys.stderr)
        zmiana = True
print('jest=' + ('1' if zmiana else '0'))
