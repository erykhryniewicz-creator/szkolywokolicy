"""Testy adaptera danych i tekstów stron: python3 -m unittest discover -s tests"""
import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import dane as D  # noqa: E402
import przygotuj_dane as P  # noqa: E402
import rejestr as R  # noqa: E402
import strony as S  # noqa: E402

GM = R.Gminy()
WIERSZ = {"Numer RSPO": "12345", "Typ": "Szkoła podstawowa", "Nazwa": "SZKOŁA PODSTAWOWA NR 12 IM. JANA PAWŁA II",
          "Kod terytorialny gmina": "1465058", "Miejscowość": "Warszawa", "Ulica": "Puławska", "Numer budynku": "12",
          "Numer lokalu": "", "Kod pocztowy": "02-512", "Telefon": "22 123 45 67", "E-mail": "sekretariat@sp12.edu.pl",
          "Strona www": "www.sp12.edu.pl", "Publiczność status": "publiczna", "Specyfika placówki": "brak specyfiki",
          "Data założenia": "1965-09-01", "Typ organu prowadzącego": "Miasto na prawach powiatu", "Liczba uczniów": "512",
          "Kategoria uczniów": "Dzieci lub młodzież", "Imię i nazwisko dyrektora": "Jan Kowalski"}


class Adapter(unittest.TestCase):
    def test_szkola(self):
        st = {}
        s = D.normalizuj_szkole(dict(WIERSZ), GM, st)
        self.assertEqual(s["rspo"], 12345)
        self.assertEqual(s["typ"], "sp")
        self.assertEqual(s["nazwa"], "Szkoła Podstawowa nr 12 im. Jana Pawła II")
        self.assertEqual((s["t7"], s["dz"]), ("1465011", "Mokotów"))
        self.assertEqual(s["ul"], "ul. Puławska")
        self.assertEqual(s["uczniowie"], 512)
        self.assertTrue(s["pub"])
        self.assertFalse(s["spec"] or s["dorosli"])
        self.assertNotIn("Kowalski", repr(s))          # dane dyrektora nie przechodzą

    def test_osoby_i_skrzynki(self):
        st = {}
        w = dict(WIERSZ, Nazwa="NIEPUBLICZNA SZKOŁA PODSTAWOWA ANNA NOWAK", **{"E-mail": "anna.nowak@gmail.com",
                                                                                "Publiczność status": "niepubliczna"})
        s = D.normalizuj_szkole(w, GM, st)
        self.assertNotIn("Nowak", s["nazwa"])
        self.assertEqual(s["rejestr"], "")
        self.assertEqual(s["email"], "")
        self.assertFalse(s["pub"])
        self.assertEqual(st.get("nazwy_z_osoba"), 1)

    def test_typy_specjalne_dorosli(self):
        st = {}
        self.assertIsNone(D.normalizuj_szkole(dict(WIERSZ, Typ="Przedszkole"), GM, st))
        self.assertEqual(st["typy_pominiete"], {"Przedszkole": 1})
        s = D.normalizuj_szkole(dict(WIERSZ, **{"Specyfika placówki": "specjalna"}), GM, {})
        self.assertTrue(s["spec"])
        s = D.normalizuj_szkole(dict(WIERSZ, **{"Kategoria uczniów": "Dorośli"}), GM, {})
        self.assertTrue(s["dorosli"])
        self.assertEqual(D.normalizuj_szkole(dict(WIERSZ, Typ="Liceum ogólnokształcące"), GM, {})["typ"], "lo")

    def test_wynik_i_przedmiot(self):
        self.assertEqual(D.wynik_proc("64,89"), 64.89)
        self.assertEqual(D.wynik_proc("64.89 %"), 64.89)
        self.assertEqual(D.wynik_proc("0.6489"), 64.89)
        self.assertIsNone(D.wynik_proc("abc"))
        self.assertEqual(D.przedmiot_kod("Język polski"), "pol")
        self.assertEqual(D.przedmiot_kod("matematyka"), "mat")
        self.assertEqual(D.przedmiot_kod("język angielski"), "ang")
        self.assertEqual(D.przedmiot_kod("Język niemiecki"), "nie")


