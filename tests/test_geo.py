"""Testy współrzędnych szkół z geokodowania GUGiK (scripts/geo.py, tools/geo_import.py) i stron z mapą:
python3 -m unittest discover -s tests   (wzór: mapaprzedszkoli.pl, tests/test_geo.py)"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tools"))
import dane as D  # noqa: E402
import geo as G  # noqa: E402
import mapka as MK  # noqa: E402

PRZYKLAD = ROOT / "data" / "przyklad.json"


class Parser(unittest.TestCase):
    def test_format(self):
        p, zle = G.parsuj("123:52.081234,21.024567;456:0;\n789:49.5,20.1; zle;12:52,21x")
        self.assertEqual(p, {123: (52.08123, 21.02457), 456: None, 789: (49.5, 20.1)})
        self.assertEqual(zle, ["zle", "12:52,21x"])
        self.assertEqual(G.parsuj("")[0], {})


class Walidacja(unittest.TestCase):
    REK = {1: "1418043", 2: "1418043", 3: "1418043", 4: "1418043", 5: "1418043", 6: "2262011", 7: "1418043", 8: "1418043"}

    def test_zakres_wojewodztwo_gmina_i_nieznane(self):
        pts = {1: (52.081, 21.024), 2: (52.085, 21.03), 3: (52.07, 21.01), 4: (52.09, 21.05),
               5: (52.86, 21.02),           # mazowieckie, ale 87 km od reszty gminy Piaseczno
               6: (52.2, 21.0),             # Gdynia (pomorskie) w Warszawie: poza województwem
               7: (60.0, 21.0),             # poza Polską
               8: None,                     # brak wyniku
               99: (52.0, 21.0)}            # numeru nie ma w danych
        dobre, odrz, st = G.waliduj(pts, self.REK)
        self.assertEqual(sorted(dobre), [1, 2, 3, 4])
        powody = dict(odrz)
        self.assertIn("od środka", powody[5])
        self.assertIn("poza województwem 22", powody[6])
        self.assertIn("poza Polską", powody[7])
        self.assertIn("nie ma w danych", powody[99])
        self.assertEqual(st["brak_wyniku"], 1)
        self.assertEqual(st["bez_wsp"], 4)   # 5, 6, 7, 8

    def test_zapis_odczyt_i_dolaczenie(self):
        with tempfile.TemporaryDirectory() as d:
            plik = Path(d) / "geo.json"
            G.zapisz({1: [52.081, 21.024], 2: [52.085, 21.03]}, "2026-12-06", plik)
            obj = json.loads(plik.read_text(encoding="utf-8"))
            self.assertEqual(set(obj), {"_opis", "zrodlo", "stan", "wsp"})
            self.assertEqual(obj["zrodlo"], "GUGiK UUG (usługa geokodowania adresów), geokodowanie 2026-12-06")
            geo = G.wczytaj(plik)
            recs = [{"rspo": 1, "lat": None, "lon": None}, {"rspo": 2, "lat": 50.0, "lon": 20.0}, {"rspo": 3, "lat": None, "lon": None}]
            st = G.dolacz(recs, geo)
            self.assertEqual((recs[0]["lat"], recs[0]["lon"]), (52.081, 21.024))
            self.assertEqual(recs[1]["lat"], 50.0)          # współrzędne z rejestru mają pierwszeństwo
            self.assertEqual((st["z_wsp"], st["bez_wsp"]), (1, 1))
        self.assertIsNone(G.wczytaj(Path("/nie/ma/geo.json")))
        self.assertIsNone(G.dolacz([], None))

    def test_import_z_linii_polecen(self):
        import geo_import
        d = D.wczytaj(PRZYKLAD)
        s0, s1 = d.szkoly[0], d.szkoly[1]
        with tempfile.TemporaryDirectory() as k:
            wej, wyj = Path(k) / "wynik.txt", Path(k) / "geo.json"
            wej.write_text(f"{s0['rspo']}:{s0['lat']},{s0['lon']};{s1['rspo']}:0", encoding="utf-8")
            geo_import.main([str(wej), "--wyjscie", str(wyj), "--data", "2026-12-06", "--dane", str(PRZYKLAD)])
            obj = json.loads(wyj.read_text(encoding="utf-8"))
            self.assertEqual(list(obj["wsp"]), [str(s0["rspo"])])
            self.assertEqual(obj["stan"], "2026-12-06")


class Strony(unittest.TestCase):
    """Dane przykładowe mają współrzędne: strona szkoły z najbliższymi i mapą, gmina z mapą, prostokąty województw."""

    @classmethod
    def setUpClass(cls):
        import strony as S
        S.SP = "/s.svg"
        cls.m = S.Model(D.wczytaj(PRZYKLAD))

    def test_strona_szkoly(self):
        m = self.m
        s = next(s for s in m.d.szkoly if len(m.blisko(s, 3)) == 3)
        p = m.strona_szkoly(s)
        self.assertIn('id="nb-h">Najbliższe szkoły</h2>', p["content"])
        self.assertIn("data-omap", p["content"])
        self.assertIn("mapa.js", p["scripts"])
        self.assertIn(f"/porownaj/?id={s['rspo']},", p["content"])
        pkt = json.loads(p["content"].split("data-pkt='")[1].split("'")[0].replace("&amp;", "&").replace("&#39;", "'")
                         .replace("&lt;", "<").replace("&gt;", ">"))
        self.assertEqual(pkt[0][4] & 8, 8)                  # pierwsza pinezka: ta szkoła
        self.assertLessEqual(len(pkt), 26)
        self.assertTrue(all(p2[6] >= 0 for p2 in pkt[1:]))  # odległości

    def test_najblizsze_posortowane_i_kompletne(self):
        m = self.m
        s = next(s for s in m.d.szkoly if s["lat"] is not None)
        bl = m.blisko(s, 5)
        wszystkie = sorted((G.odleglosc_km(s["lat"], s["lon"], x["lat"], x["lon"]), x["rspo"]) for x in m.d.szkoly
                           if x["lat"] is not None and x["rspo"] != s["rspo"])
        self.assertEqual([x["rspo"] for x, _ in bl], [x for _, x in wszystkie[:5]])
        self.assertAlmostEqual(MK.odleglosc_km(s, bl[0][0]), bl[0][1])

    def test_gmina_i_dane_wojewodztwa(self):
        m = self.m
        t7 = max(m.by_g, key=lambda t: len(m.by_g[t]))
        p = m.strona_gminy(t7)
        self.assertIn("data-omap", p["content"])
        self.assertIn("mapa.js", p["scripts"])
        w = t7[:2]
        d = m.dane_woj(w)
        z = m.zasieg_wojewodztw()
        lat, lon = d["r"][0][15], d["r"][0][16]
        self.assertTrue(z[w][0] <= lat <= z[w][2] and z[w][1] <= lon <= z[w][3])

    def test_bez_wspolrzednych_bez_map(self):
        import strony as S
        d = D.wczytaj(PRZYKLAD)
        for s in d.szkoly:
            s["lat"] = s["lon"] = None
        m = S.Model(d)
        s = d.szkoly[0]
        p = m.strona_szkoly(s)
        self.assertNotIn("data-omap", p["content"])
        self.assertNotIn("nb-h", p["content"])
        self.assertEqual(m.zasieg_wojewodztw(), {})


if __name__ == "__main__":
    unittest.main()
