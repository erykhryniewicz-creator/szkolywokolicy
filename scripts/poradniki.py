"""Liczby i tabele do poradników (site/pages/poradnik-*.html) liczone z danych przy każdym buildzie.

Teksty poradników są w plikach HTML, a każda liczba z naszych danych trafia do nich przez token {{P_…}}, żeby po
aktualizacji danych tekst nie rozjechał się z tabelami. Rok podsumowania jest stały (ROK_PODSUMOWANIA): poradnik
„Wyniki egzaminu ósmoklasisty 2026” ma pokazywać 2026, a nie ostatni rok w danych.
"""
from collections import Counter

import dane as D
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
    return out
