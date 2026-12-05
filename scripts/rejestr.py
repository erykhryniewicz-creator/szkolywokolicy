"""Rejestr RSPO i podział terytorialny: pomocnicze funkcje wspólne z mapaprzedszkoli.pl (scripts/dane.py tam).

Przeniesione bez zmian zasad: slugi gmin (wspólna mapa TERYT7 -> adres, data/gminy_slugi.json), dzielnice dużych miast,
czyszczenie nazw z RSPO (wielkie litery, cudzysłowy, usuwanie imion i nazwisk osób), telefony, e-maile (bez darmowych
skrzynek), strony www, ulice. Nigdy nie przenosimy danych osób (dyrektor, imiona, nazwiska).
"""
import datetime as dt
import functools
import gzip
import json
import os
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PRG = DATA / "gminy.json"
SLUGI = DATA / "gminy_slugi.json"

ASCII = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")
PL = "aąbcćdeęfghijklłmnńoóprsśtuvwxyzźż"
ORDER = {c: i for i, c in enumerate(PL)}
MIESIAC = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia",
           "września", "października", "listopada", "grudnia"]

# warianty nazw pól (porównanie bez wielkości liter; "a.b" = pole zagnieżdżone)
POLA = {
    "rspo": ["rspo", "numer_rspo", "numerRspo", "nr_rspo", "rspo_id", "id"],
    "nazwa": ["nazwa", "name", "nazwa_placowki", "nazwaPlacowki"],
    "typ": ["typ", "typ.nazwa", "typ_nazwa", "typPodmiotu", "typ_podmiotu", "rodzaj"],
    "publicznosc": ["publicznosc", "publicznosc_status", "publicznosc.nazwa", "statusPublicznoPrawny", "statusPublicznoPrawny.nazwa",
                    "status_publicznoprawny", "status_publiczno_prawny", "publiczna"],
    "organ": ["organ_prowadzacy_typ", "organ_typ", "organ", "organProwadzacyTyp", "organProwadzacy.typ",
              "organ_prowadzacy", "organProwadzacy.typ.nazwa", "typ_organu_prowadzacego"],
    "gmina": ["gmina", "gmina_nazwa", "gminaNazwa"],
    "gmina_teryt": ["gmina_teryt", "gminaKodTERYT", "gmina_kod_teryt", "kod_terytorialny_gmina", "teryt_gminy", "kod_teryt_gminy", "teryt"],
    "powiat": ["powiat", "powiat_nazwa"],
    "wojewodztwo": ["wojewodztwo", "wojewodztwo_nazwa"],
    "miejscowosc": ["miejscowosc", "miejscowosc_nazwa", "miejscowoscNazwa", "miasto"],
    "ulica": ["ulica", "adres_ulica", "ulicaNazwa"],
    "nr": ["nr", "numer", "numer_budynku", "numerBudynku", "nr_domu", "nrDomu"],
    "lokal": ["lokal", "numer_lokalu", "numerLokalu", "nr_lokalu"],
    "kod": ["kod", "kod_pocztowy", "kodPocztowy"],
    "poczta": ["poczta", "miejscowosc_poczty"],
    "telefon": ["telefon", "tel", "telefony", "nr_telefonu"],
    "email": ["email", "e_mail", "e-mail", "adres_email", "adresEmail"],
    "www": ["www", "strona", "stronaInternetowa", "strona_www", "strona_internetowa", "url"],
    "lat": ["lat", "latitude", "geolokalizacja.latitude", "geo.lat", "szerokosc", "wsp_y"],
    "lon": ["lon", "lng", "longitude", "geolokalizacja.longitude", "geo.lon", "dlugosc", "wsp_x"],
    "zal": ["data_zalozenia", "dataZalozenia", "data_rozpoczecia_dzialalnosci", "dataRozpoczeciaDzialalnosci"],
    "likw": ["data_likwidacji", "dataLikwidacji", "zlikwidowana"],
    "specyfika": ["specyfika_placowki", "specyfika", "specyfikaSzkoly"],
    "struktura": ["miejsce_w_strukturze", "miejsceWStrukturze"],
    "nadrzedny": ["rspo_podmiotu_nadrzednego", "podmiotNadrzednyRspo", "podmiot_nadrzedny"],
    "dzieci": ["liczba_uczniow", "liczbaUczniow", "liczba_dzieci", "uczniowie"],
    "kategoria": ["kategoria_uczniow", "kategoriaUczniow", "kategoria_uczniow.nazwa", "kategoria"],
    "zawieszona": ["data_zawieszenia", "zawieszona", "dataZawieszeniaDzialalnosci"],
    "rozpoczecie": ["data_rozpoczecia_dzialalnosci", "dataRozpoczeciaDzialalnosci"],
}

