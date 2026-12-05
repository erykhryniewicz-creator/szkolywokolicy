"""Strona główna: liczniki, karta „Najlepsze szkoły podstawowe” (Polska albo województwo do wyboru), ciekawostki z danych.

Wszystko liczone przy budowaniu z tych samych danych co reszta serwisu (RSPO + wyniki egzaminu ósmoklasisty).
Bez stylów i skryptów inline: wybór województwa przełącza nav.js (bez skryptu: Polska i linki do rankingów województw).
"""
import dane as D
import ocena as O
import rejestr as R
from strony import PASEK_OPIS, esc, ic, kafle_dalej, liczba, ocena_znak, pasek_odznaka, proc, szk

MIN_ZDAJACYCH = 100              # ciekawostka o skoku wyników: gminy z co najmniej tylu zdającymi w obu latach


def _pp(x):
    """Różnica w punktach procentowych ze znakiem: +4,1 / −0,4."""
    s = f"{abs(x):.1f}".replace(".", ",")
    return ("+" if x >= 0.05 else "−" if x <= -0.05 else "±") + s


def top_szkoly(m, ile=5):
    """Karta „Najlepsze szkoły podstawowe” w prawej kolumnie strony głównej: wybór „Cała Polska” albo województwo
    (select; przełącza nav.js), pięć pierwszych miejsc rankingu, „Pełny ranking” i „Szkoły w Twojej okolicy”.
    Bez skryptu: lista Polski i linki do rankingów województw."""
    wojs = sorted(m.by_woj, key=lambda w: R.pl_key(m.woj_nazwa(w)))
    zakresy = [("pl", "Cała Polska", m.d.szkoly, "/ranking/")] + [
        (w, f"woj. {m.woj_nazwa(w)}", m.by_woj[w], f"/ranking/{m.woj_slug[w]}/") for w in wojs]
    panele = []
    for k, nazwa, szkoly, url in zakresy:
        rk = O.ranking(szkoly)[:ile]
        if not rk:
            continue
        li = "".join(
            f'<li><a class="tp" href="{m.sciezka[s["rspo"]]}"><span class="tp-m">{mm}.</span>'
            f'<span class="tp-b"><b>{esc(s["nazwa"])}</b><span>{esc(s["m"])}{(", " + esc(s["dz"])) if s.get("dz") else ""}</span></span>'
            f'{ocena_znak(s["oc"]["t"])}</a></li>'
            for mm, s in rk)
        leg = (f'<p class="pasek-leg">{pasek_odznaka()}<span>{PASEK_OPIS}.</span></p>'
               if any(s["oc"]["t"] >= 90 for _, s in rk) else "")
        panele.append(f'<div class="tp-p" data-top-panel="{k}"{"" if k == "pl" else " hidden"}>'
                      f'<ol class="tp-l" aria-label="Najlepsze szkoły: {esc(nazwa)}">{li}</ol>{leg}'
                      f'<p class="tp-a"><a class="btn" href="{url}">{ic("lista")}Pełny ranking</a>'
                      f'<a class="btn btn-j" href="#adres-h" data-do-pola>{ic("cel")}Szkoły w Twojej okolicy</a></p></div>')
    opcje = "".join(f'<option value="{k}">{esc(nazwa if k == "pl" else m.woj_nazwa(k))}</option>' for k, nazwa, _, _ in zakresy)
    linki = "".join(f'<li><a href="/ranking/{m.woj_slug[w]}/">{esc(m.woj_nazwa(w))}</a></li>' for w in wojs)
    return (f'<h2 class="hero-mh">Najlepsze szkoły podstawowe {m.rok}</h2>'
            f'<p class="tp-o">Według oceny wyników egzaminu ósmoklasisty z lat {m.lata_txt()}.</p>'
            f'<p class="tp-w" data-top-wybor hidden><label for="top-woj">Pokaż</label>'
            f'<select id="top-woj" data-top-woj>{opcje}</select></p>'
            + "".join(panele)
            + f'<nav class="tp-woj" data-top-linki aria-label="Rankingi województw"><p>Rankingi województw:</p><ul>{linki}</ul></nav>')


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
    return {"DALEJ_GLOWNA": dalej, "LICZNIKI": liczniki(m), "TOP_SZKOLY": top_szkoly(m), "CIEKAWOSTKI": ciekawostki(m),
            "MIASTA_K": miasta(m)}
