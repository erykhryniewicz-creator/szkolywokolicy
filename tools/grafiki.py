#!/usr/bin/env python3
"""Ikony i obraz do udostępniania (jednorazowo; wynik jest w repozytorium).

Znak: kartka świadectwa z czerwonym paskiem (site/static/favicon.svg, ten sam rysunek co LOGO w build.py).
PNG i ICO renderuje Chromium przez Playwright, więc narzędzie wymaga Playwright i Pillow. Sam build ich nie potrzebuje.

Użycie: python3 tools/grafiki.py
"""
import io
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "site" / "static"
SVG = (STATIC / "favicon.svg").read_text(encoding="utf-8")
STANINY = ["#7E430B", "#A5601C", "#C47F33", "#DBA46A", "#CDD2DE", "#93A8EA", "#6F88DD", "#4A64CB", "#2338B0"]


def og_html():
    font = (STATIC / "fonts" / "dm-sans.woff").as_uri()
    liczby = (STATIC / "fonts" / "barlow-sc-700.woff").as_uri()
    pola = "".join(f'<i style="background:{c};{"height:64px;opacity:1;box-shadow:0 0 0 4px #fff,0 0 0 7px #141B34" if i == 6 else ""}"></i>'
                   for i, c in enumerate(STANINY))
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:D;src:url({font});font-weight:400 800}} @font-face{{font-family:B;src:url({liczby})}}
body{{margin:0;width:1200px;height:630px;background:#F3F5FA;font-family:D;color:#141B34;position:relative;overflow:hidden;
background-image:repeating-linear-gradient(to bottom,transparent 0,transparent 47px,#E3E7F1 47px,#E3E7F1 48px)}}
.m{{position:absolute;left:120px;top:0;bottom:0;width:3px;background:#D62839;opacity:.5}}
.z{{position:absolute;left:170px;top:92px;width:120px;height:120px}}
h1{{position:absolute;left:170px;top:236px;margin:0;font-size:96px;font-weight:800;letter-spacing:-4px;line-height:1}}
p{{position:absolute;left:174px;top:356px;margin:0;font-size:36px;color:#4A5372;font-weight:500;letter-spacing:-.5px}}
.lin{{position:absolute;left:174px;top:450px;display:flex;gap:6px;align-items:flex-end;height:66px}}
.lin i{{display:block;width:54px;height:28px;border-radius:5px;opacity:.32}}
.lin b{{font:700 44px/1 B;margin-left:26px;align-self:center}}
.lin span{{font-size:28px;color:#4A5372;margin-left:12px;align-self:center}}
</style></head><body><div class="m"></div><div class="z">{SVG}</div><h1>szkoły w okolicy</h1>
<p>Szkoły podstawowe z wynikami egzaminu ósmoklasisty</p><div class="lin">{pola}<b>7</b><span>stanin: wysoki</span></div></body></html>"""


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 512, "height": 512})
        pg.set_content(f'<html><body style="margin:0;background:transparent">{SVG.replace("<svg ", "<svg width=512 height=512 ")}</body></html>')
        png = pg.screenshot(omit_background=True, clip={"x": 0, "y": 0, "width": 512, "height": 512})
        ikona = Image.open(io.BytesIO(png)).convert("RGBA")
        ikona.save(ROOT / "site" / "root" / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
        tlo = Image.new("RGBA", (180, 180), "#FFFFFF")
        tlo.alpha_composite(ikona.resize((150, 150), Image.LANCZOS), (15, 15))
        tlo.convert("RGB").save(STATIC / "apple-touch-icon.png", optimize=True)
        pg = b.new_page(viewport={"width": 1200, "height": 630})
        pg.set_content(og_html())
        pg.wait_for_timeout(300)
        Image.open(io.BytesIO(pg.screenshot())).convert("RGB").save(STATIC / "og.png", optimize=True)
        b.close()
    print("favicon.ico, apple-touch-icon.png, og.png gotowe")


if __name__ == "__main__":
    main()