MOBILE = {"45", "50", "51", "53", "57", "60", "66", "69", "72", "73", "78", "79", "88"}
STREET_PREFIX = re.compile(r"^(ul\.|al\.|pl\.|os\.|aleja|plac|osiedle|rondo|skwer|bulwar|wybrzeże|park|droga|ulica)\s", re.I)


# ----------------------------------------------------------------- pomocnicze

def ascii_slug(s):
    s = unicodedata.normalize("NFC", s).translate(ASCII).lower()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def fold(s):
    """Do wyszukiwania i porównań: małe litery, bez polskich znaków."""
    return re.sub(r"\s+", " ", ascii_slug(s).replace("-", " ")).strip()


def pl_key(s):
    out = []
    for part in re.split(r"(\d+)", (s or "").lower()):
        if part.isdigit():
            out.append((1, int(part), ()))
        elif part:
            out.append((0, 0, tuple(ORDER.get(c, 100 + ord(c)) for c in part)))
    return out


def data_pl(iso):
    d = dt.date.fromisoformat(iso)
    return f"{d.day}\u00a0{MIESIAC[d.month - 1]} {d.year}\u00a0r."


def data_krotka(iso):
    d = dt.date.fromisoformat(iso)
    return f"{d.day}.{d.month:02d}.{d.year}"


def liczba(n):
    return f"{n:,}".replace(",", " ")


def odmiana(n, one, few, many):
    if n == 1:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


@functools.lru_cache(maxsize=4096)
def kn(k):
    """Klucz pola do porównań: 'Numer RSPO', 'numerRspo' i 'numer_rspo' -> 'numerrspo'."""
    return re.sub(r"[^a-z0-9]", "", fold(str(k)))


def _get(rec, path):
    cur = rec
    for part in path.split("."):
        if not isinstance(cur, dict):
            return None
        hit = None
        want = kn(part)
        for k in cur:
            if kn(k) == want:
                hit = k
                break
        if hit is None:
            return None
        cur = cur[hit]
    return cur


def pole(rec, name):
    for path in POLA[name]:
        v = _get(rec, path)
        if isinstance(v, dict):
            v = v.get("nazwa") or v.get("name")
        if v not in (None, "", [], {}):
            return v
    return None


def txt(v):
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        v = ", ".join(str(x) for x in v if x)
    return re.sub(r"\s+", " ", str(v)).strip()


# ----------------------------------------------------------------- normalizacja pól

def typ_kod(v):
    """Typ podmiotu z RSPO -> "sp" (szkoła podstawowa), "lo" (liceum ogólnokształcące) albo None (inny typ)."""
    t = fold(txt(v))
    if not t:
        return None
    if t in ("sp", "3") or t.startswith("szkola podstawowa"):
        return "sp"
    if t in ("lo", "14") or t.startswith("liceum ogolnoksztalcace"):
        return "lo"
    return None


def publiczna(v):
    if isinstance(v, bool):
        return v
    t = fold(txt(v))
    if t.startswith("niepubl") or t in ("n", "np", "false", "0", "nie"):
        return False
    if t.startswith("publ") or t in ("p", "true", "1", "tak"):
        return True
    return None


ORGANY = {
    "gmina": "gmina", "miasto na prawach powiatu": "miasto na prawach powiatu", "osoba fizyczna": "osoba fizyczna",
    "spolki handlowe": "spółka handlowa", "stowarzyszenia": "stowarzyszenie", "fundacje": "fundacja",
    "organizacje wyznaniowe": "organizacja wyznaniowa", "przedsiebiorstwa osob fizycznych": "firma osoby fizycznej",
    "osoba fizyczna pracodawca": "pracodawca (osoba fizyczna)", "powiat ziemski": "powiat", "spoldzielnia": "spółdzielnia",
    "organizacje spoleczne inne niz wymienione": "organizacja społeczna", "samorzad wojewodztwa": "samorząd województwa",
    "uczelnia niepubliczna": "uczelnia niepubliczna", "uczelnia publiczna": "uczelnia publiczna",
    "organizacje zwiazkowe": "związek zawodowy", "minister ds obrony": "Minister Obrony Narodowej",
    "przedsiebiorstwo panstwowe": "przedsiębiorstwo państwowe", "samorzad gospodarczy i zawodowy": "samorząd gospodarczy lub zawodowy",
    "samorzadowa osoba prawna": "samorządowa osoba prawna",
}


