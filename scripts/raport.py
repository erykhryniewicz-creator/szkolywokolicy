"""Raport dla mediów: szkoły podstawowe i egzamin ósmoklasisty w liczbach i plik CSV z wynikami gmin (CC BY 4.0)."""
import csv
import html
import io
from collections import Counter, defaultdict

import dane as D
import rejestr as R

RAPORT_URL = "/raport-egzamin-osmoklasisty-2026/"
CSV_URL = "/dane/egzamin-osmoklasisty-gminy.csv"
CYT = "szkolywokolicy.pl na podstawie wyników CKE/CIE i rejestru RSPO"
LIC = "https://creativecommons.org/licenses/by/4.0/deed.pl"
PRZ = ("pol", "mat", "ang")
MIN_ZD = 100  # gminy w zestawieniach: co najmniej tylu zdających matematykę


def e(s):
    return html.escape(str(s), quote=False)


def p1(x):
    return "–" if x is None else f"{x:.1f}".replace(".", ",") + "%"


def pp(x):
    return f"{x:.1f}".replace(".", ",") + " punktu procentowego"


def L(n):
    return R.liczba(n)


def srednie(d, filtr):
    """Średnie ważone liczbą zdających ze szkół spełniających filtr (rok ostatni)."""
    rok = d.rok
    a = defaultdict(lambda: [0, 0.0])
    for s in d.szkoly:
        if not filtr(s):
            continue
        w = (d.wyniki.get(s["rspo"]) or {}).get(rok) or {}
        for p in PRZ:
            if p in w:
                n, sr = w[p]
                a[p][0] += n
                a[p][1] += n * sr
    return {p: (a[p][1] / a[p][0] if a[p][0] else None, a[p][0]) for p in PRZ}


def policz(m):
    d = m.d
    J = m.jedn
    rok = d.rok
    kraj = {p: J["kraj"][rok][p]["sr"] for p in PRZ}
    zd = J["kraj"][rok]["mat"]["n"]
    woj = {w: {p: J["w" + w][rok][p]["sr"] for p in PRZ} for w in d.gm.woj}
    typ = {t: srednie(d, lambda s, t=t: d.gm.g[s["t7"]]["typ"] == t) for t in ("gmina miejska", "gmina wiejska")}
    pub = {k: srednie(d, lambda s, k=k: s["pub"] == k) for k in (True, False)}
    gminy = []
    for t7 in m.by_g:
        j = (J.get("g" + t7) or {}).get(rok) or {}
        if all(p in j for p in PRZ) and j["mat"]["n"] >= MIN_ZD:
            gminy.append((t7, {p: j[p]["sr"] for p in PRZ}, j["mat"]["n"]))
    u = [s.get("uczniowie") for s in d.szkoly if s.get("uczniowie") is not None]
    return {"rok": rok, "kraj": kraj, "zd": zd, "woj": woj, "typ": typ, "pub": pub, "gminy": gminy,
            "n": len(d.szkoly), "npub": sum(not s["pub"] for s in d.szkoly), "z_wyn": sum(1 for s in d.szkoly if (d.wyniki.get(s["rspo"]) or {}).get(rok)),
            "ucz": sum(u), "male50": sum(1 for x in u if x < 50), "male100": sum(1 for x in u if x < 100)}


