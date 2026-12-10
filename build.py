#!/usr/bin/env python3
"""Generator strony szkolywokolicy.pl: szkoły podstawowe z wynikami egzaminu ósmoklasisty.

Bez zależności zewnętrznych: Python 3.9+.
Użycie:  python3 build.py            -> wynik w katalogu dist/
Na Cloudflare Pages: polecenie budowania "python3 build.py", katalog wyjściowy "dist".

Dane: data/szkoly.json.gz (scripts/przygotuj_dane.py), a bez niego data/przyklad.json (DANE PRZYKŁADOWE: zawsze noindex,
baner i Disallow w robots.txt; na Cloudflare Pages build się zatrzymuje, więc taka wersja nie trafi do sieci).
"""
import hashlib
import html
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

import dane as D  # noqa: E402
import foto as FOTO  # noqa: E402
import geo as G  # noqa: E402
import ocena as O  # noqa: E402
import rejestr as R  # noqa: E402
import strony as S  # noqa: E402
import raport as RAP  # noqa: E402

CFG = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
SITE_URL = (os.environ.get("SITE_URL") or CFG["url"]).rstrip("/")
SRC = ROOT / "site"
DIST = ROOT / "dist"
SITEMAP_MAX = 45000
LIMIT_PLIKOW = 19500     # Cloudflare Pages: 20 000 plików na wdrożenie, zostawiamy zapas

META_RE = re.compile(r"^<!--meta\s+(\{.*?\})\s*-->\s*", re.S)
FAQ_RE = re.compile(r"<details class=\"faq\"><summary>(.*?)</summary><p>(.*?)</p></details>", re.S)
TAG_RE = re.compile(r"<[^>]+>")
TOKEN_RE = re.compile(r"\{\{(\w+)\}\}")