def organ_kod(v):
    t = fold(txt(v))
    if not t:
        return ""
    if t in ORGANY:
        return ORGANY[t]
    for key, lab in (("gmin", "gmina"), ("miast", "gmina"), ("powiat", "powiat"), ("wojew", "samorząd województwa"),
                     ("minist", "minister"), ("wyznan", "kościół lub związek wyznaniowy"), ("kosciol", "kościół lub związek wyznaniowy"),
                     ("parafi", "kościół lub związek wyznaniowy"), ("zakon", "kościół lub związek wyznaniowy"),
                     ("stowarz", "stowarzyszenie"), ("fundac", "fundacja"), ("spolk", "spółka"), ("spolka", "spółka"),
                     ("osoba fiz", "osoba fizyczna"), ("osoba prawna", "osoba prawna"), ("osob", "osoba prawna")):
        if key in t:
            return lab
    return txt(v).lower()[:60]


MALE = {"w", "we", "i", "z", "ze", "na", "nr", "im.", "pod", "przy", "dla", "do", "od", "o", "u", "nad", "oraz", "a",
        "św.", "ks.", "bł.", "ul.", "al.", "os.", "pl.", "sp.", "o.o.", "s.c.", "sp.j.", "sp.k.", "s.a.", "mgr", "dr", "prof.", "gen.",
        "im", "przez", "dla", "the", "and", "of", "for"}
AKRONIMY = {"ABC", "ZSP", "SP", "ZS", "PSP", "ZSO", "TPD", "PCK", "ZHP", "ZNP", "USA", "UK", "EU", "PL", "SOSW", "OSW", "MOW",
            "MZS", "ZPO", "ZPS", "NZOZ", "DPS", "ONZ", "SM", "CEO", "STEM", "STEAM", "ADHD", "IQ", "SI", "TV", "TM", "XXI", "XX"}
SAMOGL = set("aeiouyąęó")
RZYMSKIE = re.compile(r"(X{0,3})(IX|IV|V?I{0,3})")
IMIONA = set("""anna maria katarzyna małgorzata agnieszka barbara ewa krystyna elżbieta magdalena joanna aleksandra monika teresa
danuta natalia karolina marta beata dorota halina jadwiga jolanta iwona grażyna paulina justyna zofia bożena urszula agata renata
hanna sylwia helena patrycja izabela julia weronika emilia kinga ewelina anita martyna wioletta edyta dominika alicja marzena
lucyna aneta irena wanda mirosława kamila gabriela wiesława stanisława janina klaudia oliwia milena daria angelika michalina lidia
violetta kornelia żaneta ilona bernadeta mariola marlena adrianna diana roksana sandra wiktoria zuzanna jagoda liliana malwina
regina celina elwira ewelina sabina honorata henryka jan piotr krzysztof andrzej tomasz paweł marcin michał marek grzegorz józef
łukasz adam zbigniew jerzy tadeusz mateusz dariusz mariusz wojciech ryszard jakub henryk robert kazimierz jacek maciej kamil
janusz stanisław rafał sławomir bartosz damian daniel artur przemysław sebastian dawid roman mirosław waldemar wiesław leszek
edward zdzisław czesław bogdan adrian szymon karol patryk hubert kacper filip antoni igor konrad norbert radosław witold arkadiusz
jarosław ireneusz bogusław eugeniusz franciszek wiktor oskar dominik emil cezary""".split())
PATRON = {"im.", "im", "ks.", "św.", "bł.", "prał.", "kard.", "abp", "bp", "o.", "s.", "gen.", "marsz.", "prof.", "dr", "kpt.", "por."}
OGOLNE = {"szkoła", "szkoły", "podstawowa", "podstawowej", "zespół", "szkół", "liceum", "ogólnokształcące", "społeczna",
          "przedszkole", "przedszkola", "punkt", "przedszkolny", "niepubliczne", "niepubliczny", "publiczne", "publiczny", "w", "i", "z",
          "nr", "im.", "s.c.", "integracyjne", "językowe", "żłobek", "klub", "dziecięcy", "centrum", "akademia", "montessori"}


