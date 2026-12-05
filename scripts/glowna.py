"""Strona główna: liczniki, mapa województw (kartogram z kafelków) z panelami „Najlepsze szkoły”, ciekawostki z danych.

Wszystko liczone przy budowaniu z tych samych danych co reszta serwisu (RSPO + wyniki egzaminu ósmoklasisty).
Bez stylów i skryptów inline: kolor kafelka to klasa (wt-k1…wt-k5), położenie – atrybut data-woj w CSS, przełączanie
paneli robi nav.js (bez skryptu kafelki prowadzą do stron województw).
"""
import dane as D
import ocena as O
import rejestr as R
from strony import PASEK_OPIS, esc, ic, kafle_dalej, liczba, ocena_znak, pasek_odznaka, proc, szk

# kartogram: kolumna i wiersz kafelka (5 × 4), nazwa z miękkimi łącznikami (dzielenie w wąskich kafelkach)
KAFLE_WOJ = {
    "32": (2, 1, "zachodnio&shy;pomorskie"), "22": (3, 1, "pomorskie"), "28": (4, 1, "warmińsko-<wbr>mazurskie"),
    "20": (5, 1, "podlaskie"),
    "08": (1, 2, "lubuskie"), "30": (2, 2, "wielko&shy;polskie"), "04": (3, 2, "kujawsko-<wbr>pomorskie"),
    "14": (4, 2, "mazo&shy;wieckie"), "06": (5, 2, "lubelskie"),
    "02": (1, 3, "dolno&shy;śląskie"), "16": (2, 3, "opolskie"), "10": (3, 3, "łódzkie"), "26": (4, 3, "święto&shy;krzyskie"),
    "18": (5, 3, "podkar&shy;packie"),
    "24": (3, 4, "śląskie"), "12": (4, 4, "małopol&shy;skie"),
}
PROGI = (-3.0, -1.0, 1.0, 3.0)   # różnica od Polski w pkt proc.: 5 przedziałów koloru
MIN_ZDAJACYCH = 100              # ciekawostka o skoku wyników: gminy z co najmniej tylu zdającymi w obu latach


def _sr(j, rok, prz):
    v = [((j or {}).get(rok) or {}).get(p) for p in prz]
    return None if any(x is None for x in v) else sum(x["sr"] for x in v) / len(v)


def _pp(x):
    """Różnica w punktach procentowych ze znakiem: +4,1 / −0,4."""
    s = f"{abs(x):.1f}".replace(".", ",")
    return ("+" if x >= 0.05 else "−" if x <= -0.05 else "±") + s


def _klasa(x):
    return 1 + sum(1 for p in PROGI if x >= p)


def roznice_woj(m):
    rok = m.rok
    kr = _sr({rok: {p: {"sr": v} for p, v in m.kraj.get(rok, {}).items()}}, rok, D.GLOWNE)
    out = {}
    for w in m.by_woj:
        v = _sr(m.jedn.get("w" + w), rok, D.GLOWNE)
        if v is not None and kr is not None:
            out[w] = v - kr
    return out


def domyslne_woj(m):
    return max(m.by_woj, key=lambda w: len(m.by_woj[w]))


def mapa_woj(m):
    """Kartogram 16 województw: kafelek = link do strony województwa, kolor = średni wynik na tle Polski."""
    rz = roznice_woj(m)
    dom = domyslne_woj(m)
    kafle = []
    for w, (k, r, nazwa) in sorted(KAFLE_WOJ.items(), key=lambda x: (x[1][1], x[1][0])):
        if w not in m.by_woj:
            continue
        x = rz.get(w)
        opis_ = (f"{m.woj_nazwa(w)}: średni wynik {m.rok} {_pp(x)} pkt proc. względem Polski, {szk(len(m.by_woj[w]))}"
                 if x is not None else m.woj_nazwa(w))
        akt = ' aria-current="true"' if w == dom else ""
        kafle.append(f'<li class="w{w}"><a class="wt wt-k{_klasa(x) if x is not None else 3}" href="{m.woj_url(w)}" data-woj="{w}" '
                     f'aria-label="{esc(opis_)}"{akt}>'
                     f'<span class="wt-n" aria-hidden="true">{nazwa}</span>'
                     f'<b aria-hidden="true">{_pp(x) if x is not None else "–"}</b></a></li>')
    leg = "".join(f'<li class="wt-k{i}"></li>' for i in range(1, 6))
    return (f'<div class="mw" data-mapa-woj><ul class="mw-g" aria-label="Województwa: średni wynik egzaminu {m.rok} na tle Polski">'
            + "".join(kafle) + "</ul>"
            f'<div class="mw-leg"><span>niżej</span><ul aria-hidden="true">{leg}</ul><span>wyżej</span></div>'
            f'<p class="mw-o">Średni wynik z polskiego, matematyki i angielskiego {m.rok}, różnica od Polski w pkt proc. '
            f'<span class="mw-k">Kliknij województwo.</span></p></div>')