KAFLE = CFG.get("kafle", "https://tile.openstreetmap.org/{z}/{x}/{y}.png")
KAFLE_HOST = "{0.scheme}://{0.netloc}".format(urlsplit(KAFLE))
GUGIK = "https://services.gugik.gov.pl https://uldk.gugik.gov.pl"
CSP = (
    "default-src 'self'; script-src 'self' https://static.cloudflareinsights.com https://jobvita.pl; style-src 'self'; "
    f"img-src 'self' data: {KAFLE_HOST} https://images.unsplash.com; font-src 'self'; connect-src 'self' https://jobvita.pl https://cloudflareinsights.com {GUGIK}; "
    "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)

IKONY = {
    "tel": '<path d="M6.6 3.5h2.6l1.4 4-1.9 1.3a10.6 10.6 0 0 0 6.5 6.5l1.3-1.9 4 1.4v2.6a2.1 2.1 0 0 1-2.3 2.1C10.6 19 5 13.4 4.5 5.8a2.1 2.1 0 0 1 2.1-2.3Z"/>',
    "mail": '<rect x="3.2" y="5.5" width="17.6" height="13" rx="2"/><path d="m3.8 6.6 8.2 6.3 8.2-6.3"/>',
    "www": '<circle cx="12" cy="12" r="8.6"/><path d="M3.6 12h16.8M12 3.4c2.4 2.4 3.6 5.3 3.6 8.6s-1.2 6.2-3.6 8.6c-2.4-2.4-3.6-5.3-3.6-8.6s1.2-6.2 3.6-8.6Z"/>',
    "mapa": '<path d="M12 21s-6.6-6-6.6-11.2a6.6 6.6 0 0 1 13.2 0C18.6 15 12 21 12 21Z"/><circle cx="12" cy="9.8" r="2.4"/>',
    "lupa": '<circle cx="10.5" cy="10.5" r="6.2"/><path d="m15.2 15.2 5 5"/>',
    "cel": '<circle cx="12" cy="12" r="6.5"/><circle cx="12" cy="12" r="2.2"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3"/>',
    "klodka": '<rect x="5" y="10.5" width="14" height="10" rx="2.2"/><path d="M8.2 10.5V8a3.8 3.8 0 0 1 7.6 0v2.5M12 14.5v2.5"/>',
    "menu": '<path d="M4 6.5h16M4 12h16M4 17.5h16"/>',
    "x": '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',
    "strzalka": '<path d="M12 19V5M6 11l6-6 6 6"/>',
    "ok": '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    "uwaga": '<path d="M12 4 21 19.5H3Z"/><path d="M12 10v4.5M12 17.2h.01"/>',
    "info": '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5.5M12 7.8h.01"/>',
    "porownaj": '<rect x="3.5" y="5" width="7" height="14" rx="1.5"/><rect x="13.5" y="5" width="7" height="14" rx="1.5"/>',
    "lista": '<path d="M9.5 6.5h11M9.5 12h11M9.5 17.5h11"/><circle cx="5" cy="6.5" r="1.2"/><circle cx="5" cy="12" r="1.2"/><circle cx="5" cy="17.5" r="1.2"/>',
    "szkola": '<path d="M3 20.5h18M5 20.5V10l7-4.5 7 4.5v10.5"/><path d="M10 20.5v-5h4v5M12 5.5V2.8h3.2"/><path d="M8 12.5h1.6M14.4 12.5H16"/>',
    "pasek": '<rect x="4.5" y="3" width="15" height="18" rx="2"/><path d="M4.8 15.5 19.2 7.8"/>',
    "ranking": '<path d="M4 20.5h16"/><rect x="5" y="12" width="4" height="8.5" rx="1"/><rect x="10" y="6.5" width="4" height="14" rx="1"/><rect x="15" y="9.5" width="4" height="11" rx="1"/>',
    "wykres": '<path d="M3.5 20.5h17M4.5 16l5-5.5 3.5 3 6.5-7.5"/><path d="M15 6h4.5v4.5"/>',
    "ksiazka": '<path d="M12 6.5c-2-1.6-4.8-2-8-1.6v13.6c3.2-.4 6 0 8 1.6 2-1.6 4.8-2 8-1.6V4.9c-3.2-.4-6 0-8 1.6Z"/><path d="M12 6.5v13.6"/>',
    "dom": '<path d="M3.5 11 12 4l8.5 7"/><path d="M6 9.5v11h12v-11"/><path d="M10 20.5v-6h4v6"/>',
    "klocki": '<rect x="3.5" y="12.5" width="8" height="8" rx="1.5"/><rect x="12.5" y="12.5" width="8" height="8" rx="1.5"/><rect x="8" y="3.5" width="8" height="8" rx="1.5"/>',
    "wozek": '<path d="M4 6h2.5l2 9.5h9l2-7H8"/><circle cx="9.5" cy="19" r="1.6"/><circle cx="17" cy="19" r="1.6"/>',
    "kalk": '<rect x="5" y="3" width="14" height="18" rx="2.2"/><path d="M8.5 7.5h7M8.5 12.5h1.5M14 12.5h1.5M8.5 16.5h1.5M14 16.5h1.5"/>',
    "plan": '<path d="M3.5 6.5 9 4l6 2.5 5.5-2.5v13.5L15 20l-6-2.5-5.5 2.5Z"/><path d="M9 4v13.5M15 6.5V20"/>',
}

LOGO = ('<svg class="logo-z" viewBox="0 0 40 40" aria-hidden="true" focusable="false">'
        '<defs><clipPath id="lz-k"><rect x="6" y="4" width="28" height="32" rx="3.5"/></clipPath></defs>'
        '<rect x="6" y="4" width="28" height="32" rx="3.5" class="lz-a"/>'
        '<g clip-path="url(#lz-k)"><path class="lz-p" d="M2 30.5 38 12.5V19L2 37Z"/><path class="lz-b" d="M2 33.2 38 15.2"/></g>'
        '<path class="lz-l" d="M11.5 11h12M11.5 15.5h17"/>'
        '<rect x="6" y="4" width="28" height="32" rx="3.5" class="lz-o"/></svg>'
        '<span class="logo-t">szkoły w okolicy</span>')

SIEROTY = re.compile(r"(?<=[\s(„])([aiouwzAIOUWZ]|na|do|od|po|we|ze|za|ul\.|nr|im\.|ok\.|np\.|m\.in\.|św\.)\s+(?=\S)")
SEGMENT = re.compile(r"(<script\b.*?</script>|<style\b.*?</style>|<[^>]+>)", re.S)


def bez_sierot(htm):
    """Jednoliterowe spójniki, przyimki i kilka skrótów nie zostają na końcu wiersza."""
    parts = SEGMENT.split(htm)
    for i in range(0, len(parts), 2):
        parts[i] = SIEROTY.sub(lambda m: m.group(1) + " ", parts[i])
    return "".join(parts)


def text_only(s):
    return html.unescape(TAG_RE.sub("", s)).strip()


def sprite():
    syms = "".join(f'<symbol id="i-{k}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
                   f'stroke-linecap="round" stroke-linejoin="round">{b}</symbol>' for k, b in IKONY.items())
    return f'<svg xmlns="http://www.w3.org/2000/svg">{syms}</svg>\n'


class Budowniczy:
    def __init__(self, stan, sp, przyklad):
        self.base = (SRC / "templates" / "base.html").read_text(encoding="utf-8")
        self.sitemap = []
        self.stan = stan
        self.sp = sp
        self.przyklad = przyklad
        self.noindex_all = przyklad or os.environ.get("NOINDEX", "").lower() in ("1", "true", "tak") or ".pages.dev" in SITE_URL
        self.pages = []
        self.css_v = hashlib.sha256((SRC / "static" / "style.css").read_bytes()).hexdigest()[:10]
        self.js_v = {f.name: hashlib.sha256(f.read_bytes()).hexdigest()[:10] for f in (SRC / "static").glob("*.js")}
        self.titles = {}

    def okruszki(self, crumbs):
        items = [["Start", "/"]] + crumbs
        li = []
        for i, (n, u) in enumerate(items):
            if i == len(items) - 1:
                li.append(f'<li><span aria-current="page">{html.escape(n)}</span></li>')
            else:
                li.append(f'<li><a href="{u}">{html.escape(n)}</a></li>')
        return f'<nav class="okr wrap" aria-label="Jesteś tutaj"><ol>{"".join(li)}</ol></nav>\n'

    def zapisz(self, meta, content):
        path = meta["path"]
        canonical = SITE_URL + path
        head = []
        if path == "/":
            head.append(S.jsonld({"@context": "https://schema.org", "@type": "WebSite", "name": "szkolywokolicy.pl",
                                  "url": SITE_URL + "/", "inLanguage": "pl-PL"}))
        if meta.get("faq"):
            qa = [{"@type": "Question", "name": text_only(q), "acceptedAnswer": {"@type": "Answer", "text": text_only(a)}}
                  for q, a in FAQ_RE.findall(content)]
            if qa:
                head.append(S.jsonld({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": qa}))
        crumbs = meta.get("crumbs")
        if crumbs and not meta.get("noindex"):
            items = [["Start", "/"]] + crumbs
            head.append(S.jsonld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE_URL + u} for i, (n, u) in enumerate(items)]}))
        if meta.get("artykul"):
            org = {"@type": "Organization", "name": "szkolywokolicy.pl", "url": SITE_URL + "/"}
            head.append(S.jsonld({"@context": "https://schema.org", "@type": "Article", "headline": meta["artykul"],
                                  "description": meta["description"], "inLanguage": "pl-PL", "mainEntityOfPage": canonical,
                                  "datePublished": meta.get("opublikowano") or meta.get("lastmod") or self.stan,
                                  "dateModified": meta.get("lastmod") or self.stan, "author": org, "publisher": org}))
        for obj in meta.get("jsonld", []):
            head.append(S.jsonld(obj))
        if meta.get("noindex") or self.noindex_all:
            head.append('<meta name="robots" content="noindex">')
        scripts = "\n".join(f'<script src="/static/{s}?v={self.js_v[s]}" defer></script>' for s in meta.get("scripts", []))
        if crumbs:
            content = self.okruszki(crumbs) + content
        content = bez_sierot(content)
        baner = ""
        if self.przyklad:
            baner = ('<div class="baner-przyklad" role="note"><div class="wrap"><b>Dane przykładowe.</b> Szkoły i wyniki na tej '
                     'stronie są zmyślone, żeby pokazać wygląd. Ta wersja nie jest do publikacji.</div></div>')
        nav = S.nav(meta.get("dzial", ""))
        out = (self.base
               .replace("$title", html.escape(meta["title"]))
               .replace("$description", html.escape(meta["description"]))
               .replace("$canonical", canonical)
               .replace("$css_v", self.css_v)
               .replace("$nav_v", self.js_v["nav.js"])
               .replace("$year", self.stan[:4])
               .replace("$stan_rspo", R.data_krotka(self.stan))
               .replace("$site", SITE_URL)
               .replace("$logo_stopka", LOGO.replace("lz-k", "lz-s"))
               .replace("$logo", LOGO)
               .replace("$nav", nav)
               .replace("$baner", baner)
               .replace("$head_extra", "\n".join(head))
               .replace("$scripts", scripts)
               .replace("$content", content))
        if re.search(r"\$[a-z_]+", out.split("<main")[0]):
            raise SystemExit(f"Niewypełnione pole w szablonie: {path}")
        if TOKEN_RE.search(out):
            raise SystemExit(f"Niewypełniony token w {path}: {TOKEN_RE.search(out).group(0)}")
        target = DIST / path.lstrip("/") if path.endswith(".html") else DIST / path.lstrip("/") / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        out = FOTO.wstaw(path, out)
        target.write_text(out, encoding="utf-8")
        if meta["title"] in self.titles and not meta.get("noindex"):
            raise SystemExit(f"Powtórzony tytuł „{meta['title']}”: {path} i {self.titles[meta['title']]}")
        self.titles[meta["title"]] = path
        self.pages.append({"path": path, "kind": meta.get("kind", "strona")})
        if not meta.get("noindex") and not meta.get("nositemap"):
            self.sitemap.append((canonical, meta.get("lastmod") or self.stan, meta.get("kind", "strona")))


