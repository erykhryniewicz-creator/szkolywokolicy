"""Zdjęcia poglądowe z Unsplash (licencja Unsplash: bezpłatne użycie, także komercyjne, bez obowiązku podpisu).

Obrazy ładują się z CDN Unsplash (images.unsplash.com) w rozmiarze dopasowanym do miejsca. Każde zdjęcie obejrzane
przed użyciem; opis alt mówi, co widać. Na stronach konkretnych placówek zdjęcie jest podpisane jako poglądowe.
wstaw(path, html) dokłada zdjęcia do gotowej strony: nagłówek strony głównej, zdjęcie pod nagłówkiem poradnika,
baner ze zdjęciem na końcu pozostałych stron. Konfiguracja serwisu jest na dole pliku.
"""
import html as _h
import zlib

HOST = "https://images.unsplash.com"
PRECONNECT = f'<link rel="preconnect" href="{HOST}">'


def url(zid, w, h):
    return f"{HOST}/photo-{zid}?auto=format&fit=crop&crop=faces,entropy&w={w}&h={h}&q=70"


def img(k, prop=(16, 9), szer=(480, 800, 1200), sizes="100vw", eager=False, cls=""):
    zid, alt = ZDJ[k]
    pw, ph = prop
    srcset = ", ".join(f"{_h.escape(url(zid, w, round(w * ph / pw)))} {w}w" for w in szer)
    w0 = szer[1] if len(szer) > 1 else szer[0]
    h0 = round(w0 * ph / pw)
    lad = 'fetchpriority="high"' if eager else 'loading="lazy"'
    c = f' class="{cls}"' if cls else ""
    return (f'<img{c} src="{_h.escape(url(zid, w0, h0))}" srcset="{srcset}" sizes="{sizes}" width="{w0}" height="{h0}" '
            f'alt="{_h.escape(alt)}" {lad} decoding="async">')


def fig_art(k):
    """Szerokie zdjęcie pod nagłówkiem poradnika."""
    return f'<figure class="fx-art">{img(k, (16, 7), (640, 1000, 1400), "(min-width: 1180px) 1140px, 100vw", eager=True)}</figure>'


def fig_hero(k, prop=(5, 4)):
    return f'<figure class="fx-hero">{img(k, prop, (560, 840, 1200), "(min-width: 980px) 560px, 100vw", eager=True)}</figure>'


def mozaika(k1, k2, k3, podpis="Zdjęcia poglądowe"):
    return (f'<section class="wrap fx-moz" aria-label="{_h.escape(podpis)}">'
            f'{img(k1, (4, 3), (480, 760, 1100), "(min-width: 900px) 560px, 100vw", cls="fx-m1")}'
            f'{img(k2, (4, 3), (320, 480, 720), "(min-width: 900px) 280px, 50vw", cls="fx-m2")}'
            f'{img(k3, (4, 3), (320, 480, 720), "(min-width: 900px) 280px, 50vw", cls="fx-m3")}</section>')


def baner(k, tytul, tekst, href, przycisk, btn="fx-btn", podpis="Zdjęcie poglądowe"):
    pod = f"<figcaption>{podpis}</figcaption>" if podpis else ""
    return (f'<div class="wrap"><section class="fx-ban"><figure>{img(k, (4, 3), (400, 640, 960), "(min-width: 900px) 440px, 100vw")}{pod}</figure>'
            f'<div><h2>{tytul}</h2><p>{tekst}</p><a class="{btn}" href="{href}">{przycisk}</a></div></section></div>')


def wybierz(lista, ziarno):
    return lista[zlib.crc32(ziarno.encode()) % len(lista)]


def po(html, otw, zam, wst):
    """Wstaw po pierwszym bloku otw…zam."""
    i = html.find(otw)
    if i < 0:
        return html
    j = html.find(zam, i)
    if j < 0:
        return html
    j += len(zam)
    return html[:j] + wst + html[j:]


def przed(html, znak, wst, ostatni=False):
    i = html.rfind(znak) if ostatni else html.find(znak)
    return html if i < 0 else html[:i] + wst + html[i:]


def zamien(html, otw, zam, wst):
    """Zamień pierwszy blok otw…zam (włącznie) na wst."""
    i = html.find(otw)
    if i < 0:
        return html
    j = html.find(zam, i)
    if j < 0:
        return html
    return html[:i] + wst + html[j + len(zam):]


def glowa(html):
    if PRECONNECT in html:
        return html
    return html.replace("</head>", PRECONNECT + "\n</head>", 1)