def _cudzyslowy(s):
    s = s.replace(",,", '"').replace("„", '"').replace("“", '"').replace("”", '"').replace("''", '"')
    q = [i for i, c in enumerate(s) if c == '"']
    if len(q) % 2:
        last = q[-1]
        prev = s[last - 1] if last else " "
        if len(q) == 1 and prev != " " and last > 0:
            s = '"' + s          # zamknięcie bez otwarcia: nazwa zaczynała się od cudzysłowu
        else:
            s = s + '"'          # otwarcie bez zamknięcia: cudzysłów na końcu zgubiony
    out, otw = [], True
    for c in s:
        if c == '"':
            out.append("\x01" if otw else "\x02")
            otw = not otw
        else:
            out.append(c)
    s = "".join(out)
    s = re.sub(r"\s*\x01\s*", " \x01", s)
    s = re.sub(r"\s*\x02\s*", "\x02 ", s)
    s = re.sub(r"\x02 ([,.;:)])", "\x02\\1", s)
    s = re.sub(r"\x01\x02", "", s)
    return re.sub(r"\s+", " ", s).strip()


def _slowo(w, pierwsze):
    if not w:
        return w
    lw = w.lower()
    if not pierwsze and lw in ("gminie", "gminy", "gmina", "mieście", "miasta", "powiecie", "dzielnicy", "osiedlu"):
        return lw
    if not pierwsze and lw in MALE:
        return "im." if lw == "im" else lw
    core = re.sub(r"[^A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż]", "", w)
    if core.upper() in AKRONIMY and core == core.upper():
        return w
    if len(core) >= 2 and RZYMSKIE.fullmatch(core.upper()) and core == core.upper():
        return w
    if 2 <= len(core) <= 4 and core == core.upper() and not (set(core.lower()) & SAMOGL):
        return w
    return "-".join(p[:1].upper() + p[1:].lower() if p else p for p in w.split("-"))


