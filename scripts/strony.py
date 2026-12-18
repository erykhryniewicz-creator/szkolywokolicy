"""Strony z danych: szkoła, gmina, dzielnica, województwo, kraj, rankingi, wyniki egzaminu; tokeny stron stałych."""
import html
import json
import math
from collections import defaultdict

import dane as D
import mapka as MK
import ocena as O
import rejestr as R
from pathlib import Path as _Path

MIN_SZKOL_IDX = 3   # strona gminy w indeksie Google od tylu szkół (plan 16.12.2026)
MIN_KAT_IDX = 5     # kategoria w mieście/dzielnicy w indeksie od tylu szkół

_SIEC_P = _Path(__file__).resolve().parent.parent / "data" / "siec.json"
# strony gmin w naszych pozostałych serwisach (tylko istniejące i w mapie strony; odświeżanie: tools/siec.py)
SIEC = {k: (v["url"] + v["wzor"], set(v["slugi"])) for k, v in
        (json.loads(_SIEC_P.read_text(encoding="utf-8")) if _SIEC_P.exists() else {}).items() if isinstance(v, dict) and "slugi" in v}
ZOBACZ = (("mapaprzedszkoli", "Przedszkola", "lista placówek z RSPO, ocena i koszty, na mapaprzedszkoli.pl", "klocki"),
          ("mapazlobkow", "Żłobki i kluby dziecięce", "opłaty i wolne miejsca według rejestru, na mapazlobkow.pl", "wozek"),
          ("indekscenmieszkan", "Ceny mieszkań", "z aktów notarialnych, na indekscenmieszkan.pl", "dom"),
          ("czydzialkabudowlana", "Plan ogólny i warunki zabudowy", "działka pod dom, na czydzialkabudowlana.pl", "plan"))


SITE = "https://szkolywokolicy.pl"
SP = "/static/ikony.svg"
DUZE_MIASTA = 12        # kafle miast na stronie głównej i w rankingach
AKT = ' aria-current="page"'
TOP_WOJ = 100           # ranking województwa i Polski: tyle pierwszych miejsc
MENU = [("najb", "/szukaj-najblizej/", "Szukaj najbliżej"), ("ranking", "/ranking/", "Rankingi"),
        ("wyniki", "/wyniki-egzaminu-osmoklasisty/", "Wyniki egzaminu"), ("por", "/porownaj/", "Porównaj"),
        ("jak", "/jak-liczymy-ocene/", "Jak liczymy"), ("por-dz", "/poradniki/", "Poradniki")]


GLOWNE_W = ["pol", "mat", "ang"]

# ----------------------------------------------------------------- drobne

def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def jsonld(obj):
    return ('<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
            .replace("</", "<\\/") + "</script>")


def ic(k, cls="ic"):
    return f'<svg class="{cls}" aria-hidden="true" focusable="false"><use href="{SP}#i-{k}"/></svg>'


def proc(x, dok=1):
    """Wynik w procentach po polsku: 64 -> „64%”, 64.89 -> „64,9%”."""
    if x is None:
        return "–"
    if abs(x - round(x)) < 1e-9:
        return f"{int(round(x))}%"
    return f"{x:.{dok}f}".replace(".", ",") + "%"


def liczba(n):
    return R.liczba(n)


def km_txt(x):
    """Odległość jak w odleglosc.js: poniżej 1 km w metrach (co 10 m), dalej z jedną cyfrą po przecinku."""
    if x < 1:
        return f"{max(10, round(x * 100) * 10)} m"
    return f"{x:.1f} km".replace(".", ",")


def odm(n, a, b, c):
    return f"{liczba(n)} {R.odmiana(n, a, b, c)}"


def szk(n):
    return odm(n, "szkoła", "szkoły", "szkół")


def nav(dzial):
    out = []
    for k, href, nazwa in MENU:
        cur = ' aria-current="page"' if k == dzial else ""
        out.append(f'<li><a href="{href}"{cur}>{nazwa}</a></li>')
    return "<ul>" + "".join(out) + "</ul>"


def opis(*zdania, wypelnienie="Dane z rejestru RSPO i wyników egzaminu ósmoklasisty CKE."):
    """Opis strony 120–160 znaków: zdania po kolei, dopóki się mieszczą; za krótki uzupełniamy."""
    out = ""
    for z in zdania:
        if not z:
            continue
        kand = (out + " " + z).strip()
        if len(kand) <= 160:
            out = kand
    if len(out) < 120:
        for w in (wypelnienie, "Ranking bez płatnych miejsc.", "Porównaj szkoły w okolicy."):
            if len(out) < 120 and len(out + " " + w) <= 160:
                out = (out + " " + w).strip()
    if len(out) < 120:
        out = (out + " " + "Sprawdź wyniki, ranking i dane rejestru szkół.")[:160]
    return out


def tytul(*kandydaci):
    for t in kandydaci:
        if t and len(t) <= 60:
            return t
    t = kandydaci[-1]
    return t[:59].rsplit(" ", 1)[0] + "…"


def stanin_chip(st, rok=None, p=None):
    if not st:
        return '<span class="st st0" title="brak skali staninowej">–</span>'
    return (f'<span class="st st{st}" title="stanin {st}: {D.STANINY[st]}">{st}'
            f'<span class="sr"> (stanin: {D.STANINY[st]})</span></span>')


def linijka(st):
    """Linijka staninowa: 9 pól, zaznaczone pole szkoły."""
    if not st:
        return '<span class="lin lin-brak">brak skali staninowej dla tego roku</span>'
    pola = "".join(f'<span class="lin-k s{i}{" on" if i == st else ""}"></span>' for i in range(1, 10))
    return (f'<span class="lin" role="img" aria-label="Stanin {st} z 9: {D.STANINY[st]}">{pola}</span>'
            f'<span class="lin-o"><b>{st}</b> {D.STANINY[st]}</span>')


def ocena_klasy(t):
    """Klasy pierścienia oceny: g<t> (wypełnienie w CSS, t w dziesiątych 10–100), kolor według przedziału, pasek od 9,0."""
    return f'oc g{t} oc-{"hi" if t >= 70 else "mid" if t >= 40 else "lo"}{" oc-pasek" if t >= 90 else ""}'


PASEK_OPIS = "Ocena 9,0 i wyżej – jak czerwony pasek na świadectwie"


def pasek_odznaka():
    """Odznaka „z paskiem” pod pierścieniem (ocena od 9,0): biało-czerwony pasek i podpis, wyjaśnienie w title."""
    return f'<span class="pasek-o" title="{PASEK_OPIS}">z paskiem</span>'


def ocena_znak(t, duza=False):
    """Ocena jako pierścień wypełniony do t/100 (CSS: conic-gradient, animacja przy pojawieniu się na ekranie),
    od 9,0 z odznaką „z paskiem” pod spodem. Opakowanie .ocw zajmuje w układzie miejsce pierścienia."""
    if t is None:
        return f'<span class="ocw"><span class="oc oc-brak{" oc-d" if duza else ""}">bez oceny</span></span>'
    return (f'<span class="ocw"><span class="{ocena_klasy(t)}{" oc-d" if duza else ""}"><b>{O.fmt(t)}</b><span class="oc-z">/10</span>'
            f'<span class="sr"> ocena</span></span>{pasek_odznaka() if t >= 90 else ""}</span>')


def legenda_paska(szkoly):
    """Jedno zdanie nad listą, gdy na liście jest odznaka „z paskiem”."""
    if not any((x["oc"]["t"] or 0) >= 90 for x in szkoly):
        return ""
    return f'<p class="pasek-leg">{pasek_odznaka()}<span>{PASEK_OPIS}.</span></p>'


def kafle_dalej(linki, naglowek="Zobacz też"):
    """Sekcja „Zobacz też” z ikonami: [(ikona, adres, tytuł, opis)]."""
    if not linki:
        return ""
    return (f'<section class="sec dalej-k" aria-labelledby="dk-h"><h2 id="dk-h">{esc(naglowek)}</h2><ul class="dk-l">'
            + "".join(f'<li><a href="{u}"><span class="dk-i">{ic(i)}</span><span class="dk-t"><b>{esc(t)}</b><span>{esc(o)}</span></span></a></li>'
                      for i, u, t, o in linki) + "</ul></section>")


def wykres_lat(wyniki, kraj, podpis, lata, ten="ta szkoła"):
    """Wykres słupkowy wyników z kolejnych lat (inline SVG, bez stylów inline): dla każdego przedmiotu słupki lat
    i kreska średniej w Polsce. wyniki: {rok: {p: (n, %) albo {"sr": %}}}; kraj: {rok: {p: %}}."""
    def v(x):
        if x is None:
            return None
        return x["sr"] if isinstance(x, dict) else x[1]
    lata = [r for r in lata if any(v((wyniki.get(r) or {}).get(p)) is not None for p in GLOWNE_W)]
    if not lata:
        return ""
    W, H, top, dol = 300, 170, 22, 24
    hp = H - top - dol
    panele = []
    for p in GLOWNE_W:
        if not any(v((wyniki.get(r) or {}).get(p)) is not None for r in lata):
            continue
        bw = 52 if len(lata) >= 3 else 64
        gap = (W - 20 - bw * len(lata)) / max(1, len(lata))
        el = [f'<line class="wk-os" x1="6" x2="{W - 6}" y1="{top + hp}" y2="{top + hp}"/>']
        for i, r in enumerate(lata):
            x0 = 10 + gap / 2 + i * (bw + gap)
            val = v((wyniki.get(r) or {}).get(p))
            k = (kraj.get(r) or {}).get(p)
            if val is not None:
                hh = hp * max(0.0, min(100.0, val)) / 100
                el.append(f'<rect class="wb wb{i if i < len(lata) - 1 else "o"}" x="{x0:.1f}" y="{top + hp - hh:.1f}" width="{bw}" height="{hh:.1f}" rx="5"/>'
                          f'<text class="wk-v" x="{x0 + bw / 2:.1f}" y="{top + hp - hh - 6:.1f}">{proc(val)}</text>')
            if k is not None:
                yk = top + hp - hp * k / 100
                el.append(f'<line class="wk-pl" x1="{x0 - 4:.1f}" x2="{x0 + bw + 4:.1f}" y1="{yk:.1f}" y2="{yk:.1f}"/>')
            el.append(f'<text class="wk-r" x="{x0 + bw / 2:.1f}" y="{H - 6}">{r}</text>')
        opis_ = ", ".join(f"{r}: {proc(v((wyniki.get(r) or {}).get(p)))}" for r in lata if v((wyniki.get(r) or {}).get(p)) is not None)
        panele.append(f'<figure class="wk-p"><figcaption>{D.PRZEDMIOTY[p][0]}</figcaption>'
                      f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(D.PRZEDMIOTY[p][0])}, {esc(ten)}: {esc(opis_)}" focusable="false">'
                      + "".join(el) + "</svg></figure>")
    return (f'<div class="wyk"><p class="wk-t">{esc(podpis)}</p><div class="wk-g">{"".join(panele)}</div>'
            f'<p class="wk-leg"><span class="wk-l-o">{esc(ten)}, kolejne lata</span><span class="wk-l-pl">średnia w Polsce</span></p></div>')


def bar(x, cls=""):
    """Pasek wartości 0–100 % (SVG, bez stylów inline)."""
    if x is None:
        return ""
    w = max(0.0, min(100.0, x))
    return (f'<svg class="bar{(" " + cls) if cls else ""}" viewBox="0 0 100 6" preserveAspectRatio="none" aria-hidden="true" '
            f'focusable="false"><rect class="bar-t" width="100" height="6"/><rect class="bar-f" width="{w:.1f}" height="6"/></svg>')


# ----------------------------------------------------------------- model

