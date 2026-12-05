"""Ocena szkoły 1–10 z wyników egzaminu ósmoklasisty: jawna metoda, opis na /jak-liczymy-ocene/.

1. Dla każdego roku z ostatnich trzech i każdego przedmiotu (polski, matematyka, angielski) bierzemy średni wynik szkoły
   w procentach, jeśli zdawało co najmniej PROG_PRZEDMIOT uczniów (tyle wymaga CKE, żeby mówić o wyniku szkoły).
2. Różnica od średniej krajowej z tego roku i przedmiotu w punktach procentowych (rok do roku egzamin bywa łatwiejszy
   albo trudniejszy, więc porównujemy z krajem, a nie same procenty).
3. Ostrożność przy małych szkołach: różnicę mnożymy przez n / (n + K), czyli tak, jakby do szkoły dopisać K uczniów
   z wynikiem równym średniej krajowej. Przy 10 zdających liczy się połowa różnicy, przy 90 – 90%.
4. Wynik roku = średnia z przedmiotów (polski i matematyka muszą być, angielski, gdy zdawało go co najmniej 5 osób).
5. Wskaźnik szkoły = średnia ważona lat: najstarszy rok ×1, środkowy ×2, ostatni ×3.
6. Ocena względna: 1 + 9 × (odsetek ocenianych szkół w Polsce z niższym wskaźnikiem). Najlepsza szkoła w Polsce = 10,0,
   najsłabsza = 1,0, szkoła w połowie stawki ok. 5,5. Liczymy w dziesiątych częściach (liczby całkowite).
7. Ranking numerowany kolejno (1, 2, 3…): wskaźnik, potem więcej zdających łącznie, wyższa suma wyników z polskiego
   i matematyki w ostatnim roku, nazwa, numer RSPO.

Bez oceny: szkoły specjalne i dla dorosłych (porównanie nie byłoby uczciwe), szkoły bez wyników i takie, w których
łącznie zdawało mniej niż PROG_OCENA uczniów. Oznaczenie „mało zdających”: średnio mniej niż MALO zdających na rok.
"""
from bisect import bisect_left

PRZEDMIOTY_OCENY = ("pol", "mat", "ang")
WYMAGANE = ("pol", "mat")
WAGI = (1, 2, 3)          # od najstarszego do ostatniego roku
PROG_PRZEDMIOT = 5
PROG_OCENA = 10
MALO = 15
K = 10
MAKS_PKT = None


def fmt(t):
    """Dziesiąte części -> „8,4”."""
    return f"{t // 10},{t % 10}"


def lata_oceny(lata):
    """Ostatnie trzy lata z danych z wagami 1, 2, 3 (przy mniejszej liczbie lat: najnowsze wagi)."""
    ost = sorted(lata)[-len(WAGI):]
    return list(zip(ost, WAGI[-len(ost):]))