def nazwa_czysta(s, z_osoba=False):
    """Nazwa z RSPO do wyświetlenia: cudzysłowy „…”, wielkie litery tylko tam, gdzie trzeba, bez imion i nazwisk osób.

    Zwraca (nazwa, czy_usunieto_osobe)."""
    s = txt(s).strip(" ,;-")
    # sklejone skróty z RSPO: „IM.KRÓLA”, „ŚW.JANA”, „W.KOPALIŃSKIEGO” -> spacja po kropce (nie rusza „S.C.”)
    s = re.sub(r"(?<=\.)\s+\.(?=[^\W\d_])", " ", s)                      # „im. .Tadeusza”
    s = re.sub(r"(?<=\b[^\W\d_])\s+\.(?=[^\W\d_]{2,})", ". ", s)          # „F .Żwirki”
    s = re.sub(r"(?<=[^\W_])\.(?=[^\W\d_]{2,}|[^\W\d_]\.)", ". ", s)
    letters = [c for c in s if c.isalpha()]
    caps = letters and sum(c.isupper() for c in letters) / len(letters) > 0.8
    s = _cudzyslowy(s)
    s = re.sub(r"\s+[-–]\s*(?=\S)|(?<=\S)\s*[-–]\s+", " – ", s)
    tokens = []
    for t in s.split(" "):
        parts = t.split("-")
        if len(parts) > 1 and parts[-1].lower() in IMIONA and parts[0]:
            tokens += ["-".join(parts[:-1]), "–", parts[-1]]
        else:
            tokens.append(t)
    out, w_cyt = [], False
    for i, t in enumerate(tokens):
        if caps:
            pre = "\x01" if t.startswith("\x01") else ""
            post = ""
            body = t[len(pre):]
            m = re.match(r"(.*?)([\x02,.;:]*)$", body)
            body, post = m.group(1), m.group(2)
            if body.endswith(".") is False and post.startswith("."):
                pass
            t = pre + _slowo(body + (post if post.startswith(".") and len(body) <= 4 and "\x02" not in post else ""), i == 0 or bool(pre)) + \
                (post if not (post.startswith(".") and len(body) <= 4 and "\x02" not in post) else "")
        out.append(t)
    # osoby (właściciele w nazwie): imię + nazwisko poza cudzysłowem i poza patronem
    osoba = False
    clean, w_cyt = [], False
    w_patronie = False   # po „im.”/„imienia”: imiona i nazwiska patrona (często w dopełniaczu: „Kamila”, „Henryka”) zostają
    i = 0
    while i < len(out):
        t = out[i]
        if "\x01" in t:
            w_cyt = True
        bare = t.replace("\x01", "").replace("\x02", "").strip(",;")
        if re.match(r"(im\.|im$|imienia$|patrona$|patronem$)", bare.lower()):
            w_patronie = True
        elif bare in ("–", "-"):
            w_patronie = False
        nxt = out[i + 1].replace("\x02", "").strip(",;") if i + 1 < len(out) else ""
        prev = clean[-1].lower() if clean else ""
        if (not w_cyt and not w_patronie and bare.lower() in IMIONA and nxt and "\x01" not in out[i + 1] and len(nxt) >= 3
                and nxt.lower() not in OGOLNE and nxt[:1].isupper() and prev not in PATRON):
            osoba = True
            j = i + 1
            while True:
                while j < len(out) and out[j].strip(",;").lower() in IMIONA:
                    j += 1                      # drugie imię
                if j < len(out) and "\x01" not in out[j]:
                    j += 1                      # nazwisko
                if (j + 1 < len(out) and out[j].strip(",;").lower() in {"i", "oraz", "s.c.", "–"}
                        and out[j + 1].strip(",;").lower() in IMIONA):
                    j += 1
                    continue
                if j < len(out) and out[j - 1].endswith(",") and out[j].strip(",;").lower() in IMIONA:
                    continue
                break
            while clean and clean[-1] in ("–", "-", "mgr", "dr", "s.c."):
                clean.pop()
            i = j
            continue
        if "\x02" in t:
            w_cyt = False
        clean.append(t)
        i += 1
    if osoba:
        while clean and clean[-1].strip(",") in ("–", "-", "s.c.", "i", "oraz"):
            clean.pop()
        out = clean
    s = " ".join(out).replace("\x01", "„").replace("\x02", "”")
    s = re.sub(r"\s+", " ", s).strip(" ,;–-")
    s = re.sub(r"\bNr\b", "nr", s)
    return (s, osoba) if z_osoba else s


def telefony(v):
    out = []
    for part in re.split(r"[,;/]| lub | i ", txt(v)):
        d = re.sub(r"\D", "", part)
        if d.startswith("0048"):
            d = d[4:]
        elif d.startswith("48") and len(d) == 11:
            d = d[2:]
        if d.startswith("0") and len(d) == 10:
            d = d[1:]
        if len(d) != 9:
            continue
        shown = f"{d[:3]} {d[3:6]} {d[6:]}" if d[:2] in MOBILE else f"{d[:2]} {d[2:5]} {d[5:7]} {d[7:]}"
        if d not in [x[0] for x in out]:
            out.append((d, shown))
    return [{"tel": "+48" + d, "pokaz": s} for d, s in out[:2]]


DARMOWE = ("gmail.com", "googlemail.com", "wp.pl", "o2.pl", "onet.pl", "onet.eu", "op.pl", "vp.pl", "interia.pl", "interia.eu",
           "interia.com", "poczta.fm", "tlen.pl", "yahoo.com", "yahoo.pl", "hotmail.com", "outlook.com", "outlook.pl", "live.com",
           "msn.com", "icloud.com", "me.com", "gazeta.pl", "buziaczek.pl", "autograf.pl", "go2.pl", "int.pl", "spoko.pl",
           "prokonto.pl", "aol.com", "protonmail.com", "proton.me", "poczta.pl", "amorki.pl", "konto.pl")


def email_darmowy(adres):
    dom = adres.rsplit("@", 1)[-1]
    return any(dom == d or dom.endswith("." + d) for d in DARMOWE) or dom.startswith(("yahoo.", "hotmail."))


def email_ok(v):
    """Pierwszy poprawny adres. Adresów w darmowych skrzynkach nie pokazujemy (często zawierają imię i nazwisko)."""
    for part in re.split(r"[,;\s]+", txt(v)):
        part = part.strip().lower().rstrip(".")
        if re.fullmatch(r"[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}", part):
            return "" if email_darmowy(part) else part
    return ""