class Model:
    def __init__(self, d):
        self.d = d
        self.gm = gm = d.gm
        self.rok = d.rok
        self.lata = d.lata
        self.jedn = D.policz_jednostki(d)
        self.kraj = {rok: {p: v["sr"] for p, v in prz.items()} for rok, prz in self.jedn.get("kraj", {}).items()}
        for s in d.szkoly:
            s["oc"] = O.oblicz(s, d.wyniki.get(s["rspo"]), self.kraj, d.lata)
        O.przelicz(d.szkoly)
        self.by_g = defaultdict(list)
        self.dz_g = defaultdict(lambda: defaultdict(list))
        self.by_woj = defaultdict(list)
        self.by_pow = defaultdict(list)
        for s in d.szkoly:
            self.by_g[s["t7"]].append(s)
            if s.get("dz") and s["t7"][:4] + "011" == s["t7"] and any(k[:4] == s["t7"][:4] for k in R.DZIELNICE):
                self.dz_g[s["t7"]][s["dz"]].append(s)
            self.by_woj[s["t7"][:2]].append(s)
            self.by_pow[s["t7"][:4]].append(s)
        self.m_pl = O.miejsca(d.szkoly)
        self.m_woj = {w: O.miejsca(l) for w, l in self.by_woj.items()}
        self.m_g = {t: O.miejsca(l) for t, l in self.by_g.items()}
        self.m_dz = {(t, dz): O.miejsca(l) for t, dd in self.dz_g.items() for dz, l in dd.items()}
        self.sciezka = {}
        uzyte = set()
        for s in d.szkoly:
            slug = R.ascii_slug(s["nazwa"])[:70].rstrip("-")
            if len(R.ascii_slug(s["nazwa"])) > 70:
                slug = slug.rsplit("-", 1)[0]
            p = f"/szkola/{s['rspo']}-{slug}/"
            if p in uzyte:
                raise SystemExit(f"Powtórzony adres szkoły {p}")
            uzyte.add(p)
            self.sciezka[s["rspo"]] = p
        self.bez_staninow = sorted({f"{rok}-{p}" for w in d.wyniki.values() for rok, prz in w.items() for p in prz
                                    if p in D.GLOWNE and p not in (d.staniny.get(rok) or {})})
        self.woj_slug = {w: R.ascii_slug(n) for w, n in gm.woj.items()}
        self.gmin_w_pow = defaultdict(int)
        for t in gm.g:
            self.gmin_w_pow[t[:4]] += 1
        self.n_ocen = sum(1 for s in d.szkoly if s["oc"]["t"] is not None)
        self._rk = {}
        self._sia = None
        self.geo = None   # build.py: informacja o data/geo.json (stan, źródło), gdy współrzędne są
        sl_g = {gm.g[t]["slug"] for t in self.by_g}
        for w, s in self.woj_slug.items():
            if s in sl_g:
                raise SystemExit(f"Adres województwa {s} koliduje z adresem gminy")

    # ------------------------------------------------------------- nazwy i adresy
    def g_nazwa(self, t7):
        return self.gm.g[t7]["name"]

    def g_forma(self, t7):
        """Nazwa gminy do nagłówków: miasto bez dopisku, gmina wiejska/miejsko-wiejska „gmina X”, powtórki z powiatem."""
        g = self.gm.g[t7]
        n = g["name"]
        if g["typ"] == "gmina miejska":
            out = n
        else:
            out = f"gmina {n}"
        if g["dup"] and g["typ"] != "gmina miejska":
            out += f" (powiat {self.gm.pow.get(t7[:4], '')})"
        elif g["dup"]:
            out += f" ({self.gm.pow.get(t7[:4], '')})" if g["pair"] or self.gm.pow.get(t7[:4], "").lower() != n.lower() else ""
        return out

    def g_url(self, t7):
        return f"/szkoly/{self.gm.g[t7]['slug']}/"

    def dz_url(self, t7, dz):
        return f"/szkoly/{self.gm.g[t7]['slug']}/{R.ascii_slug(dz)}/"

    def woj_url(self, w):
        return f"/szkoly/{self.woj_slug[w]}/"

    def woj_nazwa(self, w):
        return self.gm.woj[w]

    def adres(self, s):
        ul = " ".join(x for x in (s.get("ul"), s.get("nr")) if x)
        m = s["m"]
        if ul:
            return f"{ul}, {(s.get('kod') + ' ') if s.get('kod') else ''}{m}"
        return f"{m} {s.get('nr') or ''}".strip() + (f", {s['kod']}" if s.get("kod") else "")

    # ------------------------------------------------------------- współrzędne szkół (data/geo.json)
    def _siatka(self):
        if self._sia is None:
            self._sia = defaultdict(list)
            for s in self.d.szkoly:
                if s.get("lat") is not None:
                    self._sia[(int(s["lat"] / 0.05), int(s["lon"] / 0.05))].append(s)
        return self._sia

    def blisko(self, s, k=5):
        """k najbliższych szkół [(szkoła, km)] – siatka rozszerzana, aż k-ty jest pewny (jak w mapaprzedszkoli.pl)."""
        if s.get("lat") is None:
            return []
        sia = self._siatka()
        ci, cj = int(s["lat"] / 0.05), int(s["lon"] / 0.05)
        pewne = 0.05 * 111.32 * math.cos(math.radians(s["lat"]))   # km pewnie przeszukane na każdą komórkę promienia
        found = []
        for rad in (1, 2, 4, 8, 16):
            found = []
            for i in range(ci - rad, ci + rad + 1):
                for j in range(cj - rad, cj + rad + 1):
                    found += [(x, MK.odleglosc_km(s, x)) for x in sia.get((i, j), []) if x["rspo"] != s["rspo"]]
            found.sort(key=lambda xd: (xd[1], xd[0]["rspo"]))
            if len(found) >= k and found[k - 1][1] <= rad * pewne:
                break
        return found[:k]

    def mapa_listy(self, szkoly, nazwa):
        """Mapa z ulicami na stronie gminy albo dzielnicy (szkoły ze współrzędnymi z data/geo.json)."""
        pts = [MK.punkt(s, self.sciezka[s["rspo"]]) for s in szkoly if s.get("lat") is not None]
        if not pts:
            return ""
        bez = len(szkoly) - len(pts)
        uw = f" Bez położenia na mapie: {szk(bez)} (usługa adresowa GUGiK nie znalazła adresu)." if bez else ""
        return ('<section class="sec om-sec" aria-labelledby="om-h"><h2 id="om-h">Na mapie</h2>'
                + MK.mapa_osm(pts, f"Mapa: szkoły podstawowe – {nazwa}")
                + f'<p class="note">Położenie według adresu z rejestru RSPO (usługa adresowa GUGiK).{uw}</p></section>')

    def mapa_okolicy(self, s, bl):
        """Strona szkoły: ta szkoła i inne w promieniu 2 km (gdy mniej niż 3 – 5 km), najwyżej 25 najbliższych."""
        if s.get("lat") is None:
            return ""
        rad = 2 if sum(1 for _, x in bl if x <= 2) >= 3 else 5
        okolica = [(x, km) for x, km in bl if km <= rad]
        pts = [MK.punkt(s, self.sciezka[s["rspo"]], ten=True)] + [MK.punkt(x, self.sciezka[x["rspo"]], km=km) for x, km in okolica]
        if okolica:
            ile = f"{len(okolica)} najbliższych szkół" if len(okolica) >= 25 else szk(len(okolica))
            h, nota = f"Inne szkoły w promieniu {rad} km", f"{ile.capitalize()} w promieniu {rad} km."
        else:
            pts += [MK.punkt(x, self.sciezka[x["rspo"]], km=km) for x, km in bl[:5]]
            h, nota = "Najbliższe szkoły na mapie", f"W promieniu {rad} km nie ma innej szkoły podstawowej z rejestru."
        return ('<section class="sec om-sec" aria-labelledby="om-h"><h2 id="om-h">' + esc(h) + "</h2>"
                + MK.mapa_osm(pts, f"Mapa: {s['nazwa']} i inne szkoły w promieniu {rad} km", klasa="omap-p",
                              krag=(round(s["lat"], 5), round(s["lon"], 5), rad) if okolica else None)
                + f'<p class="note">{nota} Położenie według adresu z rejestru RSPO (usługa adresowa GUGiK).</p></section>')

    def najblizsze_html(self, s, bl):
        """„Najbliższe szkoły”: 5 najbliższych z odległością, oceną i przyciskiem porównania z tą szkołą."""
        if not bl:
            return ""
        li = []
        for x, km in bl[:5]:
            oc = x["oc"]["t"]
            li.append(f'<li class="nb-k"><p class="nb-d"><b>{km_txt(km)}</b></p><div class="nb-b">'
                      f'<h3 class="rk-n"><a href="{self.sciezka[x["rspo"]]}">{esc(x["nazwa"])}</a></h3>'
                      f'<p class="rk-a">{esc(self.adres(x))}</p><p class="rk-t">{self.flagi(x)}</p></div>'
                      f'<div class="nb-o">{ocena_znak(oc) if oc is not None else "<span class=bd>bez oceny</span>"}'
                      f'<a class="nb-por" href="/porownaj/?id={s["rspo"]},{x["rspo"]}">Porównaj z tą szkołą</a></div></li>')
        return ('<section class="sec" aria-labelledby="nb-h"><h2 id="nb-h">Szkoły w pobliżu</h2>'
                + legenda_paska([x for x, _ in bl[:5]]) + '<ol class="nb-l">' + "".join(li) + '</ol><p class="note">Odległość w linii prostej, według adresów z rejestru RSPO.</p></section>')

    def zasieg_wojewodztw(self):
        """Prostokąt [min szer., min dł., max szer., max dł.] szkół ze współrzędnymi w każdym województwie (zaokrąglony
        na zewnątrz). /szukaj-najblizej/ wczytuje plik województwa, gdy prostokąt leży w promieniu."""
        out = {}
        for w, l in self.by_woj.items():
            pts = [s for s in l if s.get("lat") is not None]
            if pts:
                out[w] = [math.floor(min(s["lat"] for s in pts) * 1000) / 1000, math.floor(min(s["lon"] for s in pts) * 1000) / 1000,
                          math.ceil(max(s["lat"] for s in pts) * 1000) / 1000, math.ceil(max(s["lon"] for s in pts) * 1000) / 1000]
        return out

    def jedn_w(self, k, rok, p):
        v = ((self.jedn.get(k) or {}).get(rok) or {}).get(p)
        return v

    def stanin(self, rok, p, wyn):
        if not wyn or wyn[0] < O.PROG_PRZEDMIOT:
            return None
        return self.d.stanin(rok, p, wyn[1])

    def wyn(self, s, rok=None):
        return (self.d.wyniki.get(s["rspo"]) or {}).get(rok or self.rok) or {}

    def lata_txt(self):
        lo = O.lata_oceny(self.lata)
        return f"{lo[0][0]}–{lo[-1][0]}" if len(lo) > 1 else (str(lo[0][0]) if lo else "")

    # ------------------------------------------------------------- elementy list
    def flagi(self, s):
        out = ['<span class="bd">' + ("publiczna" if s["pub"] else "niepubliczna") + "</span>"]
        if s.get("spec"):
            out.append('<span class="bd">specjalna</span>')
        if s.get("dorosli"):
            out.append('<span class="bd">dla dorosłych</span>')
        if s["oc"]["malo"]:
            out.append('<span class="bd bd-uw" title="Średnio mniej niż 15 zdających na rok: wynik mocniej zmienia się z roku na rok">mało zdających</span>')
        if s["oc"]["jeden_rok"]:
            out.append('<span class="bd bd-uw" title="Ocena z wyników jednego roku">wyniki z 1 roku</span>')
        return "".join(out)

    def mini_wyniki(self, s):
        w = self.wyn(s)
        if not w:
            return '<p class="rk-bw">brak wyników z ' + str(self.rok) + "</p>"
        out = []
        for p in D.GLOWNE:
            v = w.get(p)
            if not v:
                continue
            st = self.stanin(self.rok, p, v)
            out.append(f'<li><span class="rk-p">{D.PRZEDMIOTY[p][1]}</span><b>{proc(v[1])}</b>{stanin_chip(st)}</li>')
        n = (w.get("pol") or [0])[0]
        return f'<ul class="rk-w">{"".join(out)}</ul><p class="rk-nz">{odm(n, "zdający", "zdających", "zdających")} w {self.rok}</p>'

    def wiersz(self, s, miejsce=None, kontekst_dz=False):
        dz = f'<span class="rk-dz">{esc(s["dz"])}</span>' if s.get("dz") and not kontekst_dz else ""
        mm = f'<span class="rk-m" aria-label="miejsce {miejsce}">{miejsce}</span>' if miejsce else '<span class="rk-m rk-m0" aria-hidden="true">–</span>'
        powod = ""
        if s["oc"]["t"] is None:
            powod = f'<p class="rk-pw">{esc(s["oc"]["powod"])}</p>'
        return (f'<li class="rk" id="s{s["rspo"]}">{mm}<div class="rk-b"><h3 class="rk-n"><a href="{self.sciezka[s["rspo"]]}">'
                f'{esc(s["nazwa"])}</a></h3><p class="rk-a">{esc(self.adres(s))}{dz}</p><p class="rk-t">{self.flagi(s)}</p>{powod}</div>'
                f'<div class="rk-d">{self.mini_wyniki(s) if s["oc"]["t"] is not None or self.wyn(s) else ""}</div>'
                f'<div class="rk-o">{ocena_znak(s["oc"]["t"])}<button type="button" class="por-b" data-por="{s["rspo"]}" '
                f'data-por-w="{s["t7"][:2]}" hidden></button></div></li>')

    def lista_rankingu(self, szkoly, miejsca, kontekst_dz=False, limit=None):
        rk = O.ranking(szkoly)
        if limit:
            rk = rk[:limit]
        h = ""
        if rk:
            h += legenda_paska([x for _, x in rk])
            h += '<ol class="rk-l">' + "".join(self.wiersz(s, m, kontekst_dz) for m, s in rk) + "</ol>"
        return h

    def podium(self, szkoly, opis_):
        """Trzy pierwsze miejsca rankingu jako karty (na stronach rankingów), z przyciskiem porównania całej trójki."""
        rk = O.ranking(szkoly)[:3]
        if len(rk) < 3:
            return ""
        li = "".join(
            f'<li class="pd pd{i + 1}"><span class="pd-m" aria-hidden="true">{m}</span>{ocena_znak(x["oc"]["t"])}'
            f'<a class="pd-n" href="{self.sciezka[x["rspo"]]}"><span class="sr">{m}. miejsce: </span>{esc(x["nazwa"])}</a>'
            f'<span class="pd-g">{esc(x["m"])}{(", " + esc(x["dz"])) if x.get("dz") else ""}</span></li>'
            for i, (m, x) in enumerate(rk))
        por = ",".join(str(x["rspo"]) for _, x in rk)
        return (f'<section class="pd-s" aria-label="{esc(opis_)}"><ol class="pd-l">{li}</ol>'
                f'<p class="pd-a"><a class="btn btn-j" href="/porownaj/?id={por}">{ic("porownaj")}Porównaj pierwszą trójkę</a></p></section>')

    def lista_bez_oceny(self, szkoly, kontekst_dz=False):
        bez = sorted((s for s in szkoly if s["oc"]["t"] is None), key=lambda s: R.pl_key(s["nazwa"]))
        if not bez:
            return ""
        return ('<section class="sec" aria-labelledby="bez-h"><h2 id="bez-h">Bez oceny: ' + szk(len(bez)) + "</h2>"
                '<p class="note">Szkoły specjalne i dla dorosłych, szkoły bez wyników egzaminu i takie, w których zdawało za mało uczniów, '
                'żeby uczciwie je porównać. <a href="/jak-liczymy-ocene/#bez-oceny">Zasady</a></p>'
                '<ul class="rk-l rk-l0">' + "".join(self.wiersz(s, None, kontekst_dz) for s in bez) + "</ul></section>")

    # ------------------------------------------------------------- tabela „na tle”
    def tabela_tla(self, wiersze, rok, podpis):
        """wiersze: [(nazwa, klucz jednostki albo słownik wyników szkoły, wyróżnić)]."""
        prz = [p for p in D.GLOWNE if any(self._wartosc(x, rok, p) for _, x, _ in wiersze)]
        if not prz:
            return ""
        th = "".join(f'<th scope="col">{D.PRZEDMIOTY[p][1]}</th>' for p in prz)
        rows = []
        liczone = False
        for nazwa, x, wyr in wiersze:
            cells = []
            for p in prz:
                v = self._wartosc(x, rok, p)
                if v is None:
                    cells.append('<td class="nb">–</td>')
                    continue
                gw = ""
                if isinstance(x, str) and v.get("liczone") and x != "kraj":
                    gw = '<span class="gw" title="liczone z wyników szkół">*</span>'
                    liczone = True
                cells.append(f'<td><span class="tt-v">{proc(v["sr"])}{gw}</span>{bar(v["sr"], "bar-w" if wyr else "")}</td>')
            kl = ' class="tt-wyr"' if wyr else ""
            rows.append(f'<tr{kl}><th scope="row">{nazwa}</th>{"".join(cells)}</tr>')
        przyp = ('<p class="note">* Średnia ważona liczbą zdających ze szkół w naszych danych (bez szkół, w których zdawało mniej niż 5 '
                 'uczniów). Oficjalny wynik jednostki może się nieznacznie różnić.</p>') if liczone else ""
        return (f'<div class="tt-w"><table class="tt"><caption>{podpis}</caption><thead><tr><th scope="col">Średni wynik</th>{th}</tr></thead>'
                f'<tbody>{"".join(rows)}</tbody></table></div>{przyp}')

    def _wartosc(self, x, rok, p):
        if isinstance(x, str):
            return self.jedn_w(x, rok, p)
        v = ((x or {}).get(rok) or {}).get(p)
        return {"sr": v[1], "n": v[0]} if v else None

    def tla_jednostki(self, t7, dz=None):
        out = []
        if dz:
            out.append((f"{esc(dz)} (dzielnica)", f"d{t7}:{dz}", True))
        out.append((esc(self.g_forma(t7)), "g" + t7, not dz))
        if self.gmin_w_pow[t7[:4]] > 1:   # miasto na prawach powiatu: powiat = gmina, bez powtórki
            out.append((f"powiat {esc(self.gm.pow.get(t7[:4], ''))}", "p" + t7[:4], False))
        out.append((f"województwo {esc(self.woj_nazwa(t7[:2]))}", "w" + t7[:2], False))
        out.append(("Polska", "kraj", False))
        return out

    # ------------------------------------------------------------- strona szkoły
    def strona_szkoly(self, s):
        d, rok = self.d, self.rok
        t7, w = s["t7"], s["t7"][:2]
        oc = s["oc"]
        wy = d.wyniki.get(s["rspo"]) or {}
        g_nazwa = self.g_forma(t7)
        crumbs = [["Szkoły podstawowe", "/szkoly/"], [f"woj. {self.woj_nazwa(w)}", self.woj_url(w)],
                  [self.g_nazwa(t7), self.g_url(t7)]]
        if s.get("dz") and s["dz"] in self.dz_g.get(t7, {}):
            crumbs.append([s["dz"], self.dz_url(t7, s["dz"])])
        crumbs.append([s["nazwa"], self.sciezka[s["rspo"]]])
        # nagłówek
        h = ['<div class="wrap">', '<div class="sz-hero">', '<header class="sz-h">', f'<h1>{esc(s["nazwa"])}</h1>',
             f'<p class="sz-a">{ic("mapa")}<span>{esc(self.adres(s))}'
             + (f', {esc(s["dz"])}' if s.get("dz") else "")
             + (f', {esc(g_nazwa)}' if R.fold(g_nazwa) != R.fold(s["m"]) else "") + '</span></p>',
             f'<p class="rk-t">{self.flagi(s)}' + (f'<span class="bd">organ: {esc(s["organ"])}</span>' if s.get("organ") else "")
             + ('<span class="bd">w zespole szkół</span>' if s.get("zespol") == "zespol" else "") + "</p>", "</header>"]
        # ocena i miejsca
        mp = []
        if oc["t"] is not None:
            for nazwa, mm, url in ((esc(g_nazwa), self.m_g[t7].get(s["rspo"]), self.g_url(t7)),
                                   (f"woj. {esc(self.woj_nazwa(w))}", self.m_woj[w].get(s["rspo"]), f"/ranking/{self.woj_slug[w]}/"),
                                   ("Polska", self.m_pl.get(s["rspo"]), "/ranking/")):
                if mm:
                    mp.append(f'<li><b>{liczba(mm[0])}.</b> <span>z {liczba(mm[1])}</span><a href="{url}">{nazwa}</a></li>')
            uw = []
            if oc["malo"]:
                uw.append(f'Średnio mniej niż {O.MALO} zdających na rok: przy małej liczbie uczniów wynik mocno zmienia się z roku na rok, '
                          'dlatego w ocenie przyciągamy go do średniej krajowej.')
            if oc["jeden_rok"]:
                uw.append("Ocena z wyników jednego roku. Pewniejsza będzie po kolejnym egzaminie.")
            h.append('<section class="sz-oc" aria-labelledby="oc-h"><div class="sz-oc-z">'
                     f'<h2 id="oc-h" class="sr">Ocena i miejsce w rankingu</h2>{ocena_znak(oc["t"], True)}'
                     f'<p class="sz-oc-o">Ocena wyników egzaminu z lat {self.lata_txt()} na tle Polski. '
                     f'<a href="/jak-liczymy-ocene/">Jak liczymy</a>'
                     + (f'<span class="sz-pasek">„Z paskiem”: ocena 9,0 i wyżej – jak czerwony pasek na świadectwie.</span>' if oc["t"] >= 90 else "")
                     + '</p></div>'
                     f'<ul class="sz-mp">{"".join(mp)}</ul>'
                     + ("".join(f'<p class="uwaga-m">{ic("info")}<span>{u}</span></p>' for u in uw)) + "</section>")
        else:
            h.append(f'<section class="sz-oc sz-oc0"><h2 class="sr">Ocena</h2>{ocena_znak(None, True)}<p>{esc(oc["powod"])}</p></section>')
        h.append("</div>")   # .sz-hero
        # wyniki ostatniego roku
        wr = wy.get(rok) or {}
        if wr:
            rows = []
            for p in [p for p in D.PRZEDMIOTY if p in wr]:
                n, sr = wr[p]
                st = self.stanin(rok, p, wr[p])
                kraj = self.kraj.get(rok, {}).get(p)
                roz = f'<span class="wy-k">Polska {proc(kraj)}</span>' if kraj is not None else ""
                lin = linijka(st) if p in D.GLOWNE and n >= O.PROG_PRZEDMIOT else (
                    '<span class="lin lin-brak">za mało zdających, żeby podać stanin</span>' if n < O.PROG_PRZEDMIOT else
                    '<span class="lin lin-brak">stanin pokazujemy dla polskiego, matematyki i angielskiego</span>')
                rows.append(f'<li class="wy"><h3 class="wy-p">{D.PRZEDMIOTY[p][0]}</h3><p class="wy-v"><b>{proc(sr)}</b>{roz}</p>'
                            f'<div class="wy-lin">{lin}</div><p class="wy-n">{odm(n, "zdający", "zdających", "zdających")}</p></li>')
            h.append(f'<section class="sec" aria-labelledby="wy-h"><h2 id="wy-h">Wyniki egzaminu ósmoklasisty {rok}</h2>'
                     f'<p class="note">Średni wynik uczniów szkoły w procentach i <a href="/jak-liczymy-ocene/#staniny">stanin</a>, '
                     f'czyli miejsce na dziewięciostopniowej skali wyników szkół z tabel CKE (5 to wynik średni).</p>'
                     f'<ul class="wy-l">{"".join(rows)}</ul></section>')
            dz = s["dz"] if s.get("dz") and s["dz"] in self.dz_g.get(t7, {}) else None
            tlo = [(f"Ta szkoła", wy, True)] + [(n_, k_, False) for n_, k_, _ in self.tla_jednostki(t7, dz)]
            h.append('<section class="sec" aria-labelledby="tlo-h"><h2 id="tlo-h">Na tle gminy, powiatu i województwa</h2>'
                     + self.tabela_tla(tlo, rok, f"Średnie wyniki egzaminu ósmoklasisty {rok}") + "</section>")
        # lata
        if wy:
            lata = sorted(wy)
            prz = [p for p in D.GLOWNE if any(p in wy[r] for r in lata)]
            th = "".join(f'<th scope="col">{D.PRZEDMIOTY[p][1]}</th>' for p in prz)
            rows = []
            for r in reversed(lata):
                cells = []
                for p in prz:
                    v = wy[r].get(p)
                    if not v:
                        cells.append('<td class="nb">–</td>')
                        continue
                    st = self.stanin(r, p, v)
                    cells.append(f'<td><span class="tt-v">{proc(v[1])}</span>{stanin_chip(st)}<span class="tt-n">{liczba(v[0])} zd.</span></td>')
                rows.append(f'<tr><th scope="row">{r}</th>{"".join(cells)}</tr>')
            h.append('<section class="sec" aria-labelledby="lata-h"><h2 id="lata-h">Wyniki w kolejnych latach</h2>'
                     + wykres_lat(wy, self.kraj, "Średni wynik szkoły w procentach", lata) +
                     f'<div class="tt-w"><table class="tt tt-lata"><caption>Średni wynik szkoły, stanin i liczba zdających (zd.)</caption>'
                     f'<thead><tr><th scope="col">Rok</th>{th}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
                     + self.wyliczenie(s) + "</section>")
        # rejestr
        dl = [("Numer RSPO", str(s["rspo"])), ("Nazwa w rejestrze", esc(s.get("rejestr") or s["nazwa"])),
              ("Typ", "szkoła podstawowa" if s["typ"] == "sp" else "liceum ogólnokształcące"),
              ("Publiczna", "tak" if s["pub"] else "nie (szkoła niepubliczna)")]
        if s.get("organ"):
            dl.append(("Organ prowadzący (rodzaj)", esc(s["organ"])))
        if s.get("uczniowie"):
            dl.append(("Liczba uczniów", liczba(s["uczniowie"])))
        if s.get("zal"):
            dl.append(("Data założenia", esc(s["zal"][:4] if len(s["zal"]) >= 4 else s["zal"])))
        dl.append(("Adres", esc(self.adres(s))))
        if s.get("tel"):
            dl.append(("Telefon", ", ".join(f'<a href="tel:{t["tel"]}">{esc(t["pokaz"])}</a>' for t in s["tel"])))
        if s.get("email"):
            dl.append(("E-mail", f'<a href="mailto:{esc(s["email"])}">{esc(s["email"])}</a>'))
        if s.get("www"):
            dl.append(("Strona szkoły", f'<a href="{esc(s["www"]["url"])}" rel="nofollow noopener">{esc(s["www"]["pokaz"])}</a>'))
        h.append('<section class="sec" aria-labelledby="rej-h"><h2 id="rej-h">Dane z rejestru szkół (RSPO)</h2><dl class="rej">'
                 + "".join(f"<dt>{a}</dt><dd>{b}</dd>" for a, b in dl) + "</dl>"
                 f'<p class="note">Stan rejestru: {R.data_pl(d.stan_rspo) if d.stan_rspo else "brak daty"}. Nie publikujemy imion i nazwisk dyrektorów.</p></section>')
        # akcje
        ak = [f'<button type="button" class="btn por-b por-b-d" data-por="{s["rspo"]}" data-por-w="{w}" hidden>Dodaj do porównania</button>']
        if s.get("lat") is not None:
            ak.append(f'<a class="btn btn-j" href="/szukaj-najblizej/#p={s["lat"]:.3f},{s["lon"]:.3f}&amp;r=2">{ic("cel")}Szkoły w promieniu 2 km</a>')
            ak.append(f'<a class="btn btn-j" href="https://www.openstreetmap.org/?mlat={s["lat"]:.5f}&amp;mlon={s["lon"]:.5f}#map=17/{s["lat"]:.5f}/{s["lon"]:.5f}" rel="nofollow noopener">{ic("mapa")}Mapa</a>')
        else:
            q = esc(f"{s.get('ul') or ''} {s.get('nr') or ''}, {s['m']}".strip(", "))
            ak.append(f'<a class="btn btn-j" href="https://www.openstreetmap.org/search?query={q}" rel="nofollow noopener">{ic("mapa")}Mapa</a>')
        # najbliższe szkoły i mapa okolicy (gdy są współrzędne z data/geo.json)
        bl = self.blisko(s, 25)
        # „Porównaj z sąsiednią szkołą”: najbliższa (ze współrzędnymi) albo najlepsza w gminie
        sasiad = next((x for x, _ in bl if x["oc"]["t"] is not None), None)
        if not sasiad:
            sasiad = next((x for _, x in O.ranking(self.by_g[t7])[:2] if x["rspo"] != s["rspo"]), None)
        if sasiad:
            ak.insert(1, f'<a class="btn btn-j" href="/porownaj/?id={s["rspo"]},{sasiad["rspo"]}">{ic("porownaj")}'
                         f'{"Porównaj z najbliższą szkołą" if bl and sasiad is bl[0][0] else "Porównaj z sąsiednią szkołą"}</a>')
        h.append('<p class="akcje">' + "".join(ak) + "</p>")
        h.append(self.najblizsze_html(s, bl))
        mapa_ok = self.mapa_okolicy(s, bl)
        h.append(mapa_ok)
        # inne szkoły
        grupa = self.dz_g[t7][s["dz"]] if s.get("dz") and s["dz"] in self.dz_g.get(t7, {}) else self.by_g[t7]
        miejsce_g = s.get("dz") and s["dz"] in self.dz_g.get(t7, {})
        kl = (t7, s["dz"] if miejsce_g else None)
        if kl not in self._rk:
            self._rk[kl] = O.ranking(grupa)[:6]
        juz = {x["rspo"] for x, _ in (bl or [])[:5]}   # bez szkół z listy „Najbliższe szkoły” wyżej
        inne = [(m_, x) for m_, x in self._rk[kl] if x["rspo"] != s["rspo"] and x["rspo"] not in juz][:3]
        if inne:
            gdzie = f"w dzielnicy {esc(s['dz'])}" if miejsce_g else f"– {esc(g_nazwa)}"
            url = self.dz_url(t7, s["dz"]) if miejsce_g else self.g_url(t7)
            h.append(f'<section class="sec" aria-labelledby="inne-h"><h2 id="inne-h">Inne szkoły {gdzie}</h2>'
                     + legenda_paska([x for _, x in inne]) + '<ol class="rk-l rk-l-m">' + "".join(self.wiersz(x, m_) for m_, x in inne) + "</ol>"
                     f'<p><a class="btn btn-j" href="{url}">{ic("lista")}Cały ranking ({szk(len(grupa))})</a></p></section>')
        zt = [("ranking", self.g_url(t7), f"Ranking szkół – {g_nazwa}", f"{szk(len(self.by_g[t7]))} według wyników egzaminu"),
              ("wykres", f"/ranking/{self.woj_slug[w]}/", f"Ranking województwa {self.woj_nazwa(w)}", "100 najlepszych szkół w województwie"),
              ("cel", f"/szukaj-najblizej/#p={s['lat']:.3f},{s['lon']:.3f}&amp;r=2" if s.get("lat") is not None else "/szukaj-najblizej/",
               "Szkoły najbliżej", "Szkoły w promieniu od adresu z oceną i mapą"),
              ("ksiazka", "/poradniki/jak-wybrac-szkole-podstawowa/", "Jak wybrać szkołę podstawową", "Na co patrzeć w wynikach egzaminu")]
        h.append(kafle_dalej(zt))
        h.append(self.odznaka(s))
        h.append("</div>")
        # meta
        tytul_s = self.tytul_szkoly(s)
        wr_txt = ", ".join(f"{D.PRZEDMIOTY[p][1]} {proc(wr[p][1])}" for p in D.GLOWNE if p in wr)
        mg = self.m_g[t7].get(s["rspo"])
        pierwsze = f"{s['nazwa']}, {self.adres(s)}."
        if len(pierwsze) > 150:
            pierwsze = f"{s['nazwa']}, {s['m']}."
        if len(pierwsze) > 150:
            pierwsze = s["nazwa"][:125 - len(s["m"])].rsplit(" ", 1)[0] + f"…, {s['m']}, RSPO {s['rspo']}."
        opis_s = opis(pierwsze,
                      f"Wyniki egzaminu ósmoklasisty {rok}: {wr_txt}." if wr_txt else "",
                      f"Ocena {O.fmt(oc['t'])}/10, {mg[0]}. miejsce z {mg[1]} w gminie." if oc["t"] is not None and mg else "",
                      "Porównanie z gminą, powiatem i województwem.")
        ld = {"@context": "https://schema.org", "@type": "ElementarySchool" if s["typ"] == "sp" else "HighSchool",
              "name": s["nazwa"], "identifier": f"RSPO {s['rspo']}",
              "address": {"@type": "PostalAddress", "streetAddress": " ".join(x for x in (s.get("ul"), s.get("nr")) if x) or None,
                          "postalCode": s.get("kod") or None, "addressLocality": s["m"], "addressCountry": "PL"}}
        ld["address"] = {k: v for k, v in ld["address"].items() if v}
        if s.get("tel"):
            ld["telephone"] = s["tel"][0]["tel"]
        if s.get("www"):
            ld["sameAs"] = s["www"]["url"]
        if s.get("lat") is not None:
            ld["geo"] = {"@type": "GeoCoordinates", "latitude": s["lat"], "longitude": s["lon"]}
        # 18.12.2026 (po spadku w Google 14.12): szkoła bez wyników egzaminu ma na stronie tylko dane z RSPO,
        # takie same jak w rejestrze i w innych katalogach – noindex (strona działa, jest w listach i na mapie)
        return {"path": self.sciezka[s["rspo"]], "title": tytul_s, "description": opis_s, "crumbs": crumbs, "kind": "szkola",
                "noindex": not wy,
                "content": "\n".join(h), "jsonld": [ld], "scripts": ["porownaj.js"] + (["mapa.js"] if mapa_ok else []), "dzial": ""}

    def wyliczenie(self, s):
        oc = s["oc"]
        if oc["W"] is None or not oc["lata"]:
            return ""
        rows = []
        for y in oc["lata"]:
            for i, x in enumerate(y["przedmioty"]):
                rok_c = f'<th scope="rowgroup" rowspan="{len(y["przedmioty"])}">{y["rok"]}<span class="tt-n">waga {y["waga"]}</span></th>' if i == 0 else ""
                wyn_c = f'<td rowspan="{len(y["przedmioty"])}" class="wl-r"><b>{O.pp(y["wynik"])}</b></td>' if i == 0 else ""
                rows.append(f'<tr>{rok_c}<td>{D.PRZEDMIOTY[x["p"]][1]}</td><td>{proc(x["sr"])}</td><td>{proc(x["P"])}</td>'
                            f'<td>{O.pp(x["d"])}</td><td>{liczba(x["n"])}</td><td>{O.pp(x["dk"])}</td>{wyn_c}</tr>')
        return ('<details class="wl"><summary>Jak policzyliśmy ocenę tej szkoły</summary>'
                '<p>Różnicę od średniej krajowej mnożymy przez n / (n + 10), gdzie n to liczba zdających. Wynik roku to średnia z przedmiotów, '
                'a wskaźnik szkoły to średnia lat z wagami 1, 2 i 3 (najnowszy rok liczy się najbardziej).</p>'
                '<div class="tt-w"><table class="tt tt-wl"><caption>Wyliczenie wskaźnika (punkty procentowe)</caption><thead><tr>'
                '<th scope="col">Rok</th><th scope="col">Przedmiot</th><th scope="col">Szkoła</th><th scope="col">Polska</th>'
                '<th scope="col">Różnica</th><th scope="col">Zdający</th><th scope="col">Po korekcie</th><th scope="col">Wynik roku</th>'
                f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
                f'<p>Wskaźnik szkoły: <b>{O.pp(oc["W"])} pkt proc.</b> Ocena {O.fmt(oc["t"])}/10 to miejsce tego wskaźnika wśród '
                f'{liczba(self.n_ocen)} ocenianych szkół w Polsce (1 + 9 × odsetek szkół z niższym wskaźnikiem).</p></details>')

    def odznaka(self, s):
        """Odznaka do wklejenia na stronę szkoły: ocena wyników egzaminu + link do tej strony (zwykły link, bez obrazków i skryptów)."""
        t = (s.get("oc") or {}).get("t")
        sciezka = self.sciezka.get(s["rspo"])
        if t is None or not sciezka:
            return ""
        oc = O.fmt(t)
        napis = f"Ocena wyników egzaminu {oc}/10" + (" – z paskiem" if t >= 90 else "") + " · szkolywokolicy.pl"
        kod = (f'<a href="{SITE}{sciezka}" style="display:inline-block;padding:8px 14px;border:2px solid #1d3b6a;border-radius:12px;'
               f'font:600 14px/1.3 Arial,sans-serif;color:#1d3b6a;background:#fff;text-decoration:none">{napis}</a>')
        return ('<section class="sec"><details class="odz"><summary>Odznaka na stronę szkoły</summary>'
                '<p>Wklej ten kod na stronę szkoły: pokaże ocenę wyników egzaminu ósmoklasisty na tle Polski i link do tej strony z wynikami.</p>'
                f'<p class="odz-pod"><span class="odz-b">{esc(napis)}</span></p>'
                f'<textarea class="odz-k" readonly rows="4" aria-label="Kod odznaki do wklejenia">{esc(kod)}</textarea></details></section>')

    def tytul_szkoly(self, s):
        n = s["nazwa"]
        rdzen = n.split(" im. ")[0].split(" imienia ")[0].strip()
        m = s["m"]
        # miejscowość sprawdzamy w tej wersji nazwy, która trafia do tytułu: „Szkoła Podstawowa nr 9 im. … w Kaliszu”
        # skrócona do „Szkoła Podstawowa nr 9” gubi Kalisz, więc wtedy dopisujemy „, Kalisz” (ludzie szukają „sp 9 kalisz”)
        def miejsce(txt):
            z_m = R.fold(m) in R.fold(txt) or (s.get("dz") and R.fold(s["dz"]) in R.fold(txt))
            return "" if z_m else f", {m}"
        krot = rdzen.replace("Szkoła Podstawowa", "SP").replace("Publiczna SP", "PSP")
        # dopiski jak w żłobkach: to, czego szuka rodzic (ranking, wyniki z bieżącego roku) – tylko gdy strona to pokazuje
        ma_oc = s["oc"].get("t") is not None
        ma_rok = bool((self.d.wyniki.get(s["rspo"]) or {}).get(self.rok))
        r = self.rok
        ogony = ([f" – ranking i wyniki egzaminu {r}", f" – wyniki egzaminu {r}, ranking", f" – ranking, wyniki E8 {r}"] if ma_oc and ma_rok else
                 [" – ranking i wyniki egzaminu", " – ranking, wyniki egzaminu"] if ma_oc else [])
        ogony += [f" – wyniki egzaminu {r}"] if ma_rok else []
        ogony += [" – wyniki egzaminu", " – wyniki"]
        kand = [f"{x}{miejsce(x)}{o}" for x in (n, rdzen) for o in ogony[:3]]
        kand += [f"{n}{miejsce(n)} – wyniki egzaminu", f"{n}{miejsce(n)}", f"{rdzen}{miejsce(rdzen)} – wyniki egzaminu",
                 f"{rdzen}{miejsce(rdzen)} – wyniki", f"{rdzen}{miejsce(rdzen)}", f"{krot}{miejsce(krot)} – wyniki egzaminu", f"{krot}{miejsce(krot)}"]
        for t in kand:
            if len(t) <= 60 and t not in self._tytuly:
                self._tytuly.add(t)
                return t
        for t in kand:
            t2 = f"{t} (RSPO {s['rspo']})"
            if len(t2) <= 60 and t2 not in self._tytuly:
                self._tytuly.add(t2)
                return t2
        cut = krot[:60 - len(f", {m}") - 14].rstrip()
        t = f"{cut}…{miejsce(cut)} RSPO {s['rspo']}"
        self._tytuly.add(t)
        return t

    _tytuly = set()

    # ------------------------------------------------------------- gmina i dzielnica
    def podsumowanie(self, szkoly, klucz, nazwa):
        rok = self.rok
        n = len(szkoly)
        pub = sum(1 for s in szkoly if s["pub"])
        z_oc = sum(1 for s in szkoly if s["oc"]["t"] is not None)
        kafle = [f'<li><b>{liczba(n)}</b><span>{R.odmiana(n, "szkoła podstawowa", "szkoły podstawowe", "szkół podstawowych")}</span></li>',
                 f'<li><b>{liczba(pub)}</b><span>{R.odmiana(pub, "publiczna", "publiczne", "publicznych")}, {liczba(n - pub)} niepubl.</span></li>',
                 f'<li><b>{liczba(z_oc)}</b><span>z oceną z lat {self.lata_txt()}</span></li>']
        for p in ("pol", "mat"):
            v = self.jedn_w(klucz, rok, p)
            k = self.kraj.get(rok, {}).get(p)
            if v:
                kafle.append(f'<li><b>{proc(v["sr"])}</b><span>{D.PRZEDMIOTY[p][1]} {rok}'
                             + (f", Polska {proc(k)}" if k is not None else "") + "</span></li>")
        return f'<ul class="kafle-l" aria-label="{esc(nazwa)} w liczbach">{"".join(kafle)}</ul>'

    def faq_gminy(self, szkoly, nazwa_w):
        rk = O.ranking(szkoly)
        if not rk:
            return ""
        best = rk[0][1]
        q = []
        lid = ", ".join(f"{x['nazwa']} ({O.fmt(x['oc']['t'])})" for _, x in rk[1:3])
        q.append((f"Która szkoła podstawowa {nazwa_w} ma najlepsze wyniki egzaminu?",
                  f"Najwyższą ocenę wyników z lat {self.lata_txt()} ma {best['nazwa']}: {O.fmt(best['oc']['t'])}/10."
                  + (f" Dalej: {lid}." if lid else "") + " Ocena porównuje wyniki szkoły ze średnią krajową, z ostrożnością przy małej liczbie zdających."))
        npub = [x for _, x in rk if not x["pub"]]
        q.append((f"Ile jest szkół podstawowych {nazwa_w}?",
                  f"W rejestrze RSPO jest {szk(len(szkoly))}, w tym {liczba(sum(1 for s in szkoly if s['pub']))} publicznych. "
                  f"Ocenę ma {liczba(len(rk))}" + (f", w tym {liczba(len(npub))} niepublicznych." if npub else ".")))
        q.append(("Skąd są wyniki egzaminu ósmoklasisty?",
                  "Z oficjalnej Mapy wyników egzaminów Centrum Informatycznego Edukacji (dane CKE i okręgowych komisji "
                  "egzaminacyjnych). Wykaz szkół pochodzi z Rejestru Szkół i Placówek Oświatowych (RSPO)."))
        return ('<section class="sec faq-s" aria-labelledby="faq-h"><h2 id="faq-h">Pytania</h2>'
                + "".join(f'<details class="faq"><summary>{esc(a)}</summary><p>{esc(b)}</p></details>' for a, b in q) + "</section>")

    def strona_gminy(self, t7):
        szkoly = self.by_g[t7]
        g = self.gm.g[t7]
        forma = self.g_forma(t7)
        w = t7[:2]
        miasto = g["typ"] == "gmina miejska"
        h1 = f"Szkoły podstawowe – {forma}"
        dz = self.dz_g.get(t7, {})
        h = ['<div class="wrap">',
             self.hero_jednostki(szkoly, h1, f'Ranking {szk(len(szkoly))} według wyników egzaminu ósmoklasisty z lat {self.lata_txt()} '
                                 f'na tle Polski. Przy każdej szkole: wyniki z {self.rok}, stanin i liczba zdających.', "g" + t7, forma)]
        h.append(self.wykres_jednostki("g" + t7, forma))
        if dz:
            h.append('<nav class="chipy" aria-label="Dzielnice"><p>Dzielnice:</p><ul>' + "".join(
                f'<li><a href="{self.dz_url(t7, n)}">{esc(n)} <span>{len(l)}</span></a></li>'
                for n, l in sorted(dz.items(), key=lambda x: R.pl_key(x[0]))) + "</ul></nav>")
        h.append(f'<p class="najb-cta"><a class="btn" href="/szukaj-najblizej/">{ic("cel")}Szukaj najbliżej adresu</a>'
                 '<span>Pięć szkół z najlepszymi wynikami w promieniu od Twojego domu.</span></p>')
        h.append(self.chipy_kategorii(t7))
        h.append('<section class="sec" aria-labelledby="rk-h"><h2 id="rk-h">Ranking szkół</h2>'
                 + self.tabela_tla(self.tla_jednostki(t7), self.rok,
                                   f"Średnie wyniki egzaminu {self.rok}") + self.lista_rankingu(szkoly, self.m_g[t7]) + "</section>")
        h.append(self.lista_bez_oceny(szkoly))
        mapa_g = self.mapa_listy(szkoly, forma)
        h.append(mapa_g)
        h.append(self.faq_gminy(szkoly, "– " + forma if not miasto else f"w mieście {g['name']}"))
        h.append(self.zobacz_tez(t7, forma))
        sas = [t for t in self.by_g if t[:4] == t7[:4] and t != t7]
        if sas:
            h.append('<nav class="chipy" aria-label="Inne gminy w powiecie"><p>Inne gminy w powiecie '
                     f'{esc(self.gm.pow.get(t7[:4], ""))}:</p><ul>' + "".join(
                         f'<li><a href="{self.g_url(t)}">{esc(self.g_forma(t))} <span>{len(self.by_g[t])}</span></a></li>'
                         for t in sorted(sas, key=lambda t: R.pl_key(self.g_nazwa(t)))) + "</ul></nav>")
        h.append("</div>")
        name = g["name"]
        rok = self.rok
        if miasto and not g["dup"]:
            kand = [f"Ranking szkół podstawowych {name} {rok} – wyniki E8", f"Ranking szkół podstawowych {name} {rok}",
                    f"Szkoły podstawowe {name}: ranking {rok}", f"Szkoły podstawowe {name}"]
        else:
            gg = self.gm.g[t7]
            pw = self.gm.pow.get(t7[:4], "")
            w_g = f"w gminie {gg['name']}" if gg["typ"] != "gmina miejska" else f"w mieście {gg['name']}"
            dop = f" (pow. {pw})" if gg["dup"] else ""
            kand = [f"Szkoły podstawowe {w_g}{dop} – ranking {rok}, wyniki E8", f"Szkoły podstawowe {w_g}{dop} – ranking {rok}",
                    f"Szkoły podstawowe {'gm.' if gg['typ'] != 'gmina miejska' else 'w mieście'} {gg['name']}{f' ({pw})' if gg['dup'] else ''} – ranking {rok}",
                    f"Szkoły podstawowe – {forma}: ranking {rok}", f"Szkoły podstawowe – {forma}", f"Szkoły podst. – {forma}"]
        rk = O.ranking(szkoly)
        best = f"Najwyższa ocena: {rk[0][1]['nazwa']}." if rk else ""
        o = opis(f"Szkoły podstawowe – {forma}: ranking według wyników egzaminu ósmoklasisty {self.lata_txt()}.",
                 f"{szk(len(szkoly))}, wyniki z polskiego, matematyki i angielskiego, staniny." , best if len(best) < 70 else "")
        # plan 16.12.2026: gmina z mniej niż MIN_SZKOL_IDX szkołami ma noindex (adres działa, strona jest poza mapą strony)
        return {"path": self.g_url(t7), "title": tytul(*kand), "description": o, "kind": "gmina", "faq": True, "noindex": len(szkoly) < MIN_SZKOL_IDX,
                "crumbs": [["Szkoły podstawowe", "/szkoly/"], [f"woj. {self.woj_nazwa(w)}", self.woj_url(w)], [name, self.g_url(t7)]],
                "content": "\n".join(h), "scripts": ["porownaj.js"] + (["mapa.js"] if mapa_g else []), "dzial": ""}

    def hero_jednostki(self, szkoly, h1, lead, klucz, nazwa):
        """Nagłówek gminy (dzielnicy): tytuł, liczby i najwyżej oceniana szkoła z przyciskiem porównania trzech najlepszych."""
        rk = O.ranking(szkoly)[:3]
        naj = ""
        if rk:
            s = rk[0][1]
            por = ",".join(str(x["rspo"]) for _, x in rk)
            naj = (f'<aside class="gh-naj" aria-label="Najwyżej oceniana szkoła"><p class="gh-naj-t">Najwyższa ocena</p>'
                   f'<div class="gh-naj-g">{ocena_znak(s["oc"]["t"], True)}<div><a class="gh-naj-n" href="{self.sciezka[s["rspo"]]}">{esc(s["nazwa"])}</a>'
                   f'<span>{esc(self.adres(s))}</span></div></div>'
                   + (f'<a class="btn btn-j gh-por" href="/porownaj/?id={por}">{ic("porownaj")}Porównaj {len(rk)} najlepsze</a>' if len(rk) > 1 else "")
                   + "</aside>")
        return (f'<div class="g-hero"><header class="ph"><h1>{esc(h1)}</h1><p class="lead">{lead}</p></header>'
                f'{self.podsumowanie(szkoly, klucz, nazwa)}{naj}</div>')

    def wykres_jednostki(self, k, nazwa):
        """Wyniki gminy (dzielnicy) z kolejnych lat na tle Polski – wykres nad rankingiem."""
        j = self.jedn.get(k) or {}
        if not j:
            return ""
        return ('<section class="sec wyk-s" aria-label="Wyniki w kolejnych latach">'
                + wykres_lat(j, self.kraj, f"Średnie wyniki egzaminu ósmoklasisty – {nazwa}, lata {self.lata_txt()}", self.lata, ten=nazwa)
                + "</section>")

    def zobacz_tez(self, t7, forma):
        """„Zobacz też” z ikonami: ranking województwa, szukaj najbliżej, poradnik i ta sama gmina w naszych pozostałych
        serwisach (tylko gdy tamta strona istnieje)."""
        slug = self.gm.g[t7]["slug"]
        w = t7[:2]
        linki = [("wykres", f"/ranking/{self.woj_slug[w]}/", f"Ranking województwa {self.woj_nazwa(w)}", "Najwyżej oceniane szkoły w województwie"),
                 ("cel", "/szukaj-najblizej/", "Szkoły najbliżej adresu", "Pięć najlepszych w promieniu od domu, z mapą"),
                 ("ksiazka", "/poradniki/jak-wybrac-szkole-podstawowa/", "Jak wybrać szkołę podstawową", "Na co patrzeć w wynikach egzaminu")]
        linki += [(ikona, SIEC[cel][0].format(slug=slug), f"{tekst} – {forma}", opis_)
                  for cel, tekst, opis_, ikona in ZOBACZ if cel in SIEC and slug in SIEC[cel][1]]
        return kafle_dalej(linki)

    def strona_dzielnicy(self, t7, dz):
        szkoly = self.dz_g[t7][dz]
        miasto = self.g_nazwa(t7)
        w = t7[:2]
        h = ['<div class="wrap">',
             self.hero_jednostki(szkoly, f"Szkoły podstawowe – {dz} ({miasto})",
                                 f'Ranking {szk(len(szkoly))} w dzielnicy {esc(dz)} według wyników egzaminu ósmoklasisty z lat {self.lata_txt()}. '
                                 f'Miejsca w całym mieście są na stronie <a href="{self.g_url(t7)}">{esc(miasto)}</a>.', f"d{t7}:{dz}", dz),
             self.wykres_jednostki(f"d{t7}:{dz}", dz)]
        inne = sorted(self.dz_g[t7], key=R.pl_key)
        h.append('<nav class="chipy" aria-label="Dzielnice"><p>Dzielnice:</p><ul>' + "".join(
            f'<li><a href="{self.dz_url(t7, n)}"{AKT if n == dz else ""}>{esc(n)} <span>{len(self.dz_g[t7][n])}</span></a></li>'
            for n in inne) + "</ul></nav>")
        h.append(f'<p class="najb-cta"><a class="btn" href="/szukaj-najblizej/">{ic("cel")}Szukaj najbliżej adresu</a>'
                 '<span>Pięć szkół z najlepszymi wynikami w promieniu od Twojego domu.</span></p>')
        h.append(self.chipy_kategorii(t7, dz))
        h.append('<section class="sec" aria-labelledby="rk-h"><h2 id="rk-h">Ranking szkół w dzielnicy</h2>'
                 + self.tabela_tla(self.tla_jednostki(t7, dz), self.rok, f"Średnie wyniki egzaminu {self.rok}")
                 + self.lista_rankingu(szkoly, self.m_dz[(t7, dz)], kontekst_dz=True) + "</section>")
        h.append(self.lista_bez_oceny(szkoly, kontekst_dz=True))
        mapa_d = self.mapa_listy(szkoly, f"{dz} ({miasto})")
        h.append(mapa_d)
        h.append(self.faq_gminy(szkoly, f"w dzielnicy {dz}"))
        h.append("</div>")
        rok = self.rok
        kand = [f"Szkoły podstawowe {dz}, {miasto} – ranking {rok}", f"Szkoły podstawowe {dz} ({miasto}): ranking",
                f"Szkoły podstawowe {dz}, {miasto}"]
        o = opis(f"Szkoły podstawowe w dzielnicy {dz} ({miasto}): ranking według wyników egzaminu ósmoklasisty {self.lata_txt()}.",
                 f"{szk(len(szkoly))}, wyniki z polskiego, matematyki i angielskiego.")
        return {"path": self.dz_url(t7, dz), "title": tytul(*kand), "description": o, "kind": "dzielnica", "faq": True,
                "crumbs": [["Szkoły podstawowe", "/szkoly/"], [f"woj. {self.woj_nazwa(w)}", self.woj_url(w)],
                           [miasto, self.g_url(t7)], [dz, self.dz_url(t7, dz)]],
                "content": "\n".join(h), "scripts": ["porownaj.js"] + (["mapa.js"] if mapa_d else []), "dzial": ""}

    # ------------------------------------------------------------- województwo, kraj, rankingi
    def strona_woj(self, w):
        szkoly = self.by_woj[w]
        nazwa = self.woj_nazwa(w)
        h = ['<div class="wrap">', '<header class="ph">', f"<h1>Szkoły podstawowe – województwo {esc(nazwa)}</h1>",
             f'<p class="lead">{szk(len(szkoly))} w {liczba(len({s["t7"] for s in szkoly}))} gminach. Wybierz gminę, żeby zobaczyć ranking, '
             f'albo przejdź do <a href="/ranking/{self.woj_slug[w]}/">rankingu województwa</a>.</p></header>',
             self.podsumowanie(szkoly, "w" + w, nazwa)]
        h.append(f'<section class="sec" aria-labelledby="top-h"><h2 id="top-h">Najwyższe oceny w województwie</h2>'
                 + self.lista_rankingu(szkoly, self.m_woj[w], limit=10)
                 + f'<p><a class="btn btn-j" href="/ranking/{self.woj_slug[w]}/">{ic("lista")}Ranking województwa: {TOP_WOJ} pierwszych miejsc</a></p></section>')
        pw = defaultdict(list)
        for t7 in self.by_g:
            if t7[:2] == w:
                pw[t7[:4]].append(t7)
        bloki = []
        for p4 in sorted(pw, key=lambda p: R.pl_key(self.gm.pow.get(p, p))):
            v = self.jedn_w("p" + p4, self.rok, "mat")
            bloki.append(f'<li><h3>powiat {esc(self.gm.pow.get(p4, p4))}</h3><ul>' + "".join(
                f'<li><a href="{self.g_url(t)}">{esc(self.g_forma(t))}</a> <span>{len(self.by_g[t])}</span></li>'
                for t in sorted(pw[p4], key=lambda t: R.pl_key(self.g_nazwa(t)))) + "</ul></li>")
        h.append('<section class="sec" aria-labelledby="gm-h"><h2 id="gm-h">Gminy</h2><ul class="powiaty">' + "".join(bloki) + "</ul></section>")
        h.append("</div>")
        return {"path": self.woj_url(w), "title": tytul(f"Szkoły podstawowe – województwo {nazwa}", f"Szkoły podstawowe – woj. {nazwa}"),
                "description": opis(f"Szkoły podstawowe w województwie {nazwa}: {szk(len(szkoly))}, gminy i powiaty, najwyższe oceny wyników egzaminu ósmoklasisty {self.lata_txt()}."),
                "kind": "woj", "crumbs": [["Szkoły podstawowe", "/szkoly/"], [f"woj. {nazwa}", self.woj_url(w)]],
                "content": "\n".join(h), "scripts": ["porownaj.js"], "dzial": ""}

    def tabela_woj(self):
        rok = self.rok
        rows = []
        for w in sorted(self.by_woj, key=lambda w: R.pl_key(self.woj_nazwa(w))):
            cells = []
            for p in D.GLOWNE:
                v = self.jedn_w("w" + w, rok, p)
                cells.append(f'<td><span class="tt-v">{proc(v["sr"]) if v else "–"}</span>{bar(v["sr"]) if v else ""}</td>')
            rows.append(f'<tr><th scope="row"><a href="{self.woj_url(w)}">{esc(self.woj_nazwa(w))}</a></th>'
                        f'<td class="tt-l">{liczba(len(self.by_woj[w]))}</td>{"".join(cells)}</tr>')
        kr = [f'<td><span class="tt-v">{proc(self.kraj.get(rok, {}).get(p))}</span>{bar(self.kraj.get(rok, {}).get(p), "bar-w")}</td>' for p in D.GLOWNE]
        return (f'<div class="tt-w"><table class="tt tt-szer"><caption>Średnie wyniki egzaminu ósmoklasisty {rok} w województwach</caption><thead><tr>'
                '<th scope="col">Województwo</th><th scope="col">Szkoły</th>' + "".join(f'<th scope="col">{D.PRZEDMIOTY[p][1]}</th>' for p in D.GLOWNE)
                + f'</tr></thead><tbody>{"".join(rows)}<tr class="tt-wyr"><th scope="row">Polska</th><td class="tt-l">{liczba(len(self.d.szkoly))}</td>{"".join(kr)}</tr></tbody></table></div>')

    def strona_kraj(self):
        h = ['<div class="wrap">', '<header class="ph">', "<h1>Szkoły podstawowe w Polsce</h1>",
             f'<p class="lead">{szk(len(self.d.szkoly))} z rejestru RSPO z wynikami egzaminu ósmoklasisty. Wybierz województwo, a potem gminę.</p></header>',
             '<section class="sec" aria-labelledby="w-h"><h2 id="w-h">Województwa</h2>', self.tabela_woj(), "</section>",
             '<section class="sec" aria-labelledby="m-h"><h2 id="m-h">Największe miasta</h2>', self.kafle_miast(), "</section>", "</div>"]
        return {"path": "/szkoly/", "title": "Szkoły podstawowe w Polsce – województwa i gminy",
                "description": opis(f"Szkoły podstawowe w Polsce: {szk(len(self.d.szkoly))} w 16 województwach, rankingi gmin i miast według wyników egzaminu ósmoklasisty {self.lata_txt()}."),
                "kind": "kraj", "crumbs": [["Szkoły podstawowe", "/szkoly/"]], "content": "\n".join(h), "dzial": ""}

    def duze_miasta(self, n=DUZE_MIASTA):
        miasta = [t for t in self.by_g if self.gm.g[t]["typ"] == "gmina miejska"]
        return sorted(miasta, key=lambda t: -len(self.by_g[t]))[:n]

    def kafle_miast(self):
        return '<ul class="miasta">' + "".join(
            f'<li><a href="{self.g_url(t)}"><b>{esc(self.g_nazwa(t))}</b><span>{szk(len(self.by_g[t]))}</span></a></li>'
            for t in self.duze_miasta()) + "</ul>"

    def strona_ranking(self):
        h = ['<div class="wrap">', '<div class="rk-hero">', '<header class="ph">', f"<h1>Ranking szkół podstawowych {self.rok} – Polska</h1>",
             f'<p class="lead">{TOP_WOJ} szkół z najwyższą oceną wyników egzaminu ósmoklasisty z lat {self.lata_txt()} na tle średniej krajowej. '
             '<a href="/jak-liczymy-ocene/">Jak liczymy ocenę</a></p></header>',
             self.podium(self.d.szkoly, "Podium: Polska"), "</div>",
             '<nav class="chipy" aria-label="Rankingi województw"><p>Województwa:</p><ul>' + "".join(
                 f'<li><a href="/ranking/{self.woj_slug[w]}/">{esc(self.woj_nazwa(w))}</a></li>'
                 for w in sorted(self.by_woj, key=lambda w: R.pl_key(self.woj_nazwa(w)))) + "</ul></nav>",
             '<nav class="chipy" aria-label="Rankingi miast"><p>Miasta:</p><ul>' + "".join(
                 f'<li><a href="{self.g_url(t)}">{esc(self.g_nazwa(t))}</a></li>' for t in self.duze_miasta()) + "</ul></nav>",
             '<section class="sec" aria-labelledby="rk-h"><h2 id="rk-h">Polska: pierwsze miejsca</h2>',
             self.lista_rankingu(self.d.szkoly, self.m_pl, limit=TOP_WOJ), "</section>", "</div>"]
        return {"path": "/ranking/", "title": f"Ranking szkół podstawowych {self.rok} – Polska",
                "description": opis(f"Ranking szkół podstawowych w Polsce {self.rok}: {TOP_WOJ} szkół z najlepszymi wynikami egzaminu ósmoklasisty {self.lata_txt()} na tle średniej krajowej.",
                                    "Rankingi województw i miast."),
                "kind": "ranking", "crumbs": [["Rankingi", "/ranking/"]], "content": "\n".join(h), "scripts": ["porownaj.js"], "dzial": "ranking"}

    def strona_ranking_woj(self, w):
        nazwa = self.woj_nazwa(w)
        szkoly = self.by_woj[w]
        h = ['<div class="wrap">', '<div class="rk-hero">', '<header class="ph">', f"<h1>Ranking szkół podstawowych {self.rok} – województwo {esc(nazwa)}</h1>",
             f'<p class="lead">{TOP_WOJ} pierwszych miejsc spośród {liczba(sum(1 for s in szkoly if s["oc"]["t"] is not None))} ocenianych szkół w województwie. '
             'Pełne rankingi są na stronach gmin.</p></header>',
             self.podium(szkoly, f"Podium: województwo {nazwa}"), "</div>",
             '<nav class="chipy" aria-label="Inne województwa"><p>Inne województwa:</p><ul>' + "".join(
                 f'<li><a href="/ranking/{self.woj_slug[x]}/"{AKT if x == w else ""}>{esc(self.woj_nazwa(x))}</a></li>'
                 for x in sorted(self.by_woj, key=lambda x: R.pl_key(self.woj_nazwa(x)))) + "</ul></nav>",
             '<section class="sec" aria-labelledby="rk-h"><h2 id="rk-h">Pierwsze miejsca</h2>',
             self.tabela_tla([(f"województwo {esc(nazwa)}", "w" + w, True), ("Polska", "kraj", False)], self.rok, f"Średnie wyniki egzaminu {self.rok}"),
             self.lista_rankingu(szkoly, self.m_woj[w], limit=TOP_WOJ), "</section>", "</div>"]
        return {"path": f"/ranking/{self.woj_slug[w]}/",
                "title": tytul(f"Ranking szkół podstawowych {self.rok} – woj. {nazwa}", f"Ranking szkół podstawowych – {nazwa}"),
                "description": opis(f"Ranking szkół podstawowych w województwie {nazwa} {self.rok}: {TOP_WOJ} pierwszych miejsc według wyników egzaminu ósmoklasisty {self.lata_txt()}."),
                "kind": "ranking", "crumbs": [["Rankingi", "/ranking/"], [nazwa, f"/ranking/{self.woj_slug[w]}/"]],
                "content": "\n".join(h), "scripts": ["porownaj.js"], "dzial": "ranking"}

    def strona_wyniki(self):
        rok = self.rok
        lata = self.lata
        rows = []
        for r in reversed(lata):
            cells = "".join(f'<td><span class="tt-v">{proc(self.kraj.get(r, {}).get(p))}</span></td>' for p in D.GLOWNE)
            rows.append(f'<tr><th scope="row">{r}</th>{cells}</tr>')
        kraj_t = (f'<div class="tt-w"><table class="tt"><caption>Średnie wyniki egzaminu ósmoklasisty w Polsce</caption><thead><tr><th scope="col">Rok</th>'
                  + "".join(f'<th scope="col">{D.PRZEDMIOTY[p][1]}</th>' for p in D.GLOWNE) + f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
        st = []
        for r in sorted(self.d.staniny, reverse=True):
            for p in D.GLOWNE:
                t = self.d.staniny[r].get(p)
                if not t or t.get("przyklad"):
                    continue
                zr = self.d.staniny_zrodla.get(t.get("zrodlo"), {})
                st.append(f'<li><h3>{D.PRZEDMIOTY[p][0]}, {r}</h3><ol class="sk">' + "".join(
                    f'<li class="s{a}"><b>{a}</b><span>{b}–{c}%</span></li>' for a, b, c in t["przedzialy"]) + "</ol>"
                    + (f'<p class="note">Źródło: <a href="{esc(zr.get("url", ""))}" rel="nofollow">{esc(zr.get("dokument", ""))}</a>, '
                       f'{R.data_pl(zr["data"]) if zr.get("data") else ""}</p>' if zr else "") + "</li>")
        h = ['<div class="wrap">', '<header class="ph">', f"<h1>Wyniki egzaminu ósmoklasisty {rok}</h1>",
             f'<p class="lead">Średnie wyniki w Polsce i w województwach, skale staninowe szkół i rankingi gmin. Wyniki konkretnej szkoły '
             'znajdziesz w <a href="/szukaj/">wyszukiwarce</a> albo przez <a href="/szukaj-najblizej/">adres</a>.</p></header>',
             '<section class="sec" aria-labelledby="pl-h"><h2 id="pl-h">Polska</h2>', kraj_t, "</section>",
             '<section class="sec" aria-labelledby="w-h"><h2 id="w-h">Województwa</h2>', self.tabela_woj(), "</section>"]
        if st:
            h.append('<section class="sec" aria-labelledby="st-h"><h2 id="st-h">Skale staninowe wyników szkół (CKE)</h2>'
                     '<p>Stanin pokazuje, jak średni wynik szkoły wypada na tle innych szkół w tym samym roku: 1 to najniższe wyniki, '
                     '5 średnie, 9 najwyższe. Przedziały ustala CKE osobno dla każdego roku i przedmiotu.</p>'
                     '<ul class="sk-l">' + "".join(st) + "</ul></section>")
        h.append("</div>")
        return {"path": "/wyniki-egzaminu-osmoklasisty/", "title": f"Wyniki egzaminu ósmoklasisty {rok} – Polska i województwa",
                "description": opis(f"Wyniki egzaminu ósmoklasisty {rok}: średnie w Polsce i województwach z polskiego, matematyki i angielskiego, skale staninowe CKE, rankingi szkół."),
                "kind": "strona", "crumbs": [["Wyniki egzaminu ósmoklasisty", "/wyniki-egzaminu-osmoklasisty/"]],
                "content": "\n".join(h), "dzial": "wyniki"}

    # ------------------------------------------------------------- wszystkie
    # ------------------------------------------------------------- kategorie: niepubliczne, katolickie i wyznaniowe
    KAT_SZK = [
        {"slug": "szkoly-niepubliczne", "test": lambda s: not s["pub"], "h1": "Niepubliczne szkoły podstawowe",
         "tyt": "Prywatne szkoły podstawowe", "krotko": "niepubliczne", "min_dz": 25,
         "opis": "Szkoły prowadzone przez fundacje, stowarzyszenia, spółki, parafie i osoby prywatne. Szkoła niepubliczna może pobierać czesne; "
                 "jeśli ma uprawnienia szkoły publicznej, realizuje podstawę programową, a jej uczniowie zdają egzamin ósmoklasisty."},
        {"slug": "szkoly-katolickie", "test": lambda s: s["organ"] in ("organizacja wyznaniowa", "kościół lub związek wyznaniowy") or "katolick" in s["nazwa"].lower(), "h1": "Katolickie i wyznaniowe szkoły podstawowe",
         "tyt": "Szkoły katolickie i wyznaniowe", "krotko": "katolickie i wyznaniowe", "min_dz": 10**6,
         "opis": "Szkoły, których organem prowadzącym według RSPO jest organizacja wyznaniowa (parafia, zakon, diecezja), oraz szkoły z „katolicka” w nazwie, np. prowadzone przez stowarzyszenia katolickie. "
                 "Mogą być publiczne (bezpłatne) albo niepubliczne z czesnym."},
    ]

    def kat_miasta(self, kat, n=30):
        cnt = {t: sum(1 for s in self.by_g[t] if kat["test"](s)) for t in self.by_g if self.gm.g[t]["typ"] == "gmina miejska"}
        return [t for t in sorted(cnt, key=lambda t: -cnt[t]) if cnt[t] >= 3][:n]

    def kat_dzielnice(self, kat, t7):
        szk_ = [s for s in self.by_g[t7] if kat["test"](s)]
        if t7 not in self.dz_g or len(szk_) < kat["min_dz"]:
            return {}
        out = defaultdict(list)
        for s in szk_:
            if s.get("dz") and s["dz"] in self.dz_g[t7]:
                out[s["dz"]].append(s)
        return {d: l for d, l in out.items() if len(l) >= 3}

    def chipy_kategorii(self, t7, dz=None):
        """Odnośniki ze strony gminy (dzielnicy) do stron kategorii, które istnieją."""
        if not hasattr(self, "_kat_m"):
            self._kat_m = {k["slug"]: set(self.kat_miasta(k)) for k in self.KAT_SZK}
        li = []
        for k in self.KAT_SZK:
            if t7 not in self._kat_m[k["slug"]]:
                continue
            if dz:
                dzk = self.kat_dzielnice(k, t7)
                if dz not in dzk:
                    continue
                n = len(dzk[dz])
            else:
                n = sum(1 for s in self.by_g[t7] if k["test"](s))
            li.append(f'<li><a href="{self.kat_url(k, t7, dz)}">{esc(k["tyt"])} <span>{n}</span></a></li>')
        return ('<nav class="chipy" aria-label="Rodzaje szkół"><p>Rodzaje szkół:</p><ul>' + "".join(li) + "</ul></nav>") if li else ""

    def kat_url(self, kat, t7=None, dz=None):
        u = f"/{kat['slug']}/"
        if t7:
            u += f"{self.gm.g[t7]['slug']}/"
        if dz:
            u += f"{R.ascii_slug(dz)}/"
        return u

    def strona_kategorii(self, kat):
        szk_ = [s for s in self.d.szkoly if kat["test"](s)]
        miasta = self.kat_miasta(kat)
        h = ['<div class="wrap">', '<header class="ph">', f"<h1>{esc(kat['h1'])} w Polsce</h1>",
             f'<p class="lead">{szk(len(szk_))} według RSPO. {esc(kat["opis"])}</p></header>']
        h.append('<section class="sec" aria-labelledby="mk-h"><h2 id="mk-h">W miastach</h2><ul class="miasta">' + "".join(
            f'<li><a href="{self.kat_url(kat, t)}"><b>{esc(self.g_nazwa(t))}</b><span>{szk(sum(1 for s in self.by_g[t] if kat["test"](s)))}</span></a></li>'
            for t in miasta) + "</ul></section>")
        h.append(f'<section class="sec" aria-labelledby="rk-h"><h2 id="rk-h">Najwyższe oceny w Polsce</h2>{self.lista_rankingu(szk_, None, limit=20)}</section>')
        h.append("</div>")
        return {"path": self.kat_url(kat), "title": tytul(f"{kat['tyt']} w Polsce – ranking {self.rok}", f"{kat['tyt']} w Polsce"),
                "description": opis(f"{kat['h1']} w Polsce: {szk(len(szk_))} według RSPO, ranking według wyników egzaminu ósmoklasisty {self.lata_txt()} i lista w miastach."),
                "kind": "kraj", "crumbs": [["Szkoły podstawowe", "/szkoly/"], [kat["h1"], self.kat_url(kat)]],
                "content": "\n".join(h), "scripts": ["porownaj.js"], "dzial": ""}

    def strona_kategorii_miasta(self, kat, t7, dz=None):
        miasto = self.g_nazwa(t7)
        szk_ = [s for s in (self.dz_g[t7][dz] if dz else self.by_g[t7]) if kat["test"](s)]
        gdzie = f"{dz}, {miasto}" if dz else miasto
        npub = sum(1 for s in szk_ if not s["pub"])
        lead = (f'{szk(len(szk_))} {"w dzielnicy " + esc(dz) if dz else "w mieście " + esc(miasto)}'
                + (f", w tym {liczba(npub)} niepublicznych" if kat["slug"] != "szkoly-niepubliczne" else "")
                + f". Ranking według wyników egzaminu ósmoklasisty z lat {self.lata_txt()}. {esc(kat['opis'])}")
        h = ['<div class="wrap">', '<header class="ph">', f"<h1>{esc(kat['h1'])} – {esc(gdzie)}</h1>", f'<p class="lead">{lead}</p></header>']
        dzk = self.kat_dzielnice(kat, t7) if not dz else {}
        if dzk:
            h.append('<nav class="chipy" aria-label="Dzielnice"><p>Dzielnice:</p><ul>' + "".join(
                f'<li><a href="{self.kat_url(kat, t7, n)}">{esc(n)} <span>{len(l)}</span></a></li>' for n, l in sorted(dzk.items(), key=lambda x: R.pl_key(x[0])))
                + "</ul></nav>")
        h.append(f'<section class="sec" aria-labelledby="rk-h"><h2 id="rk-h">Ranking</h2>{self.lista_rankingu(szk_, None, kontekst_dz=bool(dz))}</section>')
        h.append(self.lista_bez_oceny(szk_, kontekst_dz=bool(dz)))
        mp = self.mapa_listy(szk_, gdzie)
        h.append(mp)
        h.append(self.faq_gminy(szk_, f"({kat['krotko']}) – {gdzie}"))
        linki = [(self.dz_url(t7, dz) if dz else self.g_url(t7), f"Wszystkie szkoły podstawowe – {gdzie}")]
        if dz:
            linki.append((self.kat_url(kat, t7), f"{kat['h1']} – {miasto}"))
        linki.append((self.kat_url(kat), f"{kat['h1']} w Polsce"))
        h.append('<nav class="chipy" aria-label="Zobacz też"><ul>' + "".join(f'<li><a href="{u}">{esc(t)}</a></li>' for u, t in linki) + "</ul></nav>")
        h.append("</div>")
        kand = [f"{kat['tyt']} {gdzie} – ranking {self.rok}", f"{kat['tyt']} {gdzie} – ranking", f"{kat['tyt']} {gdzie}"]
        crumbs = [["Szkoły podstawowe", "/szkoly/"], [kat["h1"], self.kat_url(kat)], [miasto, self.kat_url(kat, t7)]]
        if dz:
            crumbs.append([dz, self.kat_url(kat, t7, dz)])
        return {"path": self.kat_url(kat, t7, dz), "title": tytul(*kand),
                "description": opis(f"{kat['h1']} – {gdzie}: {szk(len(szk_))} według RSPO. Ranking według wyników egzaminu ósmoklasisty {self.lata_txt()}, adresy i mapa."),
                "kind": "dzielnica" if dz else "gmina", "faq": True, "crumbs": crumbs, "noindex": len(szk_) < MIN_KAT_IDX,
                "content": "\n".join(x for x in h if x), "scripts": ["porownaj.js"] + (["mapa.js"] if mp else []), "dzial": ""}

    def wszystkie_strony(self):
        for kat in self.KAT_SZK:
            yield self.strona_kategorii(kat)
            for t7 in self.kat_miasta(kat):
                yield self.strona_kategorii_miasta(kat, t7)
                for dz in self.kat_dzielnice(kat, t7):
                    yield self.strona_kategorii_miasta(kat, t7, dz)
        yield self.strona_kraj()
        yield self.strona_ranking()
        yield self.strona_wyniki()
        for w in sorted(self.by_woj):
            yield self.strona_woj(w)
            yield self.strona_ranking_woj(w)
        for t7 in sorted(self.by_g):
            yield self.strona_gminy(t7)
            for dz in sorted(self.dz_g.get(t7, {})):
                yield self.strona_dzielnicy(t7, dz)
        for s in sorted(self.d.szkoly, key=lambda s: s["rspo"]):
            yield self.strona_szkoly(s)

    # ------------------------------------------------------------- dane dla skryptów
    def dane_woj(self, w):
        """Dane województwa dla /szukaj-najblizej/, /porownaj/ i /szukaj/. Wiersz: 0 rspo, 1 nazwa, 2 cechy, 3 uczniowie,
        4 indeks gminy, 5 miejscowość, 6 adres, 7 adres strony, 8 dzielnica, 9 telefon, 10 ocena (dziesiąte, 0 = brak),
        11 miejsce w Polsce, 12 ulica, 13 numer, 14 kod pocztowy, 15 szer., 16 dł. geogr., 17 wyniki {rok: [[n, %, stanin]
        dla pol, mat, ang albo 0]}, 18 miejsce w gminie, 19 rodzaj organu."""
        gminy, gi, rows = [], {}, []
        for t7 in sorted((t for t in self.by_g if t[:2] == w), key=lambda t: R.pl_key(self.g_nazwa(t))):
            gi[t7] = len(gminy)
            g = self.gm.g[t7]   # nazwa bez „gmina” (najblizej.js dopisuje „gmina”/„miasto”), przy powtórce z powiatem
            gminy.append([t7, g["name"] + (f" ({self.gm.pow.get(t7[:4], '')})" if g["dup"] else ""), g["slug"]])
            for s in self.by_g[t7]:
                ce = ["pub" if s["pub"] else "npub"]
                for k, f in (("spec", s.get("spec")), ("dor", s.get("dorosli")), ("malo", s["oc"]["malo"]), ("jeden", s["oc"]["jeden_rok"])):
                    if f:
                        ce.append(k)
                wyn = {}
                for rok, prz in (self.d.wyniki.get(s["rspo"]) or {}).items():
                    wyn[str(rok)] = [[prz[p][0], round(prz[p][1], 1), self.stanin(rok, p, prz[p]) or 0] if p in prz else 0 for p in D.GLOWNE]
                mg = self.m_g[t7].get(s["rspo"])
                rows.append([s["rspo"], s["nazwa"], " ".join(ce), s.get("uczniowie") or 0, gi[t7], s["m"], self.adres(s),
                             self.sciezka[s["rspo"]], s.get("dz") or "", s["tel"][0]["pokaz"] if s.get("tel") else "",
                             s["oc"]["t"] or 0, (self.m_pl.get(s["rspo"]) or (0,))[0], s.get("ul") or "", s.get("nr") or "",
                             s.get("kod") or "", s.get("lat"), s.get("lon"), wyn, mg[0] if mg else 0, s.get("organ") or ""])
        kraj = {str(r): [self.kraj.get(r, {}).get(p) for p in D.GLOWNE] for r in self.lata}
        return {"g": gminy, "r": rows, "rok": self.rok, "kraj": kraj}

    def indeks_porownaj(self):
        out = {}
        for w, l in self.by_woj.items():
            ids = sorted(s["rspo"] for s in l)
            out[w] = ids[:1] + [b - a for a, b in zip(ids, ids[1:])]
        return out

    def indeks(self):
        """Wyszukiwarka /szukaj/: gminy i dzielnice [nazwa, opis, adres, TERYT gminy], szkoły [nazwa, miejscowość,
        adres strony bez /szkola/ i końcowego /, ocena]."""
        g = []
        for t7 in self.by_g:
            g.append([self.g_forma(t7), f"woj. {self.woj_nazwa(t7[:2])}, {szk(len(self.by_g[t7]))}", self.g_url(t7), t7])
            for dz, l in self.dz_g.get(t7, {}).items():
                g.append([f"{dz} ({self.g_nazwa(t7)})", f"dzielnica, {szk(len(l))}", self.dz_url(t7, dz)])
        s = [[x["nazwa"], x["m"] + (f", {x['dz']}" if x.get("dz") else ""), self.sciezka[x["rspo"]][8:-1], x["oc"]["t"] or 0]
             for x in self.d.szkoly]
        return {"g": g, "s": s}

    def miejsca_json(self):
        """/dane/miejsca.json dla /szukaj-najblizej/: gdy usługa adresowa zwraca kilka miejscowości o tej samej nazwie
        (np. „Warszawa”: stolica i 9 wsi), strona rozstrzyga, która jest miastem (gmina miejska albo miasto o nazwie gminy
        miejsko-wiejskiej), i opisuje przyciski gminą, powiatem i województwem z TERYT.
        g: TERYT7 -> [nazwa gminy, szkół w gminie, szkół w mieście o nazwie gminy]; p: powiaty; w: województwa."""
        g = {}
        for t7, r in self.gm.g.items():
            szk = self.by_g.get(t7, [])
            if t7[6] == "1":
                wm = len(szk)
            elif t7[6] == "3":
                wm = sum(1 for s in szk if R.fold(s["m"]) == R.fold(r["name"]))
            else:
                wm = 0
            g[t7] = [r["name"], len(szk), wm]
        return {"g": g, "p": dict(sorted(self.gm.pow.items())), "w": dict(sorted(self.gm.woj.items()))}

    def dzielnice_json(self):
        out = {}
        for kod, nazwa in R.DZIELNICE.items():
            miasto = kod[:4] + "011"
            if nazwa in self.dz_g.get(miasto, {}):
                out[kod] = nazwa
        return out

    # ------------------------------------------------------------- tokeny stron stałych
    def tokeny(self):
        d = self.d
        rok = self.rok
        kraj = self.kraj.get(rok, {})
        rk = O.ranking(d.szkoly)
        staniny = "".join(f'<li class="s{i}"><b>{i}</b><span>{D.STANINY[i]}</span></li>' for i in range(1, 10))
        zr = []
        for k, v in sorted(d.staniny_zrodla.items()):
            zr.append(f'<li><a href="{esc(v["url"])}" rel="nofollow">{esc(v["dokument"])}</a>, {R.data_pl(v["data"])}</li>')
        prz = O.przedzialy(d.szkoly)
        mx = max([c for _, c in prz] + [1])
        rozklad = "".join(f'<li><span class="rz-k">{k}–{k + 1}</span>{bar(100 * c / mx)}<span class="rz-n">{liczba(c)}</span></li>' for k, c in prz)
        woj_opcje = "".join(f'<option value="{w}">{esc(self.woj_nazwa(w))}</option>'
                            for w in sorted(self.by_woj, key=lambda w: R.pl_key(self.woj_nazwa(w))))
        import poradniki as PR   # tu, bo poradniki i strona główna importują ten moduł
        import glowna as GL
        return {**PR.tokeny(self), **GL.tokeny(self),
            "ROK": str(rok), "LATA": self.lata_txt(), "N_SZKOL": liczba(len(d.szkoly)), "N_OCEN": liczba(len(rk)),
            "N_GMIN": liczba(len(self.by_g)),
            "N_SZKOL_SLOWO": R.odmiana(len(d.szkoly), "szkoła podstawowa", "szkoły podstawowe", "szkół podstawowych"),
            "STAN_RSPO": R.data_pl(d.stan_rspo) if d.stan_rspo else "–",
            "STAN_WYNIKOW": R.data_pl(d.stan_wynikow) if d.stan_wynikow else "–",
            "ZRODLO_RSPO": esc(d.zrodla.get("rspo", "")), "ZRODLO_WYNIKOW": esc(d.zrodla.get("wyniki", "")),
            "KRAJ_POL": proc(kraj.get("pol")), "KRAJ_MAT": proc(kraj.get("mat")), "KRAJ_ANG": proc(kraj.get("ang")),
            "MIASTA": self.kafle_miast(), "STANINY": staniny, "STANINY_ZRODLA": "".join(zr) or "<li>brak</li>",
            "TABELA_WOJ": self.tabela_woj(), "ROZKLAD": rozklad,
            "PROG_PRZEDMIOT": str(O.PROG_PRZEDMIOT), "PROG_OCENA": str(O.PROG_OCENA), "MALO": str(O.MALO), "K": str(O.K),
            "N_MALO": liczba(sum(1 for s in d.szkoly if s["oc"]["malo"])),
            "WOJ_OPCJE": woj_opcje, "LINIJKA_PRZYKLAD": linijka(7),
        }
