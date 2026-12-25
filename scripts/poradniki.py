"""Liczby i tabele do poradników (site/pages/poradnik-*.html) liczone z danych przy każdym buildzie.

Teksty poradników są w plikach HTML, a każda liczba z naszych danych trafia do nich przez token {{P_…}}, żeby po
aktualizacji danych tekst nie rozjechał się z tabelami. Rok podsumowania jest stały (ROK_PODSUMOWANIA): poradnik
„Wyniki egzaminu ósmoklasisty 2026” ma pokazywać 2026, a nie ostatni rok w danych.
"""
from collections import Counter

import dane as D
import ocena as O
import rejestr as R
import strony as S

ROK_PODSUMOWANIA = 2026
MIASTA_N = 10


def _proc(x):
    return S.proc(x)


def _wazona(szkoly, d, rok, p):
    """Średnia ważona liczbą zdających ze szkół (wyniki opublikowane, czyli co najmniej 5 zdających)."""
    n = t = 0
    for s in szkoly:
        v = (d.wyniki.get(s["rspo"]) or {}).get(rok, {}).get(p)
        if v:
            n += v[0]
            t += v[0] * v[1]
    return (t / n if n else None), n


def tabela_staniny_rok(d, rok):
    t = d.staniny.get(rok) or {}
    if not all(p in t for p in D.GLOWNE):
        return '<p class="note">Brak pełnych skal staninowych CKE dla tego roku.</p>'
    rows = []
    for i in range(9):
        a = t["pol"]["przedzialy"][i][0]
        komorki = "".join(f'<td>{t[p]["przedzialy"][i][1]}–{t[p]["przedzialy"][i][2]}%</td>' for p in D.GLOWNE)
        rows.append(f'<tr><th scope="row"><span class="st st{a}">{a}</span> {D.STANINY[a]}</th>{komorki}</tr>')
    return (f'<div class="tt-w"><table class="tt"><caption>Skale staninowe średnich wyników szkół, egzamin ósmoklasisty {rok} '
            '(sprawozdania CKE, tabela 6)</caption><thead><tr><th scope="col">Stanin</th>'
            + "".join(f'<th scope="col">{D.PRZEDMIOTY[p][1]}</th>' for p in D.GLOWNE) + f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def tabela_staniny_lata(d, p):
    lata = [r for r in sorted(d.staniny) if p in d.staniny[r] and not d.staniny[r][p].get("przyklad")]
    if not lata:
        return ""
    rows = []
    for i in range(9):
        a = i + 1
        komorki = "".join(f'<td>{d.staniny[r][p]["przedzialy"][i][1]}–{d.staniny[r][p]["przedzialy"][i][2]}%</td>' for r in lata)
        rows.append(f'<tr><th scope="row"><span class="st st{a}">{a}</span> {D.STANINY[a]}</th>{komorki}</tr>')
    return (f'<div class="tt-w"><table class="tt"><caption>{D.PRZEDMIOTY[p][0].capitalize()}: przedziały staninów szkół w kolejnych latach</caption>'
            '<thead><tr><th scope="col">Stanin</th>' + "".join(f'<th scope="col">{r}</th>' for r in lata)
            + f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def rozklad_staninow(d, rok):
    """Ile szkół z naszych danych (z opublikowanym wynikiem) trafiło do każdego stanina – sprawdzenie skali CKE na danych."""
    licz = {p: Counter() for p in D.GLOWNE}
    for s in d.szkoly:
        w = (d.wyniki.get(s["rspo"]) or {}).get(rok) or {}
        for p in D.GLOWNE:
            if p in w:
                st = d.stanin(rok, p, w[p][1])
                if st:
                    licz[p][st] += 1
    rows = []
    for a in range(1, 10):
        komorki = []
        for p in D.GLOWNE:
            tot = sum(licz[p].values())
            komorki.append(f'<td>{100 * licz[p][a] / tot:.0f}%</td>'.replace(".", ",") if tot else "<td>–</td>")
        rows.append(f'<tr><th scope="row"><span class="st st{a}">{a}</span></th>{"".join(komorki)}</tr>')
    n = {p: sum(licz[p].values()) for p in D.GLOWNE}
    return (f'<div class="tt-w"><table class="tt"><caption>Odsetek szkół w każdym staninie, {rok} (szkoły z opublikowanym wynikiem w naszych danych: '
            f'polski {S.liczba(n["pol"])}, matematyka {S.liczba(n["mat"])}, angielski {S.liczba(n["ang"])})</caption><thead><tr><th scope="col">Stanin</th>'
            + "".join(f'<th scope="col">{D.PRZEDMIOTY[p][1]}</th>' for p in D.GLOWNE) + f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'), licz


def tokeny(m):
    d = m.d
    out = {}
    rok = ROK_PODSUMOWANIA if ROK_PODSUMOWANIA in d.lata else m.rok
    out["P_ROK"] = str(rok)

    # ---- staniny
    out["P_STANINY_ROK"] = tabela_staniny_rok(d, rok)
    out["P_STANINY_MAT_LATA"] = tabela_staniny_lata(d, "mat")
    tab, licz = rozklad_staninow(d, rok)
    out["P_ROZKLAD_STANINOW"] = tab
    tot = sum(licz["pol"].values()) or 1
    out["P_ST5_POL"] = f"{100 * licz['pol'][5] / tot:.0f}%".replace(".", ",")
    st = d.staniny.get(rok, {}).get("mat")
    st24 = d.staniny.get(2024, {}).get("mat")
    if st and st24:
        out["P_MAT_ST5_TERAZ"] = f'{st["przedzialy"][4][1]}–{st["przedzialy"][4][2]}%'
        out["P_MAT_ST5_2024"] = f'{st24["przedzialy"][4][1]}–{st24["przedzialy"][4][2]}%'
        x = 47   # przykład: ten sam wynik procentowy w dwóch latach, różne staniny
        out["P_MAT_PRZYKLAD_ST_2024"] = str(d.stanin(2024, "mat", x))
        out["P_MAT_PRZYKLAD_ST_TERAZ"] = str(d.stanin(rok, "mat", x))
    else:
        for k in ("P_MAT_ST5_TERAZ", "P_MAT_ST5_2024", "P_MAT_PRZYKLAD_ST_2024", "P_MAT_PRZYKLAD_ST_TERAZ"):
            out[k] = "–"

    # ---- Polska i województwa w roku podsumowania
    kraj = m.jedn.get("kraj", {})
    rows = []
    for r in sorted(kraj):
        cells = "".join(f'<td>{_proc(kraj[r][p]["sr"]) if p in kraj[r] else "–"}</td>' for p in D.GLOWNE)
        n = kraj[r].get("pol", {}).get("n")
        rows.append(f'<tr><th scope="row">{r}</th>{cells}<td>{S.liczba(n) if n else "–"}</td></tr>')
    out["P26_KRAJ_LATA"] = ('<div class="tt-w"><table class="tt"><caption>Średnie wyniki w Polsce (średnia ważona z województw, dane CIE)</caption>'
                            '<thead><tr><th scope="col">Rok</th>' + "".join(f'<th scope="col">{D.PRZEDMIOTY[p][1]}</th>' for p in D.GLOWNE)
                            + f'<th scope="col">zdający polski</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
    k = kraj.get(rok, {})
    for p in D.GLOWNE:
        out[f"P26_KRAJ_{p.upper()}"] = _proc(k.get(p, {}).get("sr"))
    # punkty rekrutacyjne za egzamin przy wynikach równych średnim krajowym: polski i matematyka × 0,35, język obcy × 0,3
    # (§ 3 rozporządzenia MEN z 3.04.2025, Dz.U. poz. 464); ze średnich zaokrąglonych tak jak w tekście (do 0,1)
    if all(k.get(p, {}).get("sr") is not None for p in D.GLOWNE):
        pkt = sum(w * round(k[p]["sr"], 1) for p, w in (("pol", 0.35), ("mat", 0.35), ("ang", 0.3)))
        out["P26_PKT_KRAJ"] = f"{pkt:.1f}".replace(".", ",")
    else:
        out["P26_PKT_KRAJ"] = "–"
    out["P26_N_POL"] = S.liczba(k.get("pol", {}).get("n", 0))
    out["P26_N_ANG"] = S.liczba(k.get("ang", {}).get("n", 0))
    woj = {w: {p: (m.jedn_w("w" + w, rok, p) or {}).get("sr") for p in D.GLOWNE} for w in m.by_woj}
    for p in D.GLOWNE:
        ok = [w for w in woj if woj[w][p] is not None]
        if not ok:
            out[f"P26_WOJ_MAX_{p.upper()}"] = out[f"P26_WOJ_MIN_{p.upper()}"] = "–"
            continue
        mx = max(ok, key=lambda w: woj[w][p])
        mn = min(ok, key=lambda w: woj[w][p])
        out[f"P26_WOJ_MAX_{p.upper()}"] = f'<a href="{m.woj_url(mx)}">{S.esc(m.woj_nazwa(mx))}</a> ({_proc(woj[mx][p])})'
        out[f"P26_WOJ_MIN_{p.upper()}"] = f'<a href="{m.woj_url(mn)}">{S.esc(m.woj_nazwa(mn))}</a> ({_proc(woj[mn][p])})'
        out[f"P26_WOJ_ROZPIETOSC_{p.upper()}"] = f"{woj[mx][p] - woj[mn][p]:.1f}".replace(".", ",")
    rows = []
    for w in sorted(m.by_woj, key=lambda w: -(woj[w]["mat"] or 0)):
        cells = "".join(f'<td>{_proc(woj[w][p])}</td>' for p in D.GLOWNE)
        rows.append(f'<tr><th scope="row"><a href="{m.woj_url(w)}">{S.esc(m.woj_nazwa(w))}</a></th>{cells}</tr>')
    out["P26_WOJ"] = (f'<div class="tt-w"><table class="tt"><caption>Województwa, egzamin ósmoklasisty {rok}, od najwyższego wyniku z matematyki</caption>'
                      '<thead><tr><th scope="col">Województwo</th>' + "".join(f'<th scope="col">{D.PRZEDMIOTY[p][1]}</th>' for p in D.GLOWNE)
                      + f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')

    # ---- największe miasta (gminy miejskie z największą liczbą zdających z polskiego)
    miasta = []
    for t in m.by_g:
        if m.gm.g[t]["typ"] != "gmina miejska":
            continue
        v = m.jedn_w("g" + t, rok, "pol")
        if v:
            miasta.append((v["n"], t))
    miasta = [t for _, t in sorted(miasta, reverse=True)[:MIASTA_N]]
    rows = []
    for t in miasta:
        cells = "".join(f'<td>{_proc((m.jedn_w("g" + t, rok, p) or {}).get("sr"))}</td>' for p in D.GLOWNE)
        n = m.jedn_w("g" + t, rok, "pol")["n"]
        rows.append(f'<tr><th scope="row"><a href="{m.g_url(t)}">{S.esc(m.g_nazwa(t))}</a></th>{cells}<td>{S.liczba(n)}</td></tr>')
    kr = "".join(f'<td>{_proc(k.get(p, {}).get("sr"))}</td>' for p in D.GLOWNE)
    out["P26_MIASTA"] = (f'<div class="tt-w"><table class="tt"><caption>{MIASTA_N} miast z największą liczbą zdających, egzamin ósmoklasisty {rok}</caption>'
                         '<thead><tr><th scope="col">Miasto</th>' + "".join(f'<th scope="col">{D.PRZEDMIOTY[p][1]}</th>' for p in D.GLOWNE)
                         + f'<th scope="col">zdający polski</th></tr></thead><tbody>{"".join(rows)}'
                         f'<tr class="tt-wyr"><th scope="row">Polska</th>{kr}<td>{out["P26_N_POL"]}</td></tr></tbody></table></div>')
    lepsze = sum(1 for t in miasta if (m.jedn_w("g" + t, rok, "mat") or {}).get("sr", 0) > (k.get("mat", {}).get("sr") or 100))
    out["P26_MIASTA_POWYZEJ_MAT"] = str(lepsze)
    out["P26_MIASTA_N"] = str(len(miasta))

    # ---- szkoły z wynikiem w roku podsumowania, publiczne i niepubliczne
    z_wyn = [s for s in d.szkoly if rok in (d.wyniki.get(s["rspo"]) or {})]
    out["P26_N_SZKOL_WYN"] = S.liczba(len(z_wyn))
    pub = [s for s in d.szkoly if s["pub"]]
    npub = [s for s in d.szkoly if not s["pub"]]
    out["P_N_PUB"] = S.liczba(len(pub))
    out["P_N_NPUB"] = S.liczba(len(npub))
    out["P_PROC_NPUB"] = f"{100 * len(npub) / max(1, len(d.szkoly)):.0f}%"
    publiczne_organy = ("gmina", "miasto na prawach powiatu", "powiat", "samorząd województwa", "minister", "")
    out["P_N_PUB_NIESAMORZAD"] = S.liczba(sum(1 for s in pub if s.get("organ") not in publiczne_organy))
    for nazwa, grupa in (("PUB", pub), ("NPUB", npub)):
        for p in D.GLOWNE:
            sr, n = _wazona(grupa, d, rok, p)
            out[f"P26_{nazwa}_{p.upper()}"] = _proc(sr)
        out[f"P26_{nazwa}_N"] = S.liczba(_wazona(grupa, d, rok, "pol")[1])
        out[f"P26_{nazwa}_SZKOL_WYN"] = S.liczba(sum(1 for s in grupa if rok in (d.wyniki.get(s["rspo"]) or {})))
    organy = Counter(s.get("organ") or "nie podano" for s in npub)
    rows = "".join(f'<tr><th scope="row">{S.esc(o)}</th><td>{S.liczba(c)}</td></tr>' for o, c in organy.most_common(8))
    out["P_ORGANY_NPUB"] = ('<div class="tt-w"><table class="tt"><caption>Kto prowadzi niepubliczne szkoły podstawowe (RSPO, rodzaj organu prowadzącego)</caption>'
                           f'<thead><tr><th scope="col">Organ prowadzący</th><th scope="col">Szkoły</th></tr></thead><tbody>{rows}</tbody></table></div>')
    out["P_N_SPOLECZNE"] = S.liczba(sum(1 for s in d.szkoly if "spoleczn" in R.fold(s["nazwa"])))
    npub_malo = sum(1 for s in npub if s["oc"]["malo"])
    npub_oc = sum(1 for s in npub if s["oc"]["t"] is not None)
    out["P_NPUB_OC"] = S.liczba(npub_oc)
    out["P_NPUB_MALO"] = S.liczba(npub_malo)
    pub_oc = sum(1 for s in pub if s["oc"]["t"] is not None)
    out["P_PUB_OC"] = S.liczba(pub_oc)
    out["P_PUB_MALO"] = S.liczba(sum(1 for s in pub if s["oc"]["malo"]))

    # ---- małe szkoły
    male = [s for s in z_wyn if (d.wyniki[s["rspo"]][rok].get("pol") or (0,))[0] < 15]
    out["P26_MALE"] = S.liczba(len(male))
    out["P_BEZ_OCENY"] = S.liczba(len(d.szkoly) - m.n_ocen)
    out.update(najlepsze_w_miastach(m))
    out.update(z_paskiem(m))
    out.update(miasto_wies(m, rok, k))
    out.update(ranking_gmin(m, rok, k))
    return out


def _miasta_20(m):
    """20 gmin miejskich z największą liczbą szkół z oceną (duże miasta)."""
    miasta = [(sum(1 for s in m.by_g[t] if s["oc"]["t"] is not None), t) for t in m.by_g if m.gm.g[t]["typ"] == "gmina miejska"]
    return [t for _, t in sorted(miasta, reverse=True)[:20]]


def najlepsze_w_miastach(m):
    """Najlepsza szkoła (1. miejsce w rankingu miasta), liczba szkół „z paskiem” i link do rankingu miasta."""
    rows, n_pasek = [], 0
    for t in _miasta_20(m):
        szk = m.by_g[t]
        rk = O.ranking(szk)
        if not rk:
            continue
        _, best = rk[0]
        pasek = sum(1 for s in szk if (s["oc"]["t"] or 0) >= 90)
        n_pasek += pasek
        rows.append(f'<tr><th scope="row"><a href="{m.g_url(t)}">Ranking szkół {S.esc(m.g_nazwa(t))}</a></th>'
                    f'<td data-l="Szkoły z oceną">{S.liczba(len(rk))}</td>'
                    f'<td data-l="1. miejsce"><a href="{m.sciezka[best["rspo"]]}">{S.esc(best["nazwa"])}</a> <b>{O.fmt(best["oc"]["t"])}</b></td>'
                    f'<td data-l="Z paskiem (9,0+)">{S.liczba(pasek)}</td></tr>')
    tab = (f'<div class="tt-w"><table class="tt"><caption>Najlepsze szkoły podstawowe w 20 dużych miastach: 1. miejsce w rankingu miasta '
           f'(ocena wyników egzaminu ósmoklasisty z lat {m.lata_txt()}) i liczba szkół z oceną 9,0 lub wyższą</caption>'
           '<thead><tr><th scope="col">Miasto</th><th scope="col">Szkoły z oceną</th><th scope="col">1. miejsce i ocena</th>'
           f'<th scope="col">Z paskiem</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
    return {"P_TAB_NAJLEPSZE_MIASTA": tab, "P_MIASTA20_PASEK": S.liczba(n_pasek), "P_MIASTA20_N": str(len(rows))}


def z_paskiem(m):
    """Szkoły z oceną 9,0+ w województwach: ile i jaki to odsetek ocenianych szkół."""
    rows, wsz_p, wsz_o = [], 0, 0
    dane = []
    for w, szk in m.by_woj.items():
        oc = [s for s in szk if s["oc"]["t"] is not None]
        p = sum(1 for s in oc if s["oc"]["t"] >= 90)
        wsz_p += p
        wsz_o += len(oc)
        dane.append((w, len(oc), p))
    dane.sort(key=lambda x: -(x[2] / x[1] if x[1] else 0))
    for w, n, p in dane:
        rows.append(f'<tr><th scope="row"><a href="/ranking/{m.woj_slug[w]}/">Ranking – woj. {S.esc(m.woj_nazwa(w))}</a></th>'
                    f'<td data-l="Szkoły z oceną">{S.liczba(n)}</td><td data-l="Z paskiem">{S.liczba(p)}</td>'
                    f'<td data-l="Odsetek">{f"{100 * p / n:.1f}".replace(".", ",")}%</td></tr>' if n else "")
    tab = ('<div class="tt-w"><table class="tt"><caption>Szkoły podstawowe „z paskiem” (ocena 9,0 i wyżej) w województwach, '
           'od największego odsetka</caption><thead><tr><th scope="col">Województwo</th><th scope="col">Szkoły z oceną</th>'
           f'<th scope="col">Z paskiem</th><th scope="col">Odsetek</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
    naj = dane[0] if dane else None
    return {"P_TAB_PASEK_WOJ": tab, "P_PASEK_N": S.liczba(wsz_p), "P_PASEK_OC": S.liczba(wsz_o),
            "P_PASEK_PROC": f"{100 * wsz_p / max(1, wsz_o):.1f}%".replace(".", ","),
            "P_PASEK_NAJ_WOJ": S.esc(m.woj_nazwa(naj[0])) if naj else "",
            "P_PASEK_NAJ_PROC": f"{100 * naj[2] / max(1, naj[1]):.1f}%".replace(".", ",") if naj else ""}


def miasto_wies(m, rok, kraj):
    """Średnie wyniki egzaminu ósmoklasisty (ważone liczbą zdających) w szkołach z gmin miejskich, miejsko-wiejskich i wiejskich."""
    d = m.d
    grupy = {"gmina miejska": [], "gmina miejsko-wiejska": [], "gmina wiejska": []}
    for t, szk in m.by_g.items():
        typ = m.gm.g[t]["typ"]
        if typ in grupy:
            grupy[typ] += szk
    nazwy = {"gmina miejska": "miasta (gminy miejskie)", "gmina miejsko-wiejska": "gminy miejsko-wiejskie", "gmina wiejska": "wsie (gminy wiejskie)"}
    rows, out = [], {}
    for typ, szk in grupy.items():
        cells = []
        for p in D.GLOWNE:
            sr, _ = _wazona(szk, d, rok, p)
            cells.append(f"<td>{_proc(sr)}</td>")
            out[f"P_MW_{typ.split()[-1].replace('-', '_').upper()}_{p.upper()}"] = _proc(sr)
        n = _wazona(szk, d, rok, "pol")[1]
        out[f"P_MW_{typ.split()[-1].replace('-', '_').upper()}_N"] = S.liczba(n)
        out[f"P_MW_{typ.split()[-1].replace('-', '_').upper()}_SZK"] = S.liczba(sum(1 for s in szk if rok in (d.wyniki.get(s["rspo"]) or {})))
        rows.append(f'<tr><th scope="row">{nazwy[typ]}</th>{"".join(cells)}<td>{S.liczba(n)}</td></tr>')
    kr = "".join(f'<td>{_proc(kraj.get(p, {}).get("sr"))}</td>' for p in D.GLOWNE)
    tab = (f'<div class="tt-w"><table class="tt"><caption>Średnie wyniki egzaminu ósmoklasisty {rok} według rodzaju gminy, w której leży szkoła '
           '(średnia ważona liczbą zdających)</caption><thead><tr><th scope="col">Szkoły w</th>'
           + "".join(f'<th scope="col">{D.PRZEDMIOTY[p][1]}</th>' for p in D.GLOWNE)
           + f'<th scope="col">zdający polski</th></tr></thead><tbody>{"".join(rows)}'
           f'<tr class="tt-wyr"><th scope="row">Polska</th>{kr}<td></td></tr></tbody></table></div>')
    out["P_TAB_MIASTO_WIES"] = tab
    return out


GM_PROG = 100   # ranking gmin: co najmniej tylu zdających egzamin z polskiego w gminie
GM_TOP = 20


def _f1(x):
    return f"{x:.1f}".replace(".", ",")


def ranking_gmin(m, rok, kraj):
    """Ranking gmin według średniej z trzech przedmiotów (polski, matematyka, angielski; wyniki gmin z CIE): pierwsza
    dwudziestka w Polsce (gminy z co najmniej GM_PROG zdającymi), najlepsza gmina w każdym województwie i miasta na
    prawach powiatu (TERYT: kod powiatu 61 i wyżej)."""
    wiersze = []
    for t in m.by_g:
        v = {p: m.jedn_w("g" + t, rok, p) for p in D.GLOWNE}
        if not all(v.values()):
            continue
        wiersze.append({"t": t, "v": v, "n": v["pol"]["n"], "sr": sum(v[p]["sr"] for p in D.GLOWNE) / len(D.GLOWNE)})
    wiersze.sort(key=lambda r: (-r["sr"], -r["n"], R.pl_key(m.g_nazwa(r["t"]))))
    duze = [r for r in wiersze if r["n"] >= GM_PROG]
    kraj_sr = (sum(kraj[p]["sr"] for p in D.GLOWNE) / len(D.GLOWNE)) if all(p in kraj for p in D.GLOWNE) else None
    typy = {"gmina miejska": "miejska", "gmina miejsko-wiejska": "miejsko-wiejska", "gmina wiejska": "wiejska"}

    def link(t):
        return f'<a href="{m.g_url(t)}">{S.esc(m.g_forma(t))}</a>'

    def komorki(r):
        return "".join(f'<td data-l="{D.PRZEDMIOTY[p][1]}">{_proc(r["v"][p]["sr"])}</td>' for p in D.GLOWNE)

    glowa = "".join(f'<th scope="col">{D.PRZEDMIOTY[p][1]}</th>' for p in D.GLOWNE)
    kr = "".join(f'<td>{_proc(kraj.get(p, {}).get("sr"))}</td>' for p in D.GLOWNE)
    out = {"P_GM_PROG": str(GM_PROG), "P_GM_WSZ": S.liczba(len(wiersze)), "P_GM_N": S.liczba(len(duze)),
           "P_GM_KRAJ_SR": _proc(kraj_sr) if kraj_sr is not None else "–"}

    top = duze[:GM_TOP]
    rows = []
    for i, r in enumerate(top, 1):
        rows.append(f'<tr><td data-l="Miejsce">{i}</td><th scope="row">{link(r["t"])}</th>'
                    f'<td data-l="Województwo">{S.esc(m.woj_nazwa(r["t"][:2]))}</td><td data-l="Rodzaj">{typy.get(m.gm.g[r["t"]]["typ"], "")}</td>'
                    f'{komorki(r)}<td data-l="Średnia z 3"><b>{_proc(r["sr"])}</b></td><td data-l="Zdający">{S.liczba(r["n"])}</td></tr>')
    out["P_TAB_GM_TOP"] = (f'<div class="tt-w"><table class="tt"><caption>{len(top)} gmin z najwyższą średnią z trzech przedmiotów, egzamin ósmoklasisty {rok} '
                           f'(gminy, w których egzamin z polskiego pisało co najmniej {GM_PROG} uczniów)</caption><thead><tr><th scope="col">Miejsce</th>'
                           f'<th scope="col">Gmina</th><th scope="col">Województwo</th><th scope="col">Rodzaj gminy</th>{glowa}'
                           f'<th scope="col">Średnia z 3</th><th scope="col">Zdający</th></tr></thead><tbody>{"".join(rows)}'
                           f'<tr class="tt-wyr"><td></td><th scope="row">Polska</th><td></td><td></td>{kr}<td><b>{out["P_GM_KRAJ_SR"]}</b></td><td></td></tr>'
                           '</tbody></table></div>')
    for i, r in enumerate(top[:3], 1):
        out[f"P_GM_{i}"] = link(r["t"])
        out[f"P_GM_{i}_SR"] = _proc(r["sr"])
        out[f"P_GM_{i}_WOJ"] = S.esc(m.woj_nazwa(r["t"][:2]))
    if top:
        for p in D.GLOWNE:
            out[f"P_GM_1_{p.upper()}"] = _proc(top[0]["v"][p]["sr"])
    woj = Counter(m.woj_nazwa(r["t"][:2]) for r in top)
    (w1, n1), (w2, n2) = (woj.most_common(2) + [("", 0), ("", 0)])[:2]
    out.update({"P_GM_TOP_WOJ1": S.esc(w1), "P_GM_TOP_WOJ1_N": str(n1), "P_GM_TOP_WOJ2": S.esc(w2), "P_GM_TOP_WOJ2_N": str(n2),
                "P_GM_TOP_N": str(len(top)),
                "P_GM_TOP_WIEJSKIE": str(sum(1 for r in top if m.gm.g[r["t"]]["typ"] == "gmina wiejska")),
                "P_GM_TOP_MIEJSKIE": str(sum(1 for r in top if m.gm.g[r["t"]]["typ"] == "gmina miejska"))})
    if duze:
        out["P_GM_MIN_SR"] = _proc(duze[-1]["sr"])
        out["P_GM_ROZPIETOSC"] = _f1(duze[0]["sr"] - duze[-1]["sr"])
    else:
        out["P_GM_MIN_SR"] = out["P_GM_ROZPIETOSC"] = "–"
    out["P_GM_POW_KRAJ"] = S.liczba(sum(1 for r in duze if kraj_sr is not None and r["sr"] > kraj_sr))
    pow3 = sum(1 for r in wiersze if all(r["v"][p]["sr"] > kraj.get(p, {}).get("sr", 100) for p in D.GLOWNE))
    out["P_GM_POW3"] = S.liczba(pow3)
    out["P_GM_POW3_PROC"] = f"{100 * pow3 / max(1, len(wiersze)):.0f}%"

    rows = []
    for w in sorted(m.by_woj, key=lambda w: R.pl_key(m.woj_nazwa(w))):
        lw = [r for r in duze if r["t"][:2] == w]
        if not lw:
            continue
        r = lw[0]
        rows.append(f'<tr><th scope="row"><a href="{m.woj_url(w)}">{S.esc(m.woj_nazwa(w))}</a></th><td data-l="Najlepsza gmina">{link(r["t"])}</td>'
                    f'{komorki(r)}<td data-l="Średnia z 3"><b>{_proc(r["sr"])}</b></td><td data-l="Gminy w zestawieniu">{S.liczba(len(lw))}</td></tr>')
    out["P_TAB_GM_WOJ"] = (f'<div class="tt-w"><table class="tt"><caption>Gmina z najwyższą średnią z trzech przedmiotów w każdym województwie, egzamin ósmoklasisty {rok} '
                           f'(gminy z co najmniej {GM_PROG} zdającymi)</caption><thead><tr><th scope="col">Województwo</th><th scope="col">Najlepsza gmina</th>'
                           f'{glowa}<th scope="col">Średnia z 3</th><th scope="col">Gminy w zestawieniu</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')

    npp = [r for r in wiersze if r["t"][2:4].isdigit() and int(r["t"][2:4]) >= 61]
    rows = []
    for i, r in enumerate(npp, 1):
        rows.append(f'<tr><td data-l="Miejsce">{i}</td><th scope="row">{link(r["t"])}</th>{komorki(r)}'
                    f'<td data-l="Średnia z 3"><b>{_proc(r["sr"])}</b></td><td data-l="Zdający">{S.liczba(r["n"])}</td></tr>')
    out["P_TAB_GM_MIASTA"] = (f'<div class="tt-w"><table class="tt"><caption>Miasta na prawach powiatu według średniej z trzech przedmiotów, egzamin ósmoklasisty {rok}</caption>'
                              f'<thead><tr><th scope="col">Miejsce</th><th scope="col">Miasto</th>{glowa}<th scope="col">Średnia z 3</th>'
                              f'<th scope="col">Zdający</th></tr></thead><tbody>{"".join(rows)}'
                              f'<tr class="tt-wyr"><td></td><th scope="row">Polska</th>{kr}<td><b>{out["P_GM_KRAJ_SR"]}</b></td><td></td></tr></tbody></table></div>')
    out["P_GM_NPP_N"] = str(len(npp))
    out["P_GM_NPP_MIN_N"] = S.liczba(min((r["n"] for r in npp), default=0))
    for i, r in enumerate(npp[:3], 1):
        out[f"P_GM_NPP_{i}"] = link(r["t"])
        out[f"P_GM_NPP_{i}_SR"] = _proc(r["sr"])
    out["P_GM_NPP_POW_KRAJ"] = str(sum(1 for r in npp if kraj_sr is not None and r["sr"] > kraj_sr))
    return out