def www_ok(v):
    s = txt(v).split(" ")[0].strip().rstrip("/")
    if not s or "." not in s or "@" in s:
        return None
    if not re.match(r"https?://", s, re.I):
        s = "http://" + s
    shown = re.sub(r"^https?://(www\.)?", "", s, flags=re.I)
    if not re.fullmatch(r"https?://[A-Za-z0-9.\-]+(:\d+)?(/[^\s<>\"']*)?", s):
        return None
    return {"url": s, "pokaz": shown[:48] + ("…" if len(shown) > 48 else "")}


def ulica_ok(v):
    s = txt(v)
    if not s or s == "-":
        return ""
    if not STREET_PREFIX.match(s):
        s = "ul. " + s
    s = re.sub(r"^ul\.\s+(Plac|plac)\s+", "pl. ", s)
    s = re.sub(r"^ul\.\s+(Aleja|Aleje|aleja|Al\.)\s+", "al. ", s)
    s = re.sub(r"^ul\.\s+(Osiedle|osiedle|Os\.)\s+", "os. ", s)
    if s.count('"') % 2:
        s = s.replace('"', "")
    s = re.sub(r'"([^"]+)"', "„\\1”", s)
    s = re.sub(r"^(al\.)\s+Aleja\s+", r"\1 ", s)
    s = re.sub(r"^(os\.)\s+Osiedle\s+", r"\1 ", s)
    s = re.sub(r"^(pl\.)\s+Plac\s+", r"\1 ", s)
    return re.sub(r"^ul\.\s*", "ul. ", s)


def wsp(v):
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None


def data_iso(v):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", txt(v))
    if m:
        return m.group(0)
    m = re.match(r"(\d{2})[.\-/](\d{2})[.\-/](\d{4})", txt(v))
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    return ""


# ----------------------------------------------------------------- gminy (PRG)

# dzielnice Warszawy i delegatury Krakowa, Łodzi, Poznania i Wrocławia (TERYT, rodzaj 8 i 9)
DZIELNICE = {
    "1465028": "Bemowo", "1465038": "Białołęka", "1465048": "Bielany", "1465058": "Mokotów", "1465068": "Ochota",
    "1465078": "Praga-Południe", "1465088": "Praga-Północ", "1465098": "Rembertów", "1465108": "Śródmieście",
    "1465118": "Targówek", "1465128": "Ursus", "1465138": "Ursynów", "1465148": "Wawer", "1465158": "Wesoła",
    "1465168": "Wilanów", "1465178": "Włochy", "1465188": "Wola", "1465198": "Żoliborz",
    "1261029": "Krowodrza", "1261039": "Nowa Huta", "1261049": "Podgórze", "1261059": "Śródmieście",
    "1061029": "Bałuty", "1061039": "Górna", "1061049": "Polesie", "1061059": "Śródmieście", "1061069": "Widzew",
    "3064029": "Grunwald", "3064039": "Jeżyce", "3064049": "Nowe Miasto", "3064059": "Stare Miasto", "3064069": "Wilda",
    "0264029": "Fabryczna", "0264039": "Krzyki", "0264049": "Psie Pole", "0264059": "Stare Miasto", "0264069": "Śródmieście",
}


