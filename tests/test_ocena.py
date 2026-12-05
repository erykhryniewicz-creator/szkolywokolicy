"""Testy oceny, rankingu i staninów: python3 -m unittest discover -s tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import dane as D  # noqa: E402
import ocena as O  # noqa: E402

LATA = [2024, 2025, 2026]
KRAJ = {2024: {"pol": 66.0, "mat": 52.0, "ang": 69.0}, 2025: {"pol": 64.0, "mat": 50.0, "ang": 70.0},
        2026: {"pol": 65.0, "mat": 55.0, "ang": 73.0}}


def szk(rspo, nazwa="Szkoła Podstawowa", wyn=None, **kw):
    s = {"rspo": rspo, "nazwa": nazwa, "spec": False, "dorosli": False}
    s.update(kw)
    s["oc"] = O.oblicz(s, wyn, KRAJ, LATA)
    return s


def rowno(n, d, lata=LATA, ang=True):
    """Wyniki: każdy przedmiot d punktów nad średnią krajową, n zdających."""
    return {r: {p: (n, KRAJ[r][p] + d) for p in (("pol", "mat", "ang") if ang else ("pol", "mat"))} for r in lata}


class Ocena(unittest.TestCase):
    def test_lata_i_wagi(self):
        self.assertEqual(O.lata_oceny([2022, 2023, 2024, 2025, 2026]), [(2024, 1), (2025, 2), (2026, 3)])
        self.assertEqual(O.lata_oceny([2026]), [(2026, 3)])

    def test_korekta_malej_liczby(self):
        # 10 pkt nad średnią przy 10 zdających -> liczy się połowa (10 × 10 / 20)
        s = szk(1, wyn=rowno(10, 10.0))
        self.assertAlmostEqual(s["oc"]["W"], 5.0, places=6)
        # przy 90 zdających 90%
        s = szk(2, wyn=rowno(90, 10.0))
        self.assertAlmostEqual(s["oc"]["W"], 9.0, places=6)
        self.assertEqual(s["oc"]["n"], 270)
        self.assertFalse(s["oc"]["malo"])

    def test_wagi_lat(self):
        w = {2024: {p: (40, KRAJ[2024][p] + 10) for p in ("pol", "mat")},
             2025: {p: (40, KRAJ[2025][p]) for p in ("pol", "mat")},
             2026: {p: (40, KRAJ[2026][p] - 5) for p in ("pol", "mat")}}
        s = szk(3, wyn=w)
        # (1 × 8 + 2 × 0 + 3 × (−4)) / 6 = −0,666…  (10 × 40/50 = 8, −5 × 40/50 = −4)
        self.assertAlmostEqual(s["oc"]["W"], -4 / 6, places=5)

    def test_progi_i_oznaczenia(self):
        # przedmiot z 4 zdającymi się nie liczy; bez polskiego i matematyki rok odpada
        s = szk(4, wyn={2026: {"pol": (4, 80.0), "mat": (4, 80.0)}})
        self.assertIsNone(s["oc"]["W"])
        self.assertIn("Za mało zdających", s["oc"]["powod"])
        # 2 lata po 5 zdających = 10 -> ocena jest, ale z plakietką „mało zdających”
        s = szk(5, wyn=rowno(5, 3.0, lata=[2025, 2026]))
        self.assertIsNotNone(s["oc"]["W"])
        self.assertTrue(s["oc"]["malo"])
        # 1 rok, 9 zdających -> za mało łącznie
        s = szk(6, wyn=rowno(9, 3.0, lata=[2026]))
        self.assertIsNone(s["oc"]["W"])
        # 1 rok, 40 zdających -> ocena z jednego roku
        s = szk(7, wyn=rowno(40, 3.0, lata=[2026]))
        self.assertTrue(s["oc"]["jeden_rok"])

    def test_angielski_opcjonalny(self):
        a = szk(8, wyn=rowno(50, 4.0, ang=False))
        self.assertAlmostEqual(a["oc"]["W"], 4.0 * 50 / 60, places=6)

    def test_bez_oceny(self):
        self.assertIn("specjalna", szk(9, wyn=rowno(50, 5), spec=True)["oc"]["powod"])
        self.assertIn("dorosłych", szk(10, wyn=rowno(50, 5), dorosli=True)["oc"]["powod"])
        self.assertIn("Brak wyników", szk(11, wyn=None)["oc"]["powod"])

    def test_ocena_wzgledna(self):
        rs = [szk(i, f"Szkoła {i}", wyn=rowno(60, d)) for i, d in enumerate([-12, -3, 0, 4, 15], start=1)]
        rs.append(szk(99, "Specjalna", wyn=rowno(60, 30), spec=True))
        self.assertEqual(O.przelicz(rs), 5)
        t = [s["oc"]["t"] for s in rs]
        self.assertEqual(t[0], 10)            # najsłabsza = 1,0
        self.assertEqual(t[4], 100)           # najlepsza w Polsce = 10,0
        self.assertEqual(t[2], 55)            # w połowie stawki 5,5
        self.assertEqual(t[1], 33)            # 1 + 9 × 1/4 = 3,25 -> 3,3 (połówki w górę)
        self.assertIsNone(t[5])
        self.assertEqual(O.fmt(100), "10,0")

    def test_ranking_bez_remisow(self):
        a = szk(1, "Bajka", wyn=rowno(60, 5.0))
        b = szk(2, "Agatka", wyn=rowno(60, 5.0))
        c = szk(3, "Cypisek", wyn=rowno(80, 5.0 * 60 / 70 * 90 / 80))   # ten sam wskaźnik, więcej zdających
        d = szk(4, "Zuzia", wyn=rowno(60, 9.0))
        O.przelicz([a, b, c, d])
        rk = O.ranking([a, b, c, d])
        self.assertEqual([m for m, _ in rk], [1, 2, 3, 4])
        self.assertEqual([s["rspo"] for _, s in rk], [4, 3, 2, 1])     # wskaźnik, zdający, nazwa
        self.assertEqual(O.miejsca([a, b, c, d])[1], (4, 4))
        # ta sama ocena po zaokrągleniu, różne miejsca
        self.assertEqual(len({m for m, _ in rk}), 4)

    def test_pp(self):
        self.assertEqual(O.pp(4.24), "+4,2")
        self.assertEqual(O.pp(-3.0), "−3,0")
        self.assertEqual(O.pp(0.02), "0,0")


class Staniny(unittest.TestCase):
    def setUp(self):
        self.d = D.wczytaj(D.DATA / "przyklad.json")

    def test_przedzialy_cke(self):
        # matematyka 2025: stanin 5 = 45–50%, 6 = 51–57%; wynik szkoły zaokrąglony do całości
        self.assertEqual(self.d.stanin(2025, "mat", 50.4), 5)
        self.assertEqual(self.d.stanin(2025, "mat", 50.5), 6)
        self.assertEqual(self.d.stanin(2025, "mat", 97.0), 9)
        self.assertEqual(self.d.stanin(2025, "mat", 5.0), 1)
        self.assertEqual(self.d.stanin(2025, "pol", 62.0), 5)
        self.assertIsNone(self.d.stanin(2019, "pol", 62.0))

    def test_skale_ciagle(self):
        import json
        st = json.loads((D.DATA / "staniny.json").read_text(encoding="utf-8"))
        for rok, prz in st["lata"].items():
            for p, t in prz.items():
                pr = t["przedzialy"]
                self.assertEqual([x[0] for x in pr], list(range(1, 10)), (rok, p))
                for a, b in zip(pr, pr[1:]):
                    self.assertEqual(a[2] + 1, b[1], (rok, p))
                self.assertIn(t["zrodlo"], st["zrodla"])


if __name__ == "__main__":
    unittest.main()