CSS = """
/* ---------- zdjęcia poglądowe (foto.py) ---------- */
.fx-art{margin:8px 0 24px;border-radius:20px;overflow:hidden;background:#eef1f5}
.fx-art img{display:block;width:100%;height:auto;aspect-ratio:16/7;object-fit:cover}
@media (max-width:700px){.fx-art{border-radius:16px}.fx-art img{aspect-ratio:16/10}}
.fx-hero{margin:0;border-radius:28px;overflow:hidden;background:#eef1f5;box-shadow:0 30px 60px -40px rgba(20,30,60,.5)}
.fx-hero img{display:block;width:100%;height:auto;aspect-ratio:5/4;object-fit:cover}
@media (max-width:700px){.fx-hero{border-radius:20px}.fx-hero img{aspect-ratio:16/11}}
.fx-moz{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:28px;margin-bottom:8px}
.fx-moz img{display:block;width:100%;height:100%;aspect-ratio:4/3;object-fit:cover;border-radius:18px;background:#eef1f5}
.fx-moz .fx-m1{grid-column:1/-1}
@media (min-width:900px){.fx-moz{grid-template-columns:2fr 1fr 1fr;gap:14px}.fx-moz .fx-m1{grid-column:auto}.fx-moz img{aspect-ratio:auto;height:260px}}
.fx-ban{display:grid;gap:18px;align-items:center;margin:40px 0;padding:14px 14px 22px;border-radius:22px;background:#fff;border:1px solid rgba(20,30,60,.08);box-shadow:0 1px 2px rgba(20,30,60,.05),0 14px 36px -24px rgba(20,30,60,.35)}
.fx-ban figure{margin:0;position:relative}
.fx-ban img{display:block;width:100%;height:auto;aspect-ratio:4/3;object-fit:cover;border-radius:16px;background:#eef1f5}
.fx-ban figcaption{position:absolute;left:10px;bottom:10px;background:rgba(255,255,255,.9);color:#4a5163;font-size:.78rem;line-height:1.4;padding:2px 8px;border-radius:8px}
.fx-ban h2{margin:0 0 .35em}
.fx-ban p{margin:0 0 16px;max-width:56ch}
.fx-ban>div{padding:0 6px}
.fx-btn{display:inline-flex;align-items:center;min-height:48px;padding:0 20px;border-radius:14px;font-weight:700;text-decoration:none;color:#fff!important;background:var(--fx-akcent,#1f3a8a)}
.fx-btn:hover{filter:brightness(.92)}
@media (min-width:900px){.fx-ban{grid-template-columns:minmax(0,.85fr) minmax(0,1.15fr);gap:36px;padding:16px 36px 16px 16px}}
.fx-mini{width:72px;height:72px;border-radius:14px;object-fit:cover;flex:none;background:#eef1f5}
"""

# ---------------------------------------------------------------- konfiguracja: szkolywokolicy.pl
ZDJ = {
    "s1": ("1580582932707-520aed937b7b", "Pusta klasa z ławkami i tablicą"),
    "s2": ("1509062522246-3755977927d7", "Uczniowie w klasie słuchają nauczyciela"),
    "s3": ("1503676260728-1c00da094a0b", "Jabłko na stosie książek"),
    "s4": ("1577896851231-70ef18881754", "Nauczycielka prowadzi lekcję w klasie"),
    "s6": ("1588072432836-e10032774350", "Uczniowie piszą przy ławkach"),
    "s7": ("1780844824650-4ba9b0b46c3a", "Klasa udekorowana balonami, dzieci w ławkach"),
    "s8": ("1780844824578-d0b1a5b4b329", "Dwoje uczniów rysuje razem w klasie"),
    "s9": ("1581726690015-c9861fa5057f", "Uczennica podnosi rękę na lekcji"),
    "s10": ("1581726707445-75cbe4efc586", "Uczeń w ławce podczas lekcji"),
    "p9": ("1594608661623-aa0bd3a69d98", "Dzieci z plecakami idą chodnikiem"),
}
POR = {
    "egzamin-osmoklasisty-2027": "s6", "jak-wybrac-szkole-podstawowa": "s4", "stanin-wynik-szkoly": "s9",
    "szkola-publiczna-czy-niepubliczna": "s1", "szkola-rejonowa-obwodowa": "p9", "wyniki-egzaminu-osmoklasisty-2026": "s10",
    "jak-liczyc-punkty-do-liceum": "s3", "edukacja-domowa": "s8",
    "najlepsze-szkoly-podstawowe-w-miastach": "s1", "szkoly-z-paskiem": "s3", "szkola-w-miescie-czy-na-wsi-wyniki": "s1",
    "ferie-zimowe-2027": "s1",
    "zmiana-szkoly-w-trakcie-roku": "s10",
    "swiadectwo-z-paskiem": "s7",
    "zapisy-do-1-klasy-2027": "s2",
    "nieobecnosci-w-szkole": "s9",
    "zwolnienie-z-wf": "s4",
    "ranking-gmin-egzamin-osmoklasisty-2026": "s6",
}
GMINA = ["s2", "s4", "s7", "s8", "s6"]
SZKOLA = ["p9", "s1", "s2", "s9", "s3"]


def wstaw(path, html):
    html = glowa(html)
    slug = path.strip("/").split("/")[-1]
    if path == "/":
        return po(html, '<section class="hero">', "</section>", mozaika("s4", "s8", "s7"))
    if path == "/404.html":
        return html
    if path.startswith("/poradniki/") and '<header class="ph">' in html:
        return po(html, '<header class="ph">', "</header>", fig_art(POR.get(slug, "s2")))
    if path.startswith("/szkola/"):
        b = baner(wybierz(SZKOLA, path), "Szkoła obwodowa czy inna?",
                  "Do szkoły obwodowej dziecko przyjmuje się na zgłoszenie rodziców, bez rekrutacji. Do innej szkoły publicznej "
                  "przez rekrutację, jeśli zostały wolne miejsca. Wyjaśniamy zasady i terminy.",
                  "/poradniki/szkola-rejonowa-obwodowa/", "Przeczytaj poradnik", btn="btn")
    else:
        b = baner(wybierz(GMINA, path), "Jak wybrać szkołę podstawową",
                  "Jak czytać wyniki egzaminu bez pułapek: liczba zdających, trend z trzech lat, małe szkoły i dojazd. "
                  "Do tego o co zapytać na dniu otwartym.",
                  "/poradniki/jak-wybrac-szkole-podstawowa/", "Przeczytaj poradnik", btn="btn")
    return przed(html, "</main>", b, ostatni=True)