class Gminy:
    def __init__(self):
        prg = json.loads(PRG.read_text(encoding="utf-8"))
        self.stan_prg = prg.get("stan", "")
        self.woj = {k: n for k, n in prg["w"]}
        self.pow = {k: n for k, n in prg["p"]}
        self.g = {t7: {"t7": t7, "name": name, "typ": typ, "woj": t7[:2], "pow": t7[:4]} for t7, name, typ in prg["g"]}
        self.slug = make_slugs(prg["g"], self.pow)
        self.by6 = {}
        for t7 in self.g:
            self.by6.setdefault(t7[:6], []).append(t7)
        self.by_name = {}
        for t7, r in self.g.items():
            self.by_name.setdefault(fold(r["name"]), []).append(t7)
        cnt, pairs = {}, {}
        for r in self.g.values():
            cnt[r["name"]] = cnt.get(r["name"], 0) + 1
            pairs.setdefault((r["name"], r["pow"]), []).append(r)
        for t7, r in self.g.items():
            r["slug"] = self.slug[t7]
            r["dup"] = cnt[r["name"]] > 1
            r["pair"] = len(pairs[(r["name"], r["pow"])]) > 1
        self.woj_slug = {k: ascii_slug(n) for k, n in self.woj.items()}

    def resolve(self, teryt, gmina_name="", powiat_name=""):
        """Kod gminy z RSPO -> (TERYT7 gminy z PRG, nazwa dzielnicy albo None)."""
        d = re.sub(r"\D", "", str(teryt or ""))
        if len(d) == 6 and len(self.by6.get(d, [])) == 1:
            return self.by6[d][0], None
        if len(d) == 7:
            if d in self.g:
                return d, None
            if d[6] in "89":  # dzielnica Warszawy, delegatura Krakowa, Łodzi, Poznania, Wrocławia
                city = [t for t in self.g if t[:4] == d[:4] and self.g[t]["typ"] == "gmina miejska"]
                if len(city) == 1:
                    name = txt(gmina_name)
                    cn = self.g[city[0]]["name"]
                    dz = re.sub(rf"^{re.escape(cn)}\s*[-–]\s*", "", name).strip() if name else ""
                    if not dz or fold(dz) == fold(cn):
                        dz = DZIELNICE.get(d)
                    return city[0], dz
            if d[6] in "45":  # miasto albo obszar wiejski gminy miejsko-wiejskiej
                t3 = d[:6] + "3"
                if t3 in self.g:
                    return t3, None
            if len(self.by6.get(d[:6], [])) == 1:
                return self.by6[d[:6]][0], None
        cands = self.by_name.get(fold(txt(gmina_name)), [])
        if len(cands) > 1 and powiat_name:
            cands = [t for t in cands if fold(self.pow.get(t[:4], "")) == fold(powiat_name)]
        if len(cands) == 1:
            return cands[0], None
        return None, None


def make_slugs(gminy, powiaty):
    """Stała mapa TERYT -> slug (te same zasady i ten sam plik co czydzialkabudowlana.pl).

    Zwykle nazwa bez polskich znaków; miasto i gmina wiejska o tej samej nazwie w jednym powiecie:
    gmina wiejska dostaje "-gmina"; inne powtórzenia nazwy: "-<powiat>". Istniejących wpisów nie zmieniamy.
    """
    stored = json.loads(SLUGI.read_text(encoding="utf-8")) if SLUGI.exists() else {}
    groups = {}
    for t7, name, typ in gminy:
        groups.setdefault(ascii_slug(name), []).append((t7, name, typ))
    fresh = {}
    for base, mem in groups.items():
        if len(mem) == 1:
            fresh[mem[0][0]] = base
            continue
        by_pow = {}
        for m in mem:
            by_pow.setdefault(m[0][:4], []).append(m)
        urban = [m for m in mem if m[2] == "gmina miejska"]
        if len(urban) == 1 and len(by_pow) > 1:
            u = urban[0]
            fresh[u[0]] = base
            for m in by_pow[u[0][:4]]:
                if m is not u:
                    fresh[m[0]] = base + "-gmina"
            for p4, ms in by_pow.items():
                if p4 == u[0][:4]:
                    continue
                for k, m in enumerate(sorted(ms)):
                    fresh[m[0]] = base + "-" + ascii_slug(powiaty.get(p4, p4)) + ("" if k == 0 else f"-{k + 1}")
            continue
        for p4, ms in by_pow.items():
            stem = base if len(by_pow) == 1 else base + "-" + ascii_slug(powiaty.get(p4, p4))
            if len(ms) == 1:
                fresh[ms[0][0]] = stem
                continue
            ms = sorted(ms, key=lambda m: (m[2] != "gmina miejska", m[0]))
            fresh[ms[0][0]] = stem
            for k, m in enumerate(ms[1:]):
                fresh[m[0]] = stem + "-gmina" + ("" if k == 0 else f"-{k + 1}")
    used = set(stored.values())
    changed = False
    for t7, _, _ in gminy:
        if t7 in stored:
            continue
        s = fresh[t7]
        while s in used:
            s = s + "-" + t7
        stored[t7] = s
        used.add(s)
        changed = True
    if changed:
        SLUGI.write_text(json.dumps(dict(sorted(stored.items())), ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    return stored