class SurowePliki(unittest.TestCase):
    def test_csv_rspo(self):
        csv = "﻿" + ";".join(f'"{k}"' for k in WIERSZ) + "\n" + ";".join(f'"{v}"' for v in WIERSZ.values()) + "\n"
        rows = P.czytaj_csv(io.StringIO(csv))
        self.assertEqual(rows[0]["Numer RSPO"], "12345")

    def test_csv_wynikow(self):
        csv = ("Numer RSPO;Nazwa szkoły;Przedmiot;Liczba zdających;Średni wynik (%)\n"
               "12345;SP 12;język polski;48;71,25\n12345;SP 12;matematyka;48;62,5\n777;Mała;matematyka;3;90\n")
        w, j, st = P.wyniki_z_csv(P.czytaj_csv(io.StringIO(csv)), rok=2026)
        self.assertEqual(w["12345"]["2026"]["pol"], [48, 71.25])
        self.assertEqual(w["12345"]["2026"]["mat"], [48, 62.5])
        self.assertEqual(w["777"]["2026"]["mat"], [3, 90.0])
        self.assertEqual(st["wiersze"], 3)

    def test_csv_wynikow_jednostek(self):
        csv = "teryt;count;avgValue;areaName\n14;45000;67,6;Mazowieckie\n1465;15000;69,1;Warszawa\n"
        w, j, st = P.wyniki_z_csv(P.czytaj_csv(io.StringIO(csv)), rok=2026, przedmiot="pol")
        self.assertEqual(j["w14"]["2026"]["pol"], [45000, 67.6])
        self.assertEqual(j["p1465"]["2026"]["pol"], [15000, 69.1])

    def test_e8_tsv(self):
        """Plik z przeglądarki: szkoły (S) i jednostki (J); gmina miejsko-wiejska z części …4 i …5, kraj z województw."""
        import tempfile
        txt = ("#zrodlo\ttest\n"
               "S\t2026\t100.0\t0201044\tM\t1\tpol:20,60.5,61\tmat:20,50,48\tang:4,,\n"
               "J\t2026\tgminy\t0201044\tpol\t30\t60\n"
               "J\t2026\tgminy\t0201045\tpol\t10\t40\n"
               "J\t2026\tgminy\t0201011\tpol\t3\t\n"
               "J\t2026\twojewodztwa\t02\tpol\t100\t60\n"
               "J\t2026\twojewodztwa\t04\tpol\t300\t70\n")
        with tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False, encoding="utf-8") as f:
            f.write(txt)
        w, med, j, st = P.wyniki_z_e8(f.name)
        Path(f.name).unlink()
        self.assertEqual(w["100"]["2026"], {"pol": [20, 60.5], "mat": [20, 50.0]})   # angielski: < 5 zdających, bez wyniku
        self.assertEqual(med["100"]["2026"]["pol"], 61.0)
        self.assertEqual(j["g0201043"]["2026"]["pol"], [40, 55.0])
        self.assertNotIn("g0201011", j)
        self.assertEqual(j["kraj"]["2026"]["pol"], [400, 67.5])

    def test_csv_tsv_formuly_excela(self):
        tsv = "#zrodlo\tRSPO\nNumer RSPO\tNazwa\tKod terytorialny gmina\n12\tSP \"Tęcza\"\t=\"1465058\"\n"
        rows = P.czytaj_csv(io.StringIO(tsv))
        self.assertEqual(rows[0]["Kod terytorialny gmina"], "1465058")
        self.assertEqual(rows[0]["Nazwa"], 'SP "Tęcza"')

    def test_nazwy_patronow_i_skroty(self):
        self.assertEqual(R.nazwa_czysta("SZKOŁA PODSTAWOWA IM. KRZYSZTOFA KAMILA BACZYŃSKIEGO W CZERNIKOWIE"),
                         "Szkoła Podstawowa im. Krzysztofa Kamila Baczyńskiego w Czernikowie")
        self.assertEqual(R.nazwa_czysta("SZKOŁA PODSTAWOWA IM.KRÓLA BOLESŁAWA CHROBREGO"),
                         "Szkoła Podstawowa im. Króla Bolesława Chrobrego")
        self.assertEqual(R.nazwa_czysta("SZKOŁA PODSTAWOWA IM. F .ŻWIRKI I S. WIGURY"), "Szkoła Podstawowa im. F. Żwirki i S. Wigury")


class Teksty(unittest.TestCase):
    def test_opis_i_tytul(self):
        o = S.opis("Krótko.")
        self.assertTrue(120 <= len(o) <= 160, len(o))
        o = S.opis("A" * 150 + ".", "Drugie zdanie, które się nie zmieści.")
        self.assertTrue(len(o) <= 160)
        self.assertEqual(S.tytul("x" * 70, "Krótki"), "Krótki")
        self.assertTrue(len(S.tytul("słowo " * 20)) <= 60)

    def test_proc(self):
        self.assertEqual(S.proc(64), "64%")
        self.assertEqual(S.proc(64.89), "64,9%")
        self.assertEqual(S.proc(None), "–")


if __name__ == "__main__":
    unittest.main()


class Poradniki(unittest.TestCase):
    def test_strony_poradnikow(self):
        """Każdy poradnik: meta z okruszkami, datą, artykułem; jest na liście /poradniki/; jeden h1; źródła pod tekstem."""
        import json
        import re
        lista = (ROOT / "site" / "pages" / "poradniki.html").read_text(encoding="utf-8")
        pliki = sorted((ROOT / "site" / "pages").glob("poradnik-*.html"))
        self.assertGreaterEqual(len(pliki), 5)
        for f in pliki:
            raw = f.read_text(encoding="utf-8")
            meta = json.loads(re.match(r"^<!--meta\s+(\{.*?\})\s*-->", raw, re.S).group(1))
            self.assertTrue(meta["path"].startswith("/poradniki/"), f.name)
            self.assertEqual(meta["crumbs"][0], ["Poradniki", "/poradniki/"])
            self.assertTrue(meta.get("artykul") and meta.get("lastmod") and meta.get("faq"), f.name)
            self.assertLessEqual(len(meta["title"]), 60, f.name)
            self.assertIn(f'href="{meta["path"]}"', lista, f.name)
            self.assertEqual(raw.count("<h1"), 1, f.name)
            self.assertIn("<h2>Źródła</h2>", raw, f.name)
            self.assertNotIn("style=", raw, f.name)
            self.assertNotIn("<script", raw, f.name)