def panele_woj(m, ile=3):
    """Panele „Najlepsze szkoły: woj. X” (jeden widoczny; nav.js przełącza po kliknięciu kafelka)."""
    dom = domyslne_woj(m)
    out = []
    for w in sorted(m.by_woj, key=lambda w: R.pl_key(m.woj_nazwa(w))):
        rk = O.ranking(m.by_woj[w])[:ile]
        if not rk:
            continue
        li = "".join(
            f'<li class="wp-s"><span class="wp-m">{mm}.</span><span class="wp-b"><a href="{m.sciezka[s["rspo"]]}">{esc(s["nazwa"])}</a>'
            f'<span>{esc(s["m"])}{(", " + esc(s["dz"])) if s.get("dz") else ""}</span></span>{ocena_znak(s["oc"]["t"])}</li>'
            for mm, s in rk)
        out.append(f'<div class="wp" data-woj-panel="{w}"{"" if w == dom else " hidden"} aria-live="polite">'
                   f'<h3 class="wp-h">Najlepsze szkoły: woj. {esc(m.woj_nazwa(w))}</h3><ol class="wp-l">{li}</ol>'
                   + (f'<p class="pasek-leg">{pasek_odznaka()}<span>{PASEK_OPIS}.</span></p>' if any(s["oc"]["t"] >= 90 for _, s in rk) else "")
                   + f'<p class="wp-d"><a href="/ranking/{m.woj_slug[w]}/">Ranking województwa</a>'
                   f'<a href="{m.woj_url(w)}">Gminy i miasta ({liczba(len({s["t7"] for s in m.by_woj[w]}))})</a></p></div>')
    return "".join(out)


def liczniki(m):
    rk = sum(1 for s in m.d.szkoly if s["oc"]["t"] is not None)
    pozycje = [(len(m.d.szkoly), "szkół podstawowych w rejestrze"), (rk, "z oceną wyników egzaminu"),
               (len(m.by_g), "gmin i miast z rankingiem"), (len(m.lata), f"lata wyników: {m.lata_txt()}")]
    return '<ul class="lcz">' + "".join(
        f'<li><b data-licznik="{n}">{liczba(n)}</b><span>{esc(t)}</span></li>' for n, t in pozycje) + "</ul>"