def oblicz(s, wyniki, kraj, lata):
    """-> {"W": wskaźnik w pkt proc. albo None, "powod", "lata": [...], "n": zdających z polskiego łącznie,
    "malo": bool, "jeden_rok": bool}. kraj: {rok: {przedmiot: średnia krajowa %}}."""
    out = {"W": None, "powod": "", "lata": [], "n": 0, "malo": False, "jeden_rok": False, "t": None, "ostatni": 0.0}
    if s.get("spec"):
        out["powod"] = ("Szkoła specjalna: uczą się w niej uczniowie z orzeczeniem o potrzebie kształcenia specjalnego, "
                        "więc nie porównujemy jej wyników z innymi szkołami.")
        return out
    if s.get("dorosli"):
        out["powod"] = "Szkoła dla dorosłych: nie porównujemy jej wyników ze szkołami dla dzieci."
        return out
    lo = lata_oceny(lata)
    if not wyniki:
        out["powod"] = (f"Brak wyników egzaminu z lat {lo[0][0]}–{lo[-1][0]}: szkoła nie miała jeszcze klasy VIII "
                        f"albo zdawało w niej mniej niż {PROG_PRZEDMIOT} uczniów.") if lo else "Brak wyników egzaminu."
        return out
    suma_w = suma = 0.0
    for rok, waga in lo:
        w = wyniki.get(rok) or {}
        prz = []
        for p in PRZEDMIOTY_OCENY:
            v = w.get(p)
            P = (kraj.get(rok) or {}).get(p)
            if not v or P is None or v[0] < PROG_PRZEDMIOT:
                continue
            n, sr = v
            d = sr - P
            prz.append({"p": p, "n": n, "sr": sr, "P": P, "d": d, "dk": d * n / (n + K)})
        if not all(any(x["p"] == p for x in prz) for p in WYMAGANE):
            continue
        wr = sum(x["dk"] for x in prz) / len(prz)
        n_pol = next(x["n"] for x in prz if x["p"] == "pol")
        out["lata"].append({"rok": rok, "waga": waga, "przedmioty": prz, "wynik": wr, "n": n_pol})
        out["n"] += n_pol
        suma_w += waga
        suma += waga * wr
    if not out["lata"]:
        out["powod"] = (f"Za mało zdających w latach {lo[0][0]}–{lo[-1][0]}: wynik szkoły liczymy, gdy z polskiego "
                        f"i matematyki zdawało co najmniej {PROG_PRZEDMIOT} uczniów.")
        return out
    if out["n"] < PROG_OCENA:
        out["powod"] = (f"Za mało zdających: łącznie {out['n']} z polskiego w ocenianych latach, "
                        f"a oceniamy od {PROG_OCENA}.")
        return out
    out["W"] = round(suma / suma_w, 6)
    out["malo"] = out["n"] / len(out["lata"]) < MALO
    out["jeden_rok"] = len(out["lata"]) == 1
    ost = out["lata"][-1]
    out["ostatni"] = sum(x["sr"] for x in ost["przedmioty"] if x["p"] in WYMAGANE)
    return out


def przelicz(szkoly):
    """Ocena względna (dziesiąte części, 10–100) dla szkół z wskaźnikiem: 1 + 9 × (odsetek szkół z niższym wskaźnikiem)."""
    ws = sorted(s["oc"]["W"] for s in szkoly if s["oc"]["W"] is not None)
    n = len(ws)
    for s in szkoly:
        W = s["oc"]["W"]
        if W is None:
            s["oc"]["t"] = None
            continue
        if n == 1:
            s["oc"]["t"] = 100
            continue
        nizej = bisect_left(ws, W)
        s["oc"]["t"] = 10 + (180 * nizej + (n - 1)) // (2 * (n - 1))   # zaokrąglenie połówek w górę
    return n


def klucz_rankingu(s):
    import rejestr as R
    o = s["oc"]
    return (-(o["W"] if o["W"] is not None else -1e9), -o["n"], -o["ostatni"], R.pl_key(s["nazwa"]), s["rspo"])


def ranking(szkoly):
    """Szkoły z oceną w kolejności rankingu, numerowane kolejno: [(1, s), (2, s), …]."""
    oc = sorted((s for s in szkoly if s["oc"]["W"] is not None), key=klucz_rankingu)
    return [(i + 1, s) for i, s in enumerate(oc)]


def miejsca(szkoly):
    """rspo -> (miejsce, ile szkół z oceną)."""
    rk = ranking(szkoly)
    return {s["rspo"]: (m, len(rk)) for m, s in rk}


def przedzialy(szkoly):
    """Rozkład ocen: 1–2, 2–3 … 9–10 (10,0 liczymy do 9–10)."""
    c = [0] * 10
    for s in szkoly:
        t = s["oc"]["t"]
        if t is not None:
            c[min(t // 10, 9)] += 1
    return [(k, c[k]) for k in range(1, 10)]


def pp(d):
    """Różnica w punktach procentowych do opisu: +4,2 / −3,0 / 0,0."""
    v = round(d, 1)
    if v == 0:
        return "0,0"
    return ("+" if v > 0 else "−") + f"{abs(v):.1f}".replace(".", ",")