def wnioski(P, gm):
    k, rok = P["kraj"], P["rok"]
    out = [f"Egzamin ósmoklasisty {rok} pisało ok. {L(round(P['zd'], -3))} uczniów. Średnie wyniki w Polsce: polski {p1(k['pol'])}, "
           f"matematyka {p1(k['mat'])}, angielski {p1(k['ang'])}."]
    wm = sorted(P["woj"], key=lambda w: -P["woj"][w]["mat"])
    out.append(f"Najlepszą średnią z matematyki ma województwo {gm.woj[wm[0]]} ({p1(P['woj'][wm[0]]['mat'])}), najsłabszą {gm.woj[wm[-1]]} "
               f"({p1(P['woj'][wm[-1]]['mat'])}). Różnica: {pp(P['woj'][wm[0]]['mat'] - P['woj'][wm[-1]]['mat'])}.")
    mi, wi = P["typ"]["gmina miejska"], P["typ"]["gmina wiejska"]
    out.append(f"Uczniowie szkół w miastach (gminy miejskie) mają z angielskiego średnio {p1(mi['ang'][0])}, a na wsi (gminy wiejskie) "
               f"{p1(wi['ang'][0])} – różnica {pp(mi['ang'][0] - wi['ang'][0])}. Z matematyki: {p1(mi['mat'][0])} wobec {p1(wi['mat'][0])}.")
    pu, np_ = P["pub"][True], P["pub"][False]
    out.append(f"W szkołach niepublicznych średnia z matematyki to {p1(np_['mat'][0])}, w publicznych {p1(pu['mat'][0])}; "
               f"z angielskiego {p1(np_['ang'][0])} wobec {p1(pu['ang'][0])}. Niepublicznych jest {L(P['npub'])} z {L(P['n'])} szkół podstawowych.")
    out.append(f"W {L(P['male50'])} szkołach podstawowych uczy się mniej niż 50 uczniów, a w {L(P['male100'])} mniej niż 100.")
    gm_ = sorted(P["gminy"], key=lambda x: -x[1]["mat"])
    g0 = gm_[0]
    out.append(f"Spośród {L(len(P['gminy']))} gmin, w których matematykę pisało co najmniej {MIN_ZD} uczniów, najwyższa średnia jest w gminie "
               f"{e(gm.g[g0[0]]['name'])} (woj. {gm.woj[g0[0][:2]]}): {p1(g0[1]['mat'])}.")
    return out


def raport_csv(m, P):
    d, J, rok = m.d, m.jedn, P["rok"]
    gm = d.gm
    ile = Counter(s["t7"] for s in d.szkoly)
    npub = Counter(s["t7"] for s in d.szkoly if not s["pub"])
    ucz = Counter()
    for s in d.szkoly:
        ucz[s["t7"]] += s.get("uczniowie") or 0
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(["teryt", "gmina", "rodzaj_gminy", "powiat", "wojewodztwo", "szkoly_podstawowe", "niepubliczne", "uczniowie",
                f"zdajacy_matematyka_{rok}", f"sredni_wynik_polski_{rok}_proc", f"sredni_wynik_matematyka_{rok}_proc",
                f"sredni_wynik_angielski_{rok}_proc", "wynik_oficjalny_cke", "adres_strony"])
    for t7 in sorted(m.by_g, key=lambda t: (gm.woj[t[:2]], R.pl_key(gm.g[t]["name"]))):
        g = gm.g[t7]
        j = (J.get("g" + t7) or {}).get(rok) or {}
        f = lambda p: str(j[p]["sr"]).replace(".", ",") if p in j else ""  # noqa: E731
        ofic = "" if not j else ("nie" if any(v.get("liczone") for v in j.values()) else "tak")
        w.writerow([t7, g["name"], g["typ"], gm.pow.get(g["pow"], ""), gm.woj[t7[:2]], ile[t7], npub[t7], ucz[t7],
                    j["mat"]["n"] if "mat" in j else "", f("pol"), f("mat"), f("ang"), ofic, f"https://szkolywokolicy.pl/szkoly/{g['slug']}/"])
    return "﻿" + buf.getvalue()