def ciekawostki(m):
    """Trzy liczby z danych: największy skok wyników w gminie, matematyka w dużych miastach, szkoły powyżej średniej."""
    rok = m.rok
    karty = []
    # 1. największy skok rok do roku (polski + matematyka względem Polski), gminy z ≥ MIN_ZDAJACYCH zdającymi
    if rok - 1 in m.lata:
        ka, kb = m.kraj.get(rok - 1, {}), m.kraj.get(rok, {})
        best = None
        for t7 in m.by_g:
            j = m.jedn.get("g" + t7) or {}
            a, b = j.get(rok - 1) or {}, j.get(rok) or {}
            if not all(p in a and p in b and p in ka and p in kb for p in ("pol", "mat")):
                continue
            if any(x[p]["liczone"] or x[p]["n"] < MIN_ZDAJACYCH for x in (a, b) for p in ("pol", "mat")):
                continue
            da = (a["pol"]["sr"] + a["mat"]["sr"] - ka["pol"] - ka["mat"]) / 2
            db = (b["pol"]["sr"] + b["mat"]["sr"] - kb["pol"] - kb["mat"]) / 2
            if best is None or db - da > best[0]:
                best = (db - da, t7, da, db, b["pol"]["n"])
        if best:
            sk, t7, da, db, n = best
            karty.append(("wykres", f"{_pp(sk)} pkt", f"Największy skok wyników w rok: {m.g_forma(t7)}",
                          f"Średni wynik z polskiego i matematyki względem Polski: {_pp(da)} pkt proc. w {rok - 1}, "
                          f"{_pp(db)} pkt proc. w {rok} ({liczba(n)} zdających). Liczyliśmy gminy z co najmniej {MIN_ZDAJACYCH} zdającymi.",
                          m.g_url(t7), "Ranking szkół w gminie"))
    # 2. najlepsza matematyka wśród 10 największych miast
    mia = [(m.jedn_w("g" + t, rok, "mat"), t) for t in m.duze_miasta(10)]
    mia = [(v["sr"], t) for v, t in mia if v]
    if mia:
        v, t = max(mia)
        k = m.kraj.get(rok, {}).get("mat")
        karty.append(("kalk", proc(v), f"Najlepsza matematyka wśród 10 największych miast: {m.g_nazwa(t)}",
                      f"Średni wynik egzaminu ósmoklasisty z matematyki {rok}" + (f"; w Polsce {proc(k)}." if k is not None else "."),
                      m.g_url(t), f"Szkoły: {m.g_nazwa(t)}"))
    # 3. szkoły powyżej średniej krajowej we wszystkich trzech przedmiotach
    k3 = m.kraj.get(rok, {})
    trzy = [m.d.wyniki[s["rspo"]][rok] for s in m.d.szkoly
            if all(p in ((m.d.wyniki.get(s["rspo"]) or {}).get(rok) or {}) for p in D.GLOWNE)]
    if trzy and all(p in k3 for p in D.GLOWNE):
        pw = sum(1 for w in trzy if all(w[p][1] > k3[p] for p in D.GLOWNE))
        karty.append(("ok", f"{round(100 * pw / len(trzy))}%", "szkół powyżej średniej w Polsce we wszystkich trzech przedmiotach",
                      f"{liczba(pw)} z {liczba(len(trzy))} szkół z wynikami z polskiego, matematyki i angielskiego w {rok}.",
                      "/wyniki-egzaminu-osmoklasisty/", "Wyniki egzaminu w Polsce"))
    if not karty:
        return ""
    return ('<ul class="ck-l">' + "".join(
        f'<li class="ck"><span class="ck-i">{ic(i)}</span><b class="ck-v">{esc(v)}</b><h3>{esc(t)}</h3><p>{esc(o)}</p>'
        f'<a href="{u}">{esc(a)}</a></li>' for i, v, t, o, u, a in karty) + "</ul>")


def miasta(m):
    """Kafle największych miast z najwyższą oceną w mieście."""
    out = []
    for t in m.duze_miasta():
        rk = O.ranking(m.by_g[t])
        naj = rk[0][1]["oc"]["t"] if rk else None
        out.append(f'<li><a href="{m.g_url(t)}"><b>{esc(m.g_nazwa(t))}</b><span>{szk(len(m.by_g[t]))}'
                   + (f' · najwyżej {O.fmt(naj)}' if naj is not None else "") + "</span></a></li>")
    return '<ul class="miasta">' + "".join(out) + "</ul>"


def tokeny(m):
    dalej = kafle_dalej([
        ("ksiazka", "/poradniki/", "Poradniki dla rodziców", "Jak wybrać szkołę, jak czytać stanin i wyniki egzaminu"),
        ("porownaj", "/porownaj/", "Porównaj szkoły", "Kilka szkół obok siebie: ocena, wyniki, staniny"),
        ("ranking", "/ranking/", "Ranking szkół w Polsce", f"Najwyżej oceniane szkoły z lat {m.lata_txt()}"),
        ("wykres", "/wyniki-egzaminu-osmoklasisty/", f"Wyniki egzaminu {m.rok}", "Polska, województwa, skale staninowe")])
    return {"DALEJ_GLOWNA": dalej, "LICZNIKI": liczniki(m), "MAPA_WOJ": mapa_woj(m), "WOJ_PANELE": panele_woj(m), "CIEKAWOSTKI": ciekawostki(m),
            "MIASTA_K": miasta(m)}