def sitemapy(b):
    def urlset(rows):
        return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "\n".join(f"  <url><loc>{u}</loc><lastmod>{d}</lastmod></url>" for u, d, _ in rows) + "\n</urlset>\n")
    if len(b.sitemap) <= SITEMAP_MAX:
        (DIST / "sitemap.xml").write_text(urlset(b.sitemap), encoding="utf-8")
        return ["sitemap.xml"]
    parts = []
    for kind in sorted({k for _, _, k in b.sitemap}):
        rows = [x for x in b.sitemap if x[2] == kind]
        for i in range(0, len(rows), SITEMAP_MAX):
            name = f"sitemap-{kind}-{i // SITEMAP_MAX + 1}.xml"
            (DIST / name).write_text(urlset(rows[i:i + SITEMAP_MAX]), encoding="utf-8")
            parts.append((name, max(d for _, d, _ in rows[i:i + SITEMAP_MAX])))
    idx = ('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           + "\n".join(f"  <sitemap><loc>{SITE_URL}/{n}</loc><lastmod>{d}</lastmod></sitemap>" for n, d in parts) + "\n</sitemapindex>\n")
    (DIST / "sitemap.xml").write_text(idx, encoding="utf-8")
    return ["sitemap.xml"] + [n for n, _ in parts]


def build():
    t0 = time.time()
    d = D.wczytaj()
    if d.przyklad:
        print("UWAGA: DANE PRZYKŁADOWE (data/przyklad.json): noindex wszędzie, baner i Disallow w robots.txt.")
        if os.environ.get("CF_PAGES") and not os.environ.get("POZWOL_PRZYKLAD"):
            raise SystemExit("Cloudflare Pages: brak prawdziwych danych (data/szkoly.json.gz). Dane przykładowe nie mogą trafić do sieci.")
    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "static").mkdir(parents=True)
    shutil.copytree(SRC / "static", DIST / "static", dirs_exist_ok=True)
    for f in (SRC / "root").glob("*"):
        shutil.copy2(f, DIST / f.name)

    spr = sprite()
    spr_v = hashlib.sha256(spr.encode()).hexdigest()[:10]
    (DIST / "static" / "ikony.svg").write_text(spr, encoding="utf-8")
    sp = f"/static/ikony.svg?v={spr_v}"
    S.SITE = SITE_URL
    S.SP = sp

    # współrzędne szkół z geokodowania adresów w GUGiK (data/geo.json; bez pliku jak dotąd – geokodowanie w przeglądarce)
    geo_info = None if d.przyklad else G.dolacz(d.szkoly, G.wczytaj())
    if geo_info:
        print(f"Współrzędne z data/geo.json: {geo_info['z_wsp']} szkół, bez współrzędnych: {geo_info['bez_wsp']}")
    m = S.Model(d)
    m.geo = geo_info
    stan = d.stan_rspo or time.strftime("%Y-%m-%d")
    b = Budowniczy(stan, sp, d.przyklad)
    b.base = b.base.replace("{{SPRITE}}", sp)

    # dane dla /szukaj-najblizej/, /porownaj/ i /szukaj/: plik na województwo (ładowany dopiero, gdy trzeba)
    (DIST / "dane" / "woj").mkdir(parents=True, exist_ok=True)
    hw = hashlib.sha256()
    for w in sorted(m.by_woj):
        txt_w = json.dumps(m.dane_woj(w), ensure_ascii=False, separators=(",", ":"))
        hw.update(txt_w.encode())
        (DIST / "dane" / "woj" / f"{w}.json").write_text(txt_w, encoding="utf-8")
    woj_v = hw.hexdigest()[:10]
    por = json.dumps(m.indeks_porownaj(), separators=(",", ":"))
    (DIST / "dane" / "porownaj.json").write_text(por, encoding="utf-8")
    por_v = hashlib.sha256(por.encode()).hexdigest()[:10]
    idx = json.dumps(m.indeks(), ensure_ascii=False, separators=(",", ":"))
    (DIST / "dane" / "szukaj.json").write_text(idx, encoding="utf-8")
    idx_v = hashlib.sha256(idx.encode()).hexdigest()[:10]
    mj = json.dumps(m.miejsca_json(), ensure_ascii=False, separators=(",", ":"))
    (DIST / "dane" / "miejsca.json").write_text(mj, encoding="utf-8")
    mj_v = hashlib.sha256(mj.encode()).hexdigest()[:10]

    tok = m.tokeny()
    tok.update({"SPRITE": sp, "DANE_WOJ": f"/dane/woj/{{w}}.json?v={woj_v}", "POROWNAJ_IDX": f"/dane/porownaj.json?v={por_v}",
                "INDEKS": f"/dane/szukaj.json?v={idx_v}", "MIEJSCA": f"/dane/miejsca.json?v={mj_v}", "KAFLE": html.escape(KAFLE),
                "DZ_JSON": html.escape(json.dumps(m.dzielnice_json(), ensure_ascii=False, separators=(",", ":"))),
                # prostokąty szkół ze współrzędnymi w województwach (data/geo.json): /szukaj-najblizej/ wczytuje tylko pliki
                # województw w promieniu i nie pyta GUGiK o szkoły, których położenie znamy; bez pliku – pusty obiekt
                "ZASIEG_JSON": html.escape(json.dumps(m.zasieg_wojewodztw(), separators=(",", ":"))),
                "NJ_KROK_GMINY": ("<b>Szkoły w okolicy.</b> Położenie szkół ustaliliśmy wcześniej z ich adresów w usłudze adresowej GUGiK "
                                  f"({R.data_pl(geo_info['stan'])}), więc od razu liczymy, które leżą w wybranym promieniu."
                                  if geo_info else
                                  "<b>Gminy w okolicy.</b> Sprawdzamy w GUGiK, w których gminach leży okolica w wybranym promieniu. "
                                  "W Warszawie, Krakowie, Łodzi, Poznaniu i Wrocławiu zaczynamy od dzielnicy adresu i dzielnic obok."),
                "NJ_KROK_SZKOLY": ("<b>Szkoły bez ustalonego położenia.</b> Nieliczne szkoły, których adresu usługa nie znalazła wcześniej, "
                                   "przeglądarka sprawdza w GUGiK na bieżąco i zapamiętuje."
                                   if geo_info else
                                   "<b>Położenie szkół.</b> Adresy szkół z rejestru RSPO zamieniamy na współrzędne w tej samej usłudze. "
                                   "Przeglądarka zapamiętuje je, więc kolejne wyszukiwania są szybsze.")})

    def podmien(mm):
        k = mm.group(1)
        if k not in tok:
            raise SystemExit(f"Nieznany token {{{{{k}}}}}")
        return tok[k]

    for page in sorted((SRC / "pages").glob("*.html")):
        raw = page.read_text(encoding="utf-8")
        mt = META_RE.match(raw)
        if not mt:
            raise SystemExit(f"Brak nagłówka meta w {page.name}")
        meta = json.loads(mt.group(1))
        meta["title"] = TOKEN_RE.sub(podmien, meta["title"])
        meta["description"] = TOKEN_RE.sub(podmien, meta["description"])
        b.zapisz(meta, TOKEN_RE.sub(podmien, raw[mt.end():]))

    for p in m.wszystkie_strony():
        b.zapisz(p, p["content"])
    p_rap, p_dane = RAP.strona(m)
    b.zapisz(p_rap, p_rap["content"])
    (DIST / RAP.CSV_URL.lstrip("/")).write_bytes(RAP.raport_csv(m, p_dane).encode("utf-8"))

    maps = sitemapy(b)
    if b.przyklad:
        robots = "User-agent: *\nDisallow: /\n"
    else:
        robots = f"User-agent: *\nAllow: /\n# adresy z parametrami (porownywarka, kalkulator, utm) maja tag kanoniczny - nie skanujemy ich\nDisallow: /*?\nSitemap: {SITE_URL}/sitemap.xml\n"
    (DIST / "robots.txt").write_text(robots, encoding="utf-8")
    (DIST / "_headers").write_text(
        "/*\n"
        f"  Content-Security-Policy: {CSP}\n"
        "  X-Content-Type-Options: nosniff\n"
        "  X-Frame-Options: DENY\n"
        "  Referrer-Policy: strict-origin-when-cross-origin\n"
        "  Permissions-Policy: geolocation=(self), camera=(), microphone=(), payment=()\n"
        "  Cross-Origin-Opener-Policy: same-origin\n"
        + ("  X-Robots-Tag: noindex\n" if b.przyklad else "") +
        "https://:project.pages.dev/*\n"
        "  X-Robots-Tag: noindex\n"
        "https://:version.:project.pages.dev/*\n"
        "  X-Robots-Tag: noindex\n"
        "/sitemap.xml\n"
        "  Access-Control-Allow-Origin: *\n"
        "/static/*\n"
        "  Cache-Control: public, max-age=31536000, immutable\n"
        "/dane/*\n"
        "  Cache-Control: public, max-age=86400\n",
        encoding="utf-8")
    pliki = sum(1 for f in DIST.rglob("*") if f.is_file())
    raport = {
        "dane": str(d.path.relative_to(ROOT)) if d.path.is_relative_to(ROOT) else str(d.path), "przyklad": d.przyklad,
        "stan_rspo": d.stan_rspo, "stan_wynikow": d.stan_wynikow, "lata": d.lata,
        "szkoly": len(d.szkoly), "z_wynikami": sum(1 for s in d.szkoly if s["rspo"] in d.wyniki),
        "z_ocena": sum(1 for s in d.szkoly if s["oc"]["t"] is not None),
        "malo_zdajacych": sum(1 for s in d.szkoly if s["oc"]["malo"]),
        "bez_staninow": m.bez_staninow, "gminy_ze_stronami": len(m.by_g), "strony_dzielnic": sum(len(v) for v in m.dz_g.values()),
        "strony": len(b.pages), "w_mapie": len(b.sitemap), "pliki": pliki, "limit_plikow": LIMIT_PLIKOW,
        "ocena_przedzialy": {f"{k}–{k + 1}": c for k, c in O.przedzialy(d.szkoly)},
        "geo": geo_info, "adres": SITE_URL, "noindex_wszedzie": b.noindex_all, "mapy_strony": maps, "czas_s": round(time.time() - t0, 2),
    }
    raport["staniny_niesprawdzone"] = sorted(k for k, v in d.staniny_zrodla.items() if not v.get("sprawdzone"))
    (ROOT / "build-raport.json").write_text(json.dumps(raport, ensure_ascii=False, indent=1), encoding="utf-8")
    if raport["staniny_niesprawdzone"] and not d.przyklad:
        print("UWAGA: skale staninowe niesprawdzone z PDF CKE: " + ", ".join(raport["staniny_niesprawdzone"]) + " (data/staniny.json)")
    print(f"Zbudowano {len(b.pages)} stron ({len(b.sitemap)} w mapie strony), {pliki} plików: {len(d.szkoly)} szkół, "
          f"{len(m.by_g)} gmin -> {DIST} w {raport['czas_s']} s")
    if pliki > LIMIT_PLIKOW:
        raise SystemExit(f"Za dużo plików: {pliki} (limit Cloudflare Pages 20 000, nasz próg {LIMIT_PLIKOW}). Patrz README: podział.")


if __name__ == "__main__":
    build()
