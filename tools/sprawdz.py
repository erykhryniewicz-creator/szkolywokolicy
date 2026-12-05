#!/usr/bin/env python3
"""Kontrola zbudowanej strony (dist/): python3 tools/sprawdz.py

Sprawdza każdą stronę HTML:
- dokładnie jeden <h1>,
- tytuł do 60 znaków, opis 120–160 znaków, oba unikalne (strony indeksowane),
- poprawny JSON w każdym <script type="application/ld+json">,
- brak skryptów inline i atrybutów style (CSP: script-src i style-src 'self'),
- linki wewnętrzne prowadzą do istniejących plików, a kotwice (#...) do istniejących id,
- odwołania <use href="...#id"> wskazują istniejące symbole w sprite.
Kod wyjścia 1, jeśli są błędy.
"""
import json
import re
import sys
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
BASE = (__import__("os").environ.get("SITE_URL") or json.loads((ROOT / "site.json").read_text(encoding="utf-8"))["url"]).rstrip("/")


class P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.h1 = 0
        self.title = ""
        self.desc = None
        self.robots = ""
        self.ids = set()
        self.links = []
        self.uses = []
        self.ld = []
        self.inline_js = 0
        self.styles = 0
        self._in = None
        self._buf = []
        self._seen_title = False

    def handle_starttag(self, tag, a):
        a = dict(a)
        if "id" in a:
            self.ids.add(a["id"])
        if "style" in a:
            self.styles += 1
        if tag == "h1":
            self.h1 += 1
        if tag == "title" and self._in is None and not self.title and not self._seen_title:
            self._in, self._buf = "title", []
        if tag == "meta" and a.get("name") == "description":
            self.desc = a.get("content", "")
        if tag == "meta" and a.get("name") == "robots":
            self.robots = a.get("content", "")
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        if tag == "link" and a.get("href") and a.get("rel") in ("stylesheet", "icon", "apple-touch-icon", "preload"):
            self.links.append(a["href"])
        if tag == "use":
            self.uses.append(a.get("href") or a.get("xlink:href"))
        if tag == "script":
            if a.get("type") == "application/ld+json":
                self._in, self._buf = "ld", []
            elif not a.get("src"):
                self.inline_js += 1
            else:
                self.links.append(a["src"])
        if tag == "form" and a.get("data-szukaj"):
            self.links.append(a["data-szukaj"])

    def handle_endtag(self, tag):
        if tag == "title" and self._in == "title":
            self.title = "".join(self._buf).strip()
            self._seen_title = True
            self._in = None
        if tag == "script" and self._in == "ld":
            self.ld.append("".join(self._buf))
            self._in = None

    def handle_data(self, d):
        if self._in:
            self._buf.append(d)


def target(path):
    path = unquote(path)
    f = DIST / path.lstrip("/")
    if path.endswith("/"):
        f = f / "index.html"
    return f


def main():
    pages = sorted(DIST.rglob("*.html"))
    sprite = (DIST / "static" / "ikony.svg").read_text(encoding="utf-8")
    symbols = set(re.findall(r'<symbol id="([^"]+)"', sprite))
    parsed = {}
    for f in pages:
        p = P()
        p.feed(f.read_text(encoding="utf-8"))
        parsed[f] = p
    errors = defaultdict(list)
    titles, descs = defaultdict(list), defaultdict(list)
    ld_count = defaultdict(int)
    sm = (DIST / "sitemap.xml").read_text(encoding="utf-8")
    pat = re.compile(r"<loc>" + re.escape(BASE) + r"(/[^<]*)</loc>")
    locs = pat.findall(sm)
    if "<sitemapindex" in sm:
        locs = []
        for part in re.findall(r"<loc>" + re.escape(BASE) + r"/([^<]+)</loc>", sm):
            locs += pat.findall((DIST / part).read_text(encoding="utf-8"))
    w_mapie = set(locs)
    for f, p in parsed.items():
        rel = "/" + str(f.relative_to(DIST)).replace("index.html", "")
        idx = rel in w_mapie  # strony indeksowane = strony z mapy strony (w kopii próbnej wszystkie mają noindex)
        if p.h1 != 1:
            errors["h1"].append(f"{rel}: {p.h1}")
        if idx:
            if len(p.title) > 60:
                errors["tytuł > 60"].append(f"{rel}: {len(p.title)} {p.title}")
            if p.desc is None or not 120 <= len(p.desc) <= 160:
                errors["opis poza 120–160"].append(f"{rel}: {len(p.desc or '')} {p.desc}")
            titles[p.title].append(rel)
            descs[p.desc].append(rel)
        for block in p.ld:
            try:
                obj = json.loads(block)
                ld_count[obj.get("@type") if isinstance(obj.get("@type"), str) else "?"] += 1
            except ValueError as e:
                errors["JSON-LD"].append(f"{rel}: {e}")
        if p.inline_js:
            errors["skrypt inline"].append(rel)
        if p.styles:
            errors["atrybut style"].append(f"{rel}: {p.styles}")
        for href in p.links:
            u = urlsplit(href)
            if u.scheme or href.startswith("//") or href.startswith(("mailto:", "tel:")):
                continue
            if re.match(r"(f|s|w|g|m|p)=", u.fragment or ""):
                u = u._replace(fragment="")  # stan w adresie (#p=52.2,21.0&r=2), nie kotwica
            if not u.path:  # sama kotwica
                if u.fragment and u.fragment not in p.ids:
                    errors["kotwica"].append(f"{rel}: #{u.fragment}")
                continue
            t = target(u.path)
            if not t.exists():
                errors["martwy link"].append(f"{rel}: {href}")
                continue
            if u.fragment and t.suffix == ".html":
                tp = parsed.get(t)
                if tp and u.fragment not in tp.ids:
                    errors["kotwica"].append(f"{rel}: {href}")
        for h in p.uses:
            if not h or "#" not in h or h.split("#", 1)[1] not in symbols:
                errors["ikona"].append(f"{rel}: {h}")
    for t, rels in titles.items():
        if len(rels) > 1:
            errors["powtórzony tytuł"].append(f"{t}: {rels[:4]}")
    for d, rels in descs.items():
        if len(rels) > 1:
            errors["powtórzony opis"].append(f"{d}: {rels[:4]}")
    for loc in locs:
        if not target(loc).exists():
            errors["mapa strony"].append(loc)
    print(f"Stron HTML: {len(pages)}, w mapie strony: {len(locs)}, JSON-LD: {dict(ld_count)}")
    tl = [len(p.title) for p in parsed.values()]
    dl = [len(p.desc or "") for f, p in parsed.items() if "/" + str(f.relative_to(DIST)).replace("index.html", "") in w_mapie]
    print(f"Tytuły: {min(tl)}–{max(tl)} znaków; opisy: {min(dl)}–{max(dl)} znaków")
    if not errors:
        print("OK: brak błędów")
        return 0
    for k, v in errors.items():
        print(f"\n{k} ({len(v)}):")
        for x in v[:12]:
            print("  ", x)
    return 1


if __name__ == "__main__":
    sys.exit(main())
