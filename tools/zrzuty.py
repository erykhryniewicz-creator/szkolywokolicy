#!/usr/bin/env python3
"""Zrzuty ekranu dist/ w szerokościach 390 i 1280 px: python3 tools/zrzuty.py [nazwa ...]

Serwuje dist/ lokalnie i robi zrzuty Playwrightem do zrzuty/<nazwa>-<szerokość>.png (cała strona) oraz
<nazwa>-<szerokość>-ekran.png (pierwszy ekran). Usługi GUGiK i kafelki OpenStreetMap są tu podstawione (środowisko bez
dostępu do nich): ULDK zwraca dzielnicę Mokotów, kafelki to jednolite tło. Tylko do oglądania wyglądu.
"""
import functools
import http.server
import json
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
OUT = ROOT / "zrzuty"
SZER = [390, 1280]
def _kafel():
    import io
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (256, 256), "#EEF0F4")
    d = ImageDraw.Draw(im)
    for i in range(0, 256, 64):
        d.line([(i, 0), (i, 256)], fill="#E2E5EC", width=1)
        d.line([(0, i), (256, i)], fill="#E2E5EC", width=1)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


KAFEL = _kafel()


def strony():
    rap = json.loads((ROOT / "build-raport.json").read_text(encoding="utf-8"))
    szkoly = sorted(p.parent.name for p in (DIST / "szkola").glob("*/index.html"))
    gm = "/szkoly/warszawa/" if (DIST / "szkoly" / "warszawa").exists() else "/szkoly/"
    def wybierz(prefiksy, domyslna):
        return next((s for pre in prefiksy for s in szkoly if s.startswith(pre)), domyslna)
    # przykłady: prawdziwe szkoły ze sprawdzenia wyrywkowego (README), w danych przykładowych – pierwsze z listy
    szkola = wybierz(["133623-"], szkoly[0])
    por = [x.split("-")[0] for x in (wybierz(["133623-"], szkoly[0]), wybierz(["38444-"], szkoly[1]), wybierz(["17340-"], szkoly[2]))]
    bez = wybierz(["990004"] + [s for s in szkoly if "specjaln" in s][:1], szkoly[-1])
    out = {"glowna": "/", "gmina": gm, "dzielnica": gm + "mokotow/", "szkola": "/szkola/" + szkola + "/",
           "ranking": "/ranking/", "wyniki": "/wyniki-egzaminu-osmoklasisty/", "metodologia": "/jak-liczymy-ocene/",
           "najblizej": "/szukaj-najblizej/#p=52.193,21.035&r=2", "porownaj": "/porownaj/?id=" + ",".join(por),
           "wojewodztwo": "/szkoly/mazowieckie/", "szukaj": "/szukaj/?q=nr+1", "bez-oceny": "/szkola/" + bez + "/",
           "najblizej-miasto": "/szukaj-najblizej/#g=1465011", "najblizej-koszalin": "/szukaj-najblizej/#g=3261011",
           "poradniki": "/poradniki/", "poradnik-stanin": "/poradniki/stanin-wynik-szkoly/",
           "poradnik-wyniki": "/poradniki/wyniki-egzaminu-osmoklasisty-2026/"}
    return out, rap


def main():
    wybor = set(sys.argv[1:])
    OUT.mkdir(exist_ok=True)
    class Cichy(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Cichy, directory=str(DIST))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    lista, _ = strony()
    with sync_playwright() as p:
        b = p.chromium.launch()
        for szer in SZER:
            ctx = b.new_context(viewport={"width": szer, "height": 900 if szer > 500 else 844}, device_scale_factor=1)
            ctx.route("https://uldk.gugik.gov.pl/**", lambda r: r.fulfill(status=200, body="0\n146505_8", content_type="text/plain"))
            ctx.route("https://services.gugik.gov.pl/**", lambda r: r.fulfill(status=200, body='{"results":{}}', content_type="application/json"))
            ctx.route("https://tile.openstreetmap.org/**", lambda r: r.fulfill(status=200, body=KAFEL, content_type="image/png"))
            for nazwa, url in lista.items():
                if wybor and nazwa not in wybor:
                    continue
                pg = ctx.new_page()
                bledy = []
                pg.on("console", lambda m: bledy.append(m.text) if m.type == "error" else None)
                pg.on("pageerror", lambda e: bledy.append(str(e)))
                pg.goto(base + url, wait_until="networkidle")
                pg.wait_for_timeout(1500 if nazwa.startswith("najblizej") or nazwa in ("porownaj", "szukaj") else 1300)
                pg.screenshot(path=str(OUT / f"{nazwa}-{szer}-ekran.png"))
                # cała strona: wejścia przy przewijaniu (animation-timeline: view()) zależą od położenia na ekranie, a zrzut
                # całej strony nie przewija – bez ruchu (prefers-reduced-motion) widać wszystko w stanie końcowym
                pg.emulate_media(reduced_motion="reduce")
                if not nazwa.startswith("najblizej"):   # wyniki „Szukaj najbliżej” są ze skryptu: bez ponownego wczytania
                    pg.reload(wait_until="networkidle")
                    pg.wait_for_timeout(500)
                pg.evaluate("window.scrollTo(0, 0)")   # przyklejony nagłówek na górze zrzutu
                pg.screenshot(path=str(OUT / f"{nazwa}-{szer}.png"), full_page=True)
                if bledy:
                    print(f"{nazwa} {szer}: błędy konsoli: {bledy[:3]}")
                pg.close()
            ctx.close()
        b.close()
    srv.shutdown()
    print(f"Zrzuty w {OUT}")


if __name__ == "__main__":
    main()