def strona(m):
    P = policz(m)
    gm = m.d.gm
    rok = P["rok"]
    k = P["kraj"]
    kafle = [(p1(k["pol"]), f"średnia z polskiego, {rok}"), (p1(k["mat"]), f"średnia z matematyki, {rok}"),
             (p1(k["ang"]), f"średnia z angielskiego, {rok}"), (L(P["n"]), "szkół podstawowych w RSPO")]
    bento = '<ul class="rap-liczby">' + "".join(f"<li><b>{a}</b><span>{b}</span></li>" for a, b in kafle) + "</ul>"
    wn = "".join(f"<li>{x}</li>" for x in wnioski(P, gm))
    th = "".join(f'<th scope="col">{D.PRZEDMIOTY[p][1]}</th>' for p in PRZ)
    # województwa od najlepszej matematyki
    trw = "".join(f'<tr><th scope="row"><a href="{m.woj_url(w)}">{e(gm.woj[w])}</a></th>'
                  + "".join(f"<td>{p1(P['woj'][w][p])}</td>" for p in PRZ) + "</tr>"
                  for w in sorted(P["woj"], key=lambda w: -P["woj"][w]["mat"]))
    tab_w = (f'<div class="tt-w"><table class="tt"><caption>Średnie wyniki w województwach, {rok} (od najwyższej matematyki)</caption>'
             f'<thead><tr><th scope="col">Województwo</th>{th}</tr></thead><tbody>{trw}</tbody></table></div>')
    # porównania
    wiersze = [("Polska", {p: (P["kraj"][p], None) for p in PRZ}), ("Gminy miejskie", P["typ"]["gmina miejska"]),
               ("Gminy wiejskie", P["typ"]["gmina wiejska"]), ("Szkoły publiczne", P["pub"][True]), ("Szkoły niepubliczne", P["pub"][False])]
    trp = "".join(f'<tr><th scope="row">{n}</th>' + "".join(f"<td>{p1(v[p][0])}</td>" for p in PRZ) + "</tr>" for n, v in wiersze)
    tab_p = (f'<div class="tt-w"><table class="tt"><caption>Miasto, wieś, szkoły publiczne i niepubliczne, {rok}</caption>'
             f'<thead><tr><th scope="col">Grupa</th>{th}</tr></thead><tbody>{trp}</tbody></table></div>')
    # duże miasta
    miasta = sorted(P["gminy"], key=lambda x: -x[2])[:12]
    trm = "".join(f'<tr><th scope="row"><a href="{m.g_url(t7)}">{e(gm.g[t7]["name"])}</a></th>'
                  + "".join(f"<td>{p1(v[p])}</td>" for p in PRZ) + f"<td>{L(n)}</td></tr>" for t7, v, n in miasta)
    tab_m = (f'<div class="tt-w"><table class="tt"><caption>Duże miasta (najwięcej zdających), {rok}</caption>'
             f'<thead><tr><th scope="col">Miasto</th>{th}<th scope="col">Zdający</th></tr></thead><tbody>{trm}</tbody></table></div>')
    top = sorted(P["gminy"], key=lambda x: -x[1]["mat"])[:10]
    trt = "".join(f'<tr><th scope="row"><a href="{m.g_url(t7)}">{e(gm.g[t7]["name"])}</a><br><small>woj. {e(gm.woj[t7[:2]])}</small></th>'
                  + "".join(f"<td>{p1(v[p])}</td>" for p in PRZ) + f"<td>{L(n)}</td></tr>" for t7, v, n in top)
    tab_t = (f'<div class="tt-w"><table class="tt"><caption>Gminy z najwyższą średnią z matematyki, {rok} (co najmniej {MIN_ZD} zdających)</caption>'
             f'<thead><tr><th scope="col">Gmina</th>{th}<th scope="col">Zdający</th></tr></thead><tbody>{trt}</tbody></table></div>')
    content = f"""<div class="wrap">
<header class="ph"><h1>Egzamin ósmoklasisty {rok}: raport z danych CKE</h1>
<p class="lead">Najważniejsze liczby o wynikach egzaminu ósmoklasisty {rok} i o {L(P['n'])} szkołach podstawowych: województwa, duże miasta,
miasto i wieś, szkoły publiczne i niepubliczne, najlepsze gminy. Wyniki wszystkich gmin do pobrania.</p></header>
{bento}
<section class="sec"><h2>Najważniejsze wnioski</h2><ul class="rap-wn">{wn}</ul></section>
<section class="sec"><h2>Województwa</h2>{tab_w}</section>
<section class="sec"><h2>Miasto i wieś, publiczne i niepubliczne</h2><p>Średnie ważone liczbą zdających ze szkół z opublikowanym wynikiem.</p>{tab_p}</section>
<section class="sec"><h2>Duże miasta</h2>{tab_m}</section>
<section class="sec"><h2>Najwyższe wyniki z matematyki</h2>{tab_t}</section>
<section class="sec ramka rap-media" id="dla-mediow"><h2>Dla mediów: dane i cytowanie</h2><ul>
<li><b>Pobierz dane:</b> <a href="{CSV_URL}" download>egzamin-osmoklasisty-gminy.csv</a> ({L(len(m.by_g))} gmin: liczba szkół podstawowych, niepubliczne,
uczniowie, zdający, średnie wyniki {rok} z polskiego, matematyki i angielskiego, adres strony gminy). Plik otwiera się w Excelu.</li>
<li><b>Licencja:</b> liczby i tabele możesz publikować, także komercyjnie, na licencji <a href="{LIC}" rel="license">CC BY 4.0</a>.</li>
<li><b>Jak podać źródło:</b> „{CYT}” z linkiem do <a href="{RAPORT_URL}">szkolywokolicy.pl{RAPORT_URL}</a> albo do strony konkretnej gminy lub szkoły.</li>
<li><b>Metoda:</b> wyniki kraju, województw i gmin to oficjalne średnie z Mapy wyników egzaminów CIE (wersja wrześniowa); gdy gmina nie ma oficjalnego wyniku,
liczymy średnią ważoną ze szkół (kolumna „wynik_oficjalny_cke” = „nie”). Porównania miasta i wsi oraz szkół publicznych i niepublicznych to średnie ważone
liczbą zdających ze szkół. Wyniki z różnych lat nie są wprost porównywalne, bo każdy rok ma inny arkusz. Więcej: <a href="/zrodla-danych/">źródła danych</a>.</li>
<li><b>Wyniki konkretnej szkoły</b> są na jej stronie – <a href="/szukaj/">wyszukiwarka szkół</a>.</li>
</ul></section>
</div>"""
    ds = {"@context": "https://schema.org", "@type": "Dataset", "name": f"Wyniki egzaminu ósmoklasisty {rok} w gminach",
          "description": (f"Średnie wyniki egzaminu ósmoklasisty {rok} z polskiego, matematyki i angielskiego w {len(m.by_g)} gminach, liczba szkół podstawowych, "
                          "szkół niepublicznych i uczniów. Na podstawie danych CKE/CIE i RSPO."),
          "url": "https://szkolywokolicy.pl" + RAPORT_URL, "inLanguage": "pl-PL", "isAccessibleForFree": True,
          "license": "https://creativecommons.org/licenses/by/4.0/",
          "creator": {"@type": "Organization", "name": "szkolywokolicy.pl", "url": "https://szkolywokolicy.pl/"},
          "temporalCoverage": str(rok), "spatialCoverage": {"@type": "Place", "name": "Polska"}, "dateModified": m.d.stan_wynikow or m.d.stan_rspo,
          "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": "https://szkolywokolicy.pl" + CSV_URL}]}
    desc = (f"Raport: egzamin ósmoklasisty {rok} – średnie w Polsce i województwach, miasto i wieś, szkoły niepubliczne, najlepsze gminy, dane gmin w CSV.")
    if len(desc) > 160:
        desc = f"Egzamin ósmoklasisty {rok}: województwa, duże miasta, miasto i wieś, szkoły niepubliczne, najlepsze gminy i dane gmin w CSV."
    return {"path": RAPORT_URL, "title": f"Egzamin ósmoklasisty {rok}: raport i dane CSV", "description": desc,
            "kind": "strona", "crumbs": [["Raport " + str(rok), RAPORT_URL]], "content": content, "dzial": "wyniki", "jsonld": [ds]}, P
