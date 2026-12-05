/* „Szukaj najbliżej” (/szukaj-najblizej/): szkoły podstawowe w promieniu 1–10 km od adresu odwiedzającego.
   Przeniesione z mapaprzedszkoli.pl (static/najblizej.js) i przerobione dla szkół. Rejestr RSPO nie podaje współrzędnych
   szkół, więc wszystko dzieje się w przeglądarce odwiedzającego:
   1. adres -> współrzędne w usłudze adresowej GUGiK (geokoder.js) albo lokalizacja z przeglądarki,
   2. gminy (w dużych miastach dzielnice) w okolicy: ULDK GetCommuneByXY w środku i na okręgu promienia,
   3. lista szkół z tych gmin z naszego pliku województwa (/dane/woj/<w>.json, ten sam co w /porownaj/),
   4. adresy szkół -> współrzędne w GUGiK (najwyżej ROWNOLEGLE zapytań naraz, MAKS_ADRESOW nowych adresów na raz,
      wyniki w localStorage „sw-geo”); gdy plik danych ma współrzędne szkoły, bierzemy je bez pytania GUGiK,
   5. odległość w linii prostej (odleglosc.js), top 5 według rankingu wyników egzaminu, mapa i lista.
   Adres odwiedzającego nie trafia na nasz serwer ani do adresu strony. Link do wyników ma tylko zaokrąglone
   współrzędne i promień we fragmencie #p=…&r=… (nie jest wysyłany do serwera).
   Część bez DOM (top5, sortuj, filtruj, zawez, jednostkaZTeryt) eksportujemy do testów w Node (tests/js/). */
(function (root, fabryka) {
  "use strict";
  var api = fabryka();
  if (typeof module === "object" && module.exports) module.exports = api;
  else { root.SW_NAJ = api; if (typeof document !== "undefined") api.start(); }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";
  var PROMIENIE = [1, 2, 5, 10];
  var ROWNOLEGLE = 4;          // zapytań do GUGiK naraz
  var MAKS_ADRESOW = 120;      // nowych adresów szkół do ustalenia w jednej turze (potem „Sprawdź kolejne”)
  var POKAZ = 30;              // kart na liście, potem „Pokaż kolejne”
  var WAZNOSC_BRAKU = 30;      // dni: po tym czasie pytamy GUGiK ponownie o adres, którego nie znalazł
  var WOJ = ["02", "04", "06", "08", "10", "12", "14", "16", "18", "20", "22", "24", "26", "28", "30", "32"];

  // sąsiedztwo dzielnic (Warszawa) i delegatur (Kraków, Łódź, Poznań, Wrocław): podpowiedzi „Dodaj dzielnicę obok”
  // i rozszerzanie przy promieniu 5 i 10 km, gdy usługa nie podaje dzielnicy dla punktów w okolicy
  var SASIEDZI = {
    "1465011": {
      "Bemowo": ["Bielany", "Wola", "Włochy", "Ursus"], "Białołęka": ["Bielany", "Żoliborz", "Praga-Północ", "Targówek"],
      "Bielany": ["Białołęka", "Żoliborz", "Wola", "Bemowo"], "Mokotów": ["Śródmieście", "Ochota", "Włochy", "Ursynów", "Wilanów", "Praga-Południe"],
      "Ochota": ["Wola", "Śródmieście", "Mokotów", "Włochy"], "Praga-Południe": ["Praga-Północ", "Targówek", "Rembertów", "Wawer", "Wilanów", "Mokotów", "Śródmieście"],
      "Praga-Północ": ["Białołęka", "Targówek", "Praga-Południe", "Śródmieście", "Żoliborz"], "Rembertów": ["Wesoła", "Wawer", "Praga-Południe", "Targówek"],
      "Śródmieście": ["Żoliborz", "Wola", "Ochota", "Mokotów", "Praga-Północ", "Praga-Południe"], "Targówek": ["Białołęka", "Praga-Północ", "Praga-Południe", "Rembertów"],
      "Ursus": ["Bemowo", "Włochy"], "Ursynów": ["Mokotów", "Wilanów", "Włochy"], "Wawer": ["Praga-Południe", "Rembertów", "Wesoła", "Wilanów"],
      "Wesoła": ["Rembertów", "Wawer"], "Wilanów": ["Mokotów", "Ursynów", "Wawer", "Praga-Południe"],
      "Włochy": ["Ursus", "Bemowo", "Wola", "Ochota", "Mokotów", "Ursynów"], "Wola": ["Bemowo", "Bielany", "Żoliborz", "Śródmieście", "Ochota", "Włochy"],
      "Żoliborz": ["Bielany", "Wola", "Śródmieście", "Praga-Północ", "Białołęka"]
    },
    "1261011": { "Krowodrza": ["Śródmieście", "Podgórze"], "Nowa Huta": ["Śródmieście", "Podgórze"],
      "Podgórze": ["Krowodrza", "Śródmieście", "Nowa Huta"], "Śródmieście": ["Krowodrza", "Nowa Huta", "Podgórze"] },
    "1061011": { "Bałuty": ["Śródmieście", "Polesie", "Widzew"], "Górna": ["Śródmieście", "Polesie", "Widzew"],
      "Polesie": ["Śródmieście", "Bałuty", "Górna"], "Śródmieście": ["Bałuty", "Górna", "Polesie", "Widzew"], "Widzew": ["Śródmieście", "Bałuty", "Górna"] },
    "3064011": { "Grunwald": ["Jeżyce", "Wilda", "Stare Miasto"], "Jeżyce": ["Grunwald", "Stare Miasto"],
      "Nowe Miasto": ["Stare Miasto", "Wilda"], "Stare Miasto": ["Jeżyce", "Grunwald", "Wilda", "Nowe Miasto"], "Wilda": ["Grunwald", "Stare Miasto", "Nowe Miasto"] },
    "0264011": { "Fabryczna": ["Stare Miasto", "Krzyki", "Psie Pole", "Śródmieście"], "Krzyki": ["Fabryczna", "Stare Miasto", "Śródmieście"],
      "Psie Pole": ["Śródmieście", "Fabryczna"], "Stare Miasto": ["Fabryczna", "Krzyki", "Śródmieście"], "Śródmieście": ["Stare Miasto", "Psie Pole", "Krzyki", "Fabryczna"] }
  };

  // ================================================================ logika (bez DOM)
  // Kolejność rankingu: miejsce w Polsce (rk) liczone przy budowaniu z ocena.klucz_rankingu – te same reguły co w rankingach
  // na stronach (wskaźnik wyników, liczba zdających, wynik z ostatniego roku, nazwa).
  function porRank(a, b) { return (a.rk || 1e9) - (b.rk || 1e9) || a.id - b.id; }
  function top5(lista) { return lista.filter(function (p) { return p.rk > 0 && p.s > 0; }).sort(porRank).slice(0, 5); }
  function sortuj(lista, tryb) {
    var l = lista.slice();
    if (tryb === "ocena") l.sort(function (a, b) { return (b.s || 0) - (a.s || 0) || porRank(a, b) || (a.d || 0) - (b.d || 0); });
    else if (tryb === "nazwa") l.sort(function (a, b) { return a.nazwa.localeCompare(b.nazwa, "pl") || a.id - b.id; });
    else if (tryb === "dz") l.sort(function (a, b) { return (a.dz || "\uffff").localeCompare(b.dz || "\uffff", "pl") || (b.s || 0) - (a.s || 0) || porRank(a, b); });
    else l.sort(function (a, b) { return a.d - b.d || porRank(a, b); });
    return l;
  }
  // Tryb „całe miasto” (adres to sama miejscowość): które szkoły pokazać. rows: wiersze /dane/woj gminy t7 (indeks 5 =
  // miejscowość). Gmina miejska: wszystkie; miasto w gminie miejsko-wiejskiej (nazwa miejscowości = nazwa gminy): szkoły
  // tej miejscowości, gdy są; poza tym (wieś, gmina wiejska): cała gmina. -> {rows, zakres: "miasto"|"gmina", nazwa}
  function zakresCalego(t7, nazwaGminy, nazwaMiejsc, rows, fold) {
    var g = String(nazwaGminy || "").replace(/\s*\(.*\)$/, ""), m = fold(nazwaMiejsc || "");
    if (t7[6] === "1") return { rows: rows, zakres: "miasto", nazwa: g };
    if (t7[6] === "3" && m && fold(g) === m) {
      var wM = rows.filter(function (r) { return fold(r[5]) === m; });
      if (wM.length) return { rows: wM, zakres: "miasto", nazwa: g };
    }
    return { rows: rows, zakres: "gmina", nazwa: g };
  }
  function filtruj(lista, f) {
    return lista.filter(function (p) {
      if (f.pub === "pub" && !p.k.has("pub")) return false;
      if (f.pub === "npub" && p.k.has("pub")) return false;
      if (f.oc && (p.s || 0) < f.oc) return false;
      return true;
    });
  }
  function wPromieniu(lista, R) { return lista.filter(function (p) { return p.d != null && p.d <= R + 1e-9; }); }

  // wspólny początek kodów pocztowych (bez kreski): bliższe kody zwykle oznaczają bliższe miejsca w tym samym mieście
  function prefiks(a, b) {
    a = String(a || "").replace(/\D/g, ""); b = String(b || "").replace(/\D/g, "");
    var i = 0;
    while (i < a.length && i < b.length && a[i] === b[i]) i++;
    return i;
  }
  // Zawężanie listy do sprawdzenia: najpierw jednostka adresu (gmina albo dzielnica), potem jednostki z większą liczbą
  // trafień na okręgu; w obrębie jednostki – kod pocztowy najbardziej podobny do kodu adresu. Adresy z pamięci są za darmo,
  // nowych bierzemy najwyżej `limit` (pomijając `pomin` wcześniej sprawdzonych w tej kolejności).
  // -> {wybrane: [szkoły do pokazania/sprawdzenia], nowe: [klucze do zapytania], zostalo: liczba nowych adresów poza limitem}
  function zawez(kand, opcje) {
    var kodUz = opcje.kod || "", limit = opcje.limit == null ? MAKS_ADRESOW : opcje.limit, znane = opcje.znane || function () { return false; };
    var l = kand.slice().sort(function (a, b) {
      return (a.jedn || 0) - (b.jedn || 0) || prefiks(b.kod, kodUz) - prefiks(a.kod, kodUz) || a.id - b.id;
    });
    var klucze = {}, nowe = [], zostalo = 0, wybrane = [];
    l.forEach(function (p) {
      var k = p.klucz;
      if (!(k in klucze)) {
        if (znane(k)) klucze[k] = true;
        else if (nowe.length < limit) { klucze[k] = true; nowe.push(k); }
        else { klucze[k] = false; zostalo++; }
      }
      if (klucze[k]) wybrane.push(p);
    });
    return { wybrane: wybrane, nowe: nowe, zostalo: zostalo };
  }

  // Kod TERYT z usługi (np. „141804_4”, „146518_8”, „1465011”) -> {t7, dz} w naszych danych albo null.
  // ctx.gminy: {t7: nazwa} gmin ze szkołami; ctx.dz: {kod dzielnicy/delegatury: nazwa}.
  function jednostkaZTeryt(teryt, ctx) {
    var d = String(teryt || "").replace(/\D/g, "");
    if (d.length < 6) return null;
    var g = ctx.gminy || {};
    if (d.length >= 7) {
      var t7 = d.slice(0, 7);
      if (ctx.dz && ctx.dz[t7]) return { t7: t7.slice(0, 4) + "011", dz: ctx.dz[t7] };
      if (g[t7]) return { t7: t7, dz: null };
      if (t7[6] === "4" || t7[6] === "5") { if (g[t7.slice(0, 6) + "3"]) return { t7: t7.slice(0, 6) + "3", dz: null }; }
      if (t7[6] === "8" || t7[6] === "9") { if (g[t7.slice(0, 4) + "011"]) return { t7: t7.slice(0, 4) + "011", dz: null }; }
    }
    var d6 = d.slice(0, 6), m = Object.keys(g).filter(function (k) { return k.slice(0, 6) === d6; }).sort(function (a, b) {
      return (b[6] === "3") - (a[6] === "3") || a.localeCompare(b);
    });
    return m.length ? { t7: m[0], dz: null } : null;
  }
  function kluczJedn(j) { return j.t7 + (j.dz ? "|" + j.dz : ""); }

  // Wyniki sond (punkt środkowy pierwszy) -> jednostki w kolejności: środek, potem liczba trafień.
  // Miasto z dzielnicami bez dzielnicy w wyniku zastępujemy dzielnicą adresu (dzAdresu) i – przy promieniu od 5 km –
  // dzielnicami sąsiednimi. Gdy adres jest w takim mieście, a dzielnicy nie znamy: {potrzebnaDz: t7} (pytamy odwiedzającego).
  // Gdy okolica tylko sięga do takiego miasta: miastaBezDz (strona proponuje dodanie dzielnicy).
  function jednostkiZSond(sondy, ctx, R, dzAdresu) {
    var mapa = {}, out = [];
    sondy.forEach(function (j, i) {
      if (!j) return;
      var k = kluczJedn(j);
      if (!mapa[k]) { mapa[k] = { t7: j.t7, dz: j.dz, traf: 0, srodek: false, kolej: i }; out.push(mapa[k]); }
      mapa[k].traf++;
      if (i === 0) mapa[k].srodek = true;
    });
    out.sort(function (a, b) { return (b.srodek - a.srodek) || b.traf - a.traf || a.kolej - b.kolej; });
    var wynik = [], potrzebna = null, bezDz = [];
    out.forEach(function (j) {
      var miasto = ctx.dzMiasta && ctx.dzMiasta[j.t7];
      if (!miasto || j.dz) { wynik.push(j); return; }
      var dz = dzAdresu && dzAdresu.t7 === j.t7 ? dzAdresu.dz : null;
      if (!dz) { potrzebna = potrzebna || (j.srodek ? j.t7 : null); if (bezDz.indexOf(j.t7) < 0) bezDz.push(j.t7); return; }
      var dodaj = [dz];
      if (R >= 5) dodaj = dodaj.concat(((SASIEDZI[j.t7] || {})[dz] || []));
      if (R >= 10) dodaj = dodaj.concat(miasto.filter(function (x) { return dodaj.indexOf(x) < 0; }));
      dodaj.forEach(function (x) { if (miasto.indexOf(x) >= 0) wynik.push({ t7: j.t7, dz: x, traf: x === dz ? j.traf : 0, srodek: j.srodek && x === dz }); });
    });
    var bez = {}, uniq = [];
    wynik.forEach(function (j) { var k = kluczJedn(j); if (!bez[k]) { bez[k] = 1; uniq.push(j); } });
    bezDz = bezDz.filter(function (t) { return !uniq.some(function (j) { return j.t7 === t; }); });
    if (!uniq.length && !potrzebna && bezDz.length) potrzebna = bezDz[0];
    return { jednostki: uniq, potrzebnaDz: potrzebna && !uniq.some(function (j) { return j.srodek; }) ? potrzebna : null,
      miastaBezDz: bezDz.filter(function (t) { return t !== potrzebna || uniq.length; }) };
  }

  // gmina miejska i wiejska o tej samej nazwie w tym samym powiecie (miasto w środku gminy wiejskiej): bierzemy obie
  function dodajPary(jedn, gminy) {
    var out = jedn.slice(), jest = {};
    out.forEach(function (j) { jest[kluczJedn(j)] = 1; });
    jedn.forEach(function (j) {
      if (j.dz || !gminy[j.t7]) return;
      var baza = gminy[j.t7].replace(/\s*\(.*\)$/, "");
      Object.keys(gminy).forEach(function (t) {
        if (t !== j.t7 && t.slice(0, 4) === j.t7.slice(0, 4) && gminy[t].replace(/\s*\(.*\)$/, "") === baza && !jest[t]) {
          jest[t] = 1;
          out.push({ t7: t, dz: null, traf: 0, para: true });
        }
      });
    });
    return out;
  }

  // Tryb ze współrzędnymi (data/geo.json, kolumny 15–16 plików województw; wzór: mapaprzedszkoli.pl): szkoły w promieniu
  // liczone od razu. Szkoły bez współrzędnych bierzemy tylko z gminy adresu i z jednostek (gmina albo gmina|dzielnica),
  // w których jest coś w promieniu R + 2 km – je sprawdzamy w GUGiK jak dotąd. dane: [{g, r}] plików; -> [{r, g, d (km albo null)}].
  function kandydaciWsp(dane, lat, lon, R, t7Adresu, odl) {
    var out = [], blisko = {};
    if (t7Adresu) blisko[t7Adresu] = 1;
    dane.forEach(function (d) {
      d.r.forEach(function (r) {
        if (r[15] == null || r[16] == null) return;
        var g = d.g[r[4]], x = odl(lat, lon, r[15], r[16]);
        if (x <= R + 2) { blisko[g[0] + "|" + (r[8] || "")] = 1; blisko[g[0]] = blisko[g[0]] || 2; }
        if (x <= R + 1e-9) out.push({ r: r, g: g, d: x });
      });
    });
    dane.forEach(function (d) {
      d.r.forEach(function (r) {
        if (r[15] != null && r[16] != null) return;
        var g = d.g[r[4]], k = g[0] + "|" + (r[8] || "");
        // gmina adresu cała; inne gminy i dzielnice tylko te, w których coś jest blisko
        if (blisko[k] || blisko[g[0]] === 1) out.push({ r: r, g: g, d: null });
      });
    });
    return out;
  }

  // ---------------------------------------------------------------- kilka miejscowości o tej samej nazwie
  // Usługa adresowa dla „warszawa” zwraca stolicę i 9 wsi (teryt: 6 cyfr gminy). M: /dane/miejsca.json
  // {g: {TERYT7: [nazwa gminy, szkół w gminie, szkół w mieście o nazwie gminy]}, p: powiaty, w: województwa};
  // dz: dzielnice i delegatury {TERYT7: nazwa}. Miasto: gmina miejska albo miasto o nazwie gminy miejsko-wiejskiej.
  function jednostkaMiejsca(w, M, dz, fold) {
    var d = String(w.teryt || "").replace(/\D/g, "").slice(0, 6);
    if (d.length < 6 || !M || !M.g) return null;
    if (!M.by6) {
      M.by6 = {};
      Object.keys(M.g).forEach(function (k) { (M.by6[k.slice(0, 6)] = M.by6[k.slice(0, 6)] || []).push(k); });
    }
    var l = M.by6[d] || [], dzn = "";
    if (!l.length) {   // dzielnica Warszawy albo delegatura (Kraków, Łódź, Poznań, Wrocław)
      var k = Object.keys(dz || {}).filter(function (x) { return x.slice(0, 6) === d; })[0];
      if (k && M.g[k.slice(0, 4) + "011"]) { l = [k.slice(0, 4) + "011"]; dzn = dz[k]; }
    }
    if (!l.length) return null;
    var t7 = l.filter(function (x) { return x[6] === "1"; })[0] || l.filter(function (x) { return x[6] === "3"; })[0] || l[0];
    var g = M.g[t7], nazwa = String(g[0]).replace(/\s*\(.*\)$/, "");
    var miasto = t7[6] === "1" || (t7[6] === "3" && fold(nazwa) === fold(w.miasto));
    return { t7: t7, miasto: miasto, wies: !miasto && (t7[6] === "2" || t7[6] === "3"), gmina: nazwa, dz: dzn,
      n: miasto && t7[6] === "3" ? g[2] : g[1] };
  }
  function opisAdresu(w) {
    var ul = w.ulica ? w.ulica.replace(/^ulica\s+/i, "ul. ").replace(/^aleja\s+/i, "al. ").replace(/^plac\s+/i, "pl. ") : "";
    return [w.miasto, [ul, w.nr].filter(Boolean).join(" ")].filter(Boolean).join(", ");
  }
  // „Warszawa – wieś, gm. Wolbrom, pow. olkuski, małopolskie”; nazwy z TERYT (M), a bez pliku – z odpowiedzi usługi
  function opisMiejsca(w, j, M, fold) {
    var cz = [], t4 = j ? j.t7.slice(0, 4) : String(w.teryt || "").replace(/\D/g, "").slice(0, 4);
    if (j) cz.push(j.miasto ? "miasto" + (j.dz ? " (" + j.dz + ")" : "") : j.wies ? "wieś" : "");
    var gm = j ? (j.miasto ? "" : j.gmina) : w.gmina;
    if (gm) cz.push("gm. " + gm);
    var pw = (M && M.p && M.p[t4]) || w.powiat;
    if (pw && !(t4.length === 4 && +t4.slice(2) >= 61) && fold(pw) !== fold(w.miasto)) cz.push("pow. " + String(pw).replace(/^(powiat|pow\.)\s*/i, ""));
    var wj = (M && M.w && M.w[t4.slice(0, 2)]) || String(w.woj || "").toLowerCase();
    if (wj) cz.push(wj);
    cz = cz.filter(Boolean);
    return opisAdresu(w) + (cz.length ? " – " + cz.join(", ") : "");
  }
  // trafienia -> opcje {w, j, miasto, n, opis}: miasta najpierw, według liczby szkół; potem pozostałe. Przy samej nazwie
  // miejscowości wsie z jednej gminy łączymy (pokazujemy wtedy wszystkie szkoły gminy, więc wynik byłby ten sam);
  // przy adresie z ulicą osobno każde miejsce dalej niż 1 km od pozostałych.
  function miejscaTrafien(lista, M, dz, fold, odleglosc) {
    var samaNazwa = lista.every(function (w) { return !w.nr && !w.ulica; }), opcje = [];
    lista.forEach(function (w) {
      var j = jednostkaMiejsca(w, M, dz, fold);
      var klucz = samaNazwa && j ? j.t7 + (j.miasto ? "|m" : "|w") : String(w.teryt).slice(0, 6) + "|" + fold(w.miasto) + "|" + (samaNazwa ? "" : w.simc);
      var jest = opcje.filter(function (o) { return o.klucz === klucz && (samaNazwa || odleglosc(o.w.lat, o.w.lon, w.lat, w.lon) <= 1); })[0];
      if (!jest) opcje.push({ w: w, j: j, klucz: klucz, miasto: !!(j && j.miasto), n: j ? j.n : 0 });
    });
    opcje.forEach(function (o, i) { o.i = i; o.opis = opisMiejsca(o.w, o.j, M, fold); });
    opcje.sort(function (a, b) { return (b.miasto - a.miasto) || (b.n - a.n) || (a.i - b.i); });
    // takie same opisy (np. dwie ulice o tej nazwie w jednej wsi): kod pocztowy, potem numer
    var ile = {};
    opcje.forEach(function (o) { ile[o.opis] = (ile[o.opis] || 0) + 1; });
    opcje.forEach(function (o) { if (ile[o.opis] > 1 && o.w.kod) o.opis += " (" + o.w.kod + ")"; });
    ile = {};
    opcje.forEach(function (o) { var k = o.opis; ile[k] = (ile[k] || 0) + 1; if (ile[k] > 1) o.opis += " – miejsce " + ile[k]; });
    // bez pytania: jedno miejsce albo miasto z największą liczbą szkół (gdy to samo miasto nie ma drugiego punktu)
    var wybor = -1;
    if (opcje.length === 1) wybor = 0;
    else if (opcje[0].miasto && !opcje.slice(1).some(function (o) { return o.j && o.j.t7 === opcje[0].j.t7 && o.miasto; })) wybor = 0;
    return { opcje: opcje, wybor: wybor, samaNazwa: samaNazwa };
  }

  function odmiana(n, a, b, c) {
    var m10 = n % 10, m100 = n % 100;
    if (n === 1) return a;
    return m10 >= 2 && m10 <= 4 && (m100 < 12 || m100 > 14) ? b : c;
  }

  var API = { PROMIENIE: PROMIENIE, ROWNOLEGLE: ROWNOLEGLE, MAKS_ADRESOW: MAKS_ADRESOW, SASIEDZI: SASIEDZI,
    top5: top5, sortuj: sortuj, filtruj: filtruj, wPromieniu: wPromieniu, prefiks: prefiks, zawez: zawez,
    jednostkaZTeryt: jednostkaZTeryt, jednostkiZSond: jednostkiZSond, dodajPary: dodajPary, kluczJedn: kluczJedn,
    kandydaciWsp: kandydaciWsp, zakresCalego: zakresCalego, odmiana: odmiana, jednostkaMiejsca: jednostkaMiejsca,
    opisMiejsca: opisMiejsca, miejscaTrafien: miejscaTrafien, start: start };

  // ================================================================ strona
  function start() {
    var root = document.querySelector("[data-najblizej]");
    if (!root || !self.SW_GEO || !self.SW_ODL) return;
    var GEO = self.SW_GEO, ODL = self.SW_ODL;
    var URL_W = root.getAttribute("data-woj"), URL_IDX = root.getAttribute("data-indeks"), SPRITE = root.getAttribute("data-sprite") || "";
    var URL_MIEJSCA = root.getAttribute("data-miejsca") || "";
    var DZ = {}, ZASIEG = {};
    try { DZ = JSON.parse(root.getAttribute("data-dz") || "{}"); } catch (e) { DZ = {}; }
    try { ZASIEG = JSON.parse(root.getAttribute("data-zasieg") || "{}"); } catch (e) { ZASIEG = {}; }
    var TRYB_WSP = Object.keys(ZASIEG).length > 0;   // dane mają współrzędne szkół (data/geo.json): bez pytania o dzielnicę
    function $(s) { return root.querySelector(s); }
    var form = $("[data-nj-form]"), wej = $("#nj-adres"), bGps = $("[data-nj-gps]");
    var stan = $("[data-nj-stan]"), stanT = $("[data-nj-stan-t]"), pasekBox = $("[data-nj-pasek-box]"), pasek = $("[data-nj-pasek]");
    var wybor = $("[data-nj-wybor]"), bladBox = $("[data-nj-blad]"), wyn = $("[data-nj-wyn]");
    var pamiec = GEO.Pamiec("sw-geo", "1", 5000);
    var dzis = Math.floor(Date.now() / 864e5);

    var S = { P: null, R: 2, gen: 0, ster: null, sondy: {}, woj: {}, dodane: [], dzAdresu: null, jedn: [], kand: [],
      f: { sort: "odl", pub: "", oc: 0 }, znane: {}, pokaz: POKAZ, mapa: null, start: { uug: 0, uldk: 0 }, zPamieci: 0 };

    // ------------------------------------------------------------ pomocnicze
    function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
    function ik(k) { return '<svg class="ic" aria-hidden="true" focusable="false"><use href="' + SPRITE + "#i-" + k + '"/></svg>'; }
    function liczba(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, " "); }
    // pierścień oceny: klasa g<ocena w dziesiątych> ustawia wypełnienie (style.css), kolor według progu, pasek od 9,0
    var PASEK = "Ocena 9,0 i wyżej – jak czerwony pasek na świadectwie";
    function ocKl(t) { return "oc g" + t + " oc-" + (t >= 70 ? "hi" : t >= 40 ? "mid" : "lo") + (t >= 90 ? " oc-pasek" : ""); }
    function plac(n) { return liczba(n) + " " + odmiana(n, "szkoła", "szkoły", "szkół"); }
    function proc(x) { return x == null ? "–" : String(Math.round(x * 10) / 10).replace(".", ",") + "%"; }
    var PRZ = ["polski", "matematyka", "angielski"], STN = ["", "najniższy", "bardzo niski", "niski", "niżej średni", "średni", "wyżej średni", "wysoki", "bardzo wysoki", "najwyższy"];
    function chip(st) { return st ? '<span class="st st' + st + '" title="stanin ' + st + ": " + STN[st] + '">' + st + '<span class="sr"> (stanin: ' + STN[st] + ")</span></span>" : ""; }
    function wyniki(p) {
      var w = p.wyn[String(S.rok)];
      if (!w) return '<p class="nj-bw">Brak wyników egzaminu z ' + S.rok + "</p>";
      return '<ul class="rk-w">' + w.map(function (x, i) { return x ? '<li><span class="rk-p">' + PRZ[i] + "</span><b>" + proc(x[1]) + "</b>" + chip(x[2]) + "</li>" : ""; }).join("") + "</ul>";
    }
    function ocena(s) { return Math.floor(s / 10) + "," + (s % 10); }
    function km(r) { return String(r).replace(".", ",") + " km"; }
    function pokazStan(t, ile, z) {
      stan.hidden = false;
      stanT.textContent = t;
      if (ile) {
        pasekBox.hidden = false;
        var proc = Math.round(100 * (z || 0) / ile);
        pasek.style.width = proc + "%";
        pasekBox.setAttribute("aria-valuenow", String(proc));
        pasekBox.setAttribute("aria-valuetext", (z || 0) + " z " + ile);
      } else pasekBox.hidden = true;
    }
    function ukryjStan() { stan.hidden = true; }
    function pokazBlad(html) { bladBox.innerHTML = html; bladBox.hidden = false; ukryjStan(); wyn.hidden = true; }
    function woj(w) {
      if (!S.woj[w]) {
        S.woj[w] = fetch(URL_W.replace("{w}", w)).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (d) {
          d.gm = {};
          d.g.forEach(function (g) { d.gm[g[0]] = g; });
          return d;
        });
        S.woj[w].catch(function () { delete S.woj[w]; });
      }
      return S.woj[w];
    }
    function kontekst(dane) {
      var ctx = { gminy: {}, dz: DZ, dzMiasta: {} };
      dane.forEach(function (d) {
        d.g.forEach(function (g) { ctx.gminy[g[0]] = g[1]; });
        d.r.forEach(function (r) {
          var t7 = d.g[r[4]][0];
          if (r[8] && SASIEDZI[t7]) {
            var l = ctx.dzMiasta[t7] = ctx.dzMiasta[t7] || [];
            if (l.indexOf(r[8]) < 0) l.push(r[8]);
          }
        });
      });
      Object.keys(ctx.dzMiasta).forEach(function (t) { ctx.dzMiasta[t].sort(function (a, b) { return a.localeCompare(b, "pl"); }); });
      return ctx;
    }
    function nazwaJedn(j, ctx) {
      var g = ctx.gminy[j.t7] || "";
      if (j.dz) return j.dz + (g ? " (" + g + ")" : "");
      return (/miasto|\(/.test(g) ? "" : (g && j.t7[6] === "1" ? "miasto " : "gmina ")) + g;
    }

    // ------------------------------------------------------------ 1. punkt startowy
    function szukajAdresu(q) {
      q = String(q || "").trim();
      if (q.length < 3) { pokazBlad("<p>Wpisz adres, np. <b>Piaseczno, Puławska 42</b> albo <b>Kraków, Długa 1</b>.</p>"); return; }
      var gen = nowe();
      pokazStan("Szukamy adresu w usłudze adresowej GUGiK…");
      GEO.szukajAdresu(q).then(function (lista) {
        if (gen !== S.gen) return;
        if (!lista.length) {
          pokazBlad("<p><b>Nie znaleźliśmy tego adresu.</b> Wpisz miejscowość, ulicę i numer domu, np. „Piaseczno, Puławska 42”. " +
            "Na wsi bez nazw ulic: „Nadarzyn 15”. Możesz też użyć lokalizacji z telefonu.</p>");
          return;
        }
        var kod = GEO.kodZTekstu(q);
        if (kod) { var zk = lista.filter(function (w) { return w.kod === kod; }); if (zk.length) lista = zk; }
        var rozne = lista.filter(function (w, i) {
          return i === 0 || ODL.odleglosc(lista[0].lat, lista[0].lon, w.lat, w.lon) > 1 || w.teryt.slice(0, 6) !== lista[0].teryt.slice(0, 6);
        });
        if (rozne.length < 2) { ustawPunkt(punktZAdresu(lista[0]), gen); return; }
        // kilka miejscowości albo miejsc: miasto wybieramy od razu, wsie – pytamy (z gminą, powiatem i województwem)
        miejsca().then(function (M) {
          if (gen !== S.gen) return;
          var r = miejscaTrafien(lista, M, DZ, GEO.fold, ODL.odleglosc);
          if (r.wybor < 0) { wybierzAdres(r.opcje.slice(0, 12), gen, r.samaNazwa); return; }
          if (r.opcje.length > 1) S.miejsca = { opcje: r.opcje, wyb: r.wybor };
          ustawPunkt(punktZAdresu(r.opcje[r.wybor].w), gen);
        });
      }, function () {
        if (gen !== S.gen) return;
        pokazBlad("<p><b>Usługa adresowa GUGiK nie odpowiada.</b> To usługa państwowa i czasem działa wolno. Spróbuj ponownie za chwilę " +
          'albo <button type="button" class="lnk" data-nj-gps2>użyj lokalizacji</button>.</p>');
      });
    }
    var miejscaP = null;
    function miejsca() {
      if (!miejscaP) {
        miejscaP = URL_MIEJSCA ? fetch(URL_MIEJSCA).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }) : Promise.reject(new Error("brak"));
        miejscaP = miejscaP.catch(function () { miejscaP = null; return null; });
      }
      return miejscaP;
    }
    function punktZAdresu(w) {
      return { lat: w.lat, lon: w.lon, E: w.E, N: w.N, opis: opisAdresu(w), kod: w.kod, teryt: w.teryt, czesc: w.czesc,
        dokl: w.nr ? "adres" : (w.ulica ? "ulica" : "miejscowosc") };
    }
    function wybierzAdres(opcje, gen, samaNazwa) {
      ukryjStan();
      wyn.hidden = true;   // wyniki poprzedniego wyszukiwania nie mieszają się z pytaniem
      var nazwa = opcje[0].w.miasto;
      wybor.innerHTML = "<p><b>" + (samaNazwa && opcje.every(function (o) { return o.w.miasto === nazwa; })
        ? "Jest kilka miejscowości o nazwie „" + esc(nazwa) + "”. O którą chodzi?" : "Ten adres jest w kilku miejscach. O który chodzi?") +
        "</b></p><ul class=\"nj-wyb\">" + opcje.map(function (o, i) {
          return '<li><button type="button" class="btn jasny" data-nj-adr="' + i + '">' + esc(o.opis) + "</button></li>";
        }).join("") + "</ul>";
      wybor.hidden = false;
      wybor.querySelectorAll("[data-nj-adr]").forEach(function (b) {
        b.addEventListener("click", function () {
          if (gen !== S.gen) return;
          wybor.hidden = true;
          ustawPunkt(punktZAdresu(opcje[+b.getAttribute("data-nj-adr")].w), gen);
        });
      });
      var b0 = wybor.querySelector("button");
      if (b0) b0.focus();
    }
    function punktZWsp(lat, lon, opis, dokl) {
      var p = ODL.doPuwg92(lat, lon);
      return { lat: lat, lon: lon, E: p[0], N: p[1], opis: opis, kod: "", teryt: "", czesc: "", dokl: dokl };
    }
    function lokalizacja() {
      if (!navigator.geolocation) { pokazBlad("<p>Ta przeglądarka nie udostępnia lokalizacji. Wpisz adres.</p>"); return; }
      var gen = nowe();
      pokazStan("Pytamy przeglądarkę o Twoją lokalizację…");
      navigator.geolocation.getCurrentPosition(function (poz) {
        if (gen !== S.gen) return;
        var c = poz.coords, lat = c.latitude, lon = c.longitude;
        if (!ODL.wPolsce(lat, lon)) { pokazBlad("<p>Twoja lokalizacja jest poza Polską. Wpisz adres w Polsce.</p>"); return; }
        var dok = c.accuracy > 150 ? " (dokładność ok. " + (c.accuracy >= 1000 ? km(Math.round(c.accuracy / 100) / 10) : Math.round(c.accuracy / 10) * 10 + " m") + ")" : "";
        ustawPunkt(punktZWsp(lat, lon, "Twoja lokalizacja" + dok, "gps"), gen);
      }, function (e) {
        if (gen !== S.gen) return;
        pokazBlad(e && e.code === 1 ? "<p>Nie mamy zgody na lokalizację. Zezwól na nią w przeglądarce albo wpisz adres.</p>"
          : "<p>Nie udało się ustalić lokalizacji. Wpisz adres.</p>");
      }, { enableHighAccuracy: false, timeout: 15000, maximumAge: 300000 });
    }
    function nowe(innaMiejscowosc) {
      S.gen++;
      if (!innaMiejscowosc) S.miejsca = null;
      if (S.ster) S.ster.stop = true;
      S.ster = null;
      bladBox.hidden = true;
      wybor.hidden = true;
      wyn.classList.add("nj-stare");  // poprzednie wyniki przygaszone, dopóki nie ma nowych
      $("[data-nj-r-set]").hidden = false;
      S.start = { uug: GEO.licznik.uug, uldk: GEO.licznik.uldk };
      S.zPamieci = 0;
      return S.gen;
    }
    function ustawPunkt(P, gen) {
      S.P = P;
      S.dodane = [];
      S.dzAdresu = null;
      S.cale = null;
      // sama miejscowość (bez ulicy i numeru): wszystkie szkoły miejscowości albo gminy, bez promienia
      if (P.dokl === "miejscowosc") { caleMiasto(gen); return; }
      szukajWokol(gen);
    }

    // ------------------------------------------------------------ tryb „całe miasto”
    function caleMiasto(gen, t7z) {
      var P = S.P;
      pokazStan("Szukamy wszystkich szkół: " + ((P.opis || "").split(",")[0] || "ta miejscowość") + "…");
      var tP = t7z ? Promise.resolve(t7z) : P.teryt ? Promise.resolve(P.teryt) : sonduj(P.lat, P.lon);
      tP.then(function (t) {
        if (gen !== S.gen) return null;
        return t || zGminyNazwy(P);
      }).then(function (t) {
        if (gen !== S.gen) return;
        if (!t || WOJ.indexOf(String(t).slice(0, 2)) < 0) {
          pokazBlad("<p><b>Nie udało się ustalić gminy tej miejscowości.</b> Wpisz też ulicę i numer domu albo wybierz gminę na stronie <a href=\"/szkoly/\">Szkoły podstawowe w Polsce</a>.</p>");
          return;
        }
        return woj(String(t).slice(0, 2)).then(function (d) {
          if (gen !== S.gen) return;
          var ctx = kontekst([d]);
          S.ctx = ctx;
          var j = jednostkaZTeryt(t, ctx);
          if (!j || !d.gm[j.t7]) { pokazBlad("<p>W naszych danych nie ma szkół podstawowych w tej gminie. Wybierz gminę na stronie <a href=\"/szkoly/\">Szkoły podstawowe w Polsce</a>.</p>"); return; }
          var g = d.gm[j.t7], wszystkie = d.r.filter(function (r) { return d.g[r[4]][0] === j.t7; });
          var z = zakresCalego(j.t7, g[1], t7z ? "" : (P.opis || "").split(",")[0], wszystkie, GEO.fold);
          S.cale = { t7: j.t7, nazwa: z.zakres === "gmina" && j.t7[6] !== "1" ? "gmina " + z.nazwa : z.nazwa, zakres: z.zakres,
            href: "/szkoly/" + g[2] + "/", nGminy: wszystkie.length, dz: ctx.dzMiasta[j.t7] || null, dzF: {} };
          if (t7z) P.opis = S.cale.nazwa;
          S.kand = z.rows.map(function (r) {
            var p = zWiersza(r, d.g[r[4]], 0), w = p.wsp ? { lat: p.wsp[0], lon: p.wsp[1] } : zPamieci(p.klucz);
            if (w) { p.lat = w.lat; p.lon = w.lon; }
            p.d = null;
            return p;
          });
          S.rok = d.rok;
          S.wybrane = S.kand;
          S.ok = S.kand; S.brak = []; S.niesprawdzone = []; S.zostalo = 0; S.zPam = 0;
          S.zDanych = S.kand.filter(function (p) { return p.wsp; }).length;
          if (S.f.sort === "odl") S.f.sort = "ocena";
          S.pokaz = POKAZ;
          ustawFiltry();
          ukryjStan();
          rysuj(true);
        });
      }).catch(function () {
        if (gen === S.gen) pokazBlad("<p>Coś poszło nie tak przy wczytywaniu danych. Odśwież stronę i spróbuj ponownie.</p>");
      });
    }
    function filtrDz(l) {
      var f = S.cale && S.cale.dzF, klucze = f ? Object.keys(f) : [];
      return klucze.length ? l.filter(function (p) { return f[p.dz]; }) : l;
    }
    function rysujDzielnice() {
      var box = $("[data-nj-dzf]"), c = S.cale;
      if (!c || !c.dz) { box.hidden = true; box.innerHTML = ""; return; }
      var licz = {};
      S.kand.forEach(function (p) { if (p.dz) licz[p.dz] = (licz[p.dz] || 0) + 1; });
      var wyb = Object.keys(c.dzF).length;
      box.innerHTML = '<p class="nj-dz-h">Dzielnice <span class="note">(możesz wybrać kilka)</span></p><ul class="nj-dz-l">' +
        '<li><button type="button" class="nj-chip" data-nj-dz-f="" aria-pressed="' + (!wyb) + '">Wszystkie dzielnice</button></li>' +
        c.dz.filter(function (x) { return licz[x]; }).map(function (x) {
          return '<li><button type="button" class="nj-chip" data-nj-dz-f="' + esc(x) + '" aria-pressed="' + (!!c.dzF[x]) + '">' + esc(x) + " <span>" + licz[x] + "</span></button></li>";
        }).join("") + "</ul>";
      box.hidden = false;
    }

    // ------------------------------------------------------------ 2. gminy i dzielnice w okolicy
    function sonduj(lat, lon) {
      var p = ODL.doPuwg92(lat, lon), k = Math.round(p[0] / 300) + "|" + Math.round(p[1] / 300);
      if (!(k in S.sondy)) {
        S.sondy[k] = GEO.jednostka(p[0], p[1]).catch(function () { delete S.sondy[k]; return null; });
      }
      return S.sondy[k];
    }
    function punktySond(P, R) {
      var pts = [[P.lat, P.lon]];
      var ringi = R <= 1 ? [[R, 6]] : R <= 2 ? [[R, 8]] : R <= 5 ? [[R / 2, 6], [R, 12]] : [[R / 2, 8], [R, 16]];
      ringi.forEach(function (x, i) { pts = pts.concat(ODL.punktyOkregu(P.lat, P.lon, x[0], x[1], i * 15)); });
      return pts;
    }
    function szukajWokol(gen) {
      gen = gen || nowe();
      if (TRYB_WSP) { szukajWsp(gen); return; }
      var P = S.P, R = S.R;
      pokazStan("Sprawdzamy, w których gminach leży okolica w promieniu " + km(R) + "…");
      var pts = punktySond(P, R);
      var zadania = pts.map(function (p) { return function () { return sonduj(p[0], p[1]); }; });
      var ster = S.ster = {};
      GEO.kolejka(zadania, ROWNOLEGLE, null, ster, 1000).then(function (wyn) {
        if (gen !== S.gen) return;
        var teryty = wyn.map(function (x) { return x && x.ok ? x.v : null; });
        // kod z usługi adresowej (jeśli jest): zaraz po środku z ULDK, a gdy ULDK nie odpowiedział – jako środek
        if (P.teryt) teryty.splice(teryty[0] ? 1 : 0, teryty[0] ? 0 : 1, P.teryt);
        var woje = {};
        teryty.forEach(function (t) { if (t && WOJ.indexOf(t.slice(0, 2)) >= 0) woje[t.slice(0, 2)] = 1; });
        var lista = Object.keys(woje);
        var awaryjnie = !lista.length;
        return (awaryjnie ? zGminyNazwy(P) : Promise.resolve(null)).then(function (zNazwy) {
          if (gen !== S.gen) return;
          if (awaryjnie) {
            if (!zNazwy) {
              pokazBlad("<p><b>Nie udało się ustalić gminy dla tego miejsca.</b> Usługa GUGiK nie odpowiada albo adres jest poza listą gmin. " +
                "Spróbuj za chwilę albo wybierz gminę w <a href=\"/szukaj/\">wyszukiwarce z filtrami</a>.</p>");
              return;
            }
            teryty = [zNazwy];
            lista = [zNazwy.slice(0, 2)];
          }
          return Promise.all(lista.map(function (w) { return woj(w).catch(function () { return null; }); })).then(function (dane) {
            if (gen !== S.gen) return;
            dane = dane.filter(Boolean);
            if (!dane.length) throw new Error("dane");
            var ctx = kontekst(dane);
            S.ctx = ctx;
            var sondy = teryty.map(function (t) { return t ? jednostkaZTeryt(t, ctx) : null; });
            if (!S.dzAdresu) S.dzAdresu = dzielnicaAdresu(P, sondy, ctx);
            var j = jednostkiZSond(sondy, ctx, R, S.dzAdresu);
            if (j.potrzebnaDz) { wybierzDzielnice(j.potrzebnaDz, ctx, gen); return; }
            S.miastaBezDz = j.miastaBezDz || [];
            var jedn = dodajPary(j.jednostki, ctx.gminy);
            S.dodane.forEach(function (d) { if (!jedn.some(function (x) { return kluczJedn(x) === kluczJedn(d); })) jedn.push(d); });
            S.jedn = jedn;
            return zbierz(dane, ctx, gen);
          });
        });
      }).catch(function () {
        if (gen === S.gen) pokazBlad("<p>Coś poszło nie tak przy wczytywaniu danych. Odśwież stronę i spróbuj ponownie.</p>");
      });
    }
    // tryb ze współrzędnymi: bez ULDK i bez geokodowania szkół, które mają współrzędne w naszych danych
    function szukajWsp(gen) {
      var P = S.P, R = S.R, lista = ODL.wojewodztwa(P.lat, P.lon, R, ZASIEG);
      var wA = P.teryt ? P.teryt.slice(0, 2) : "";
      if (WOJ.indexOf(wA) >= 0 && lista.indexOf(wA) < 0) lista.push(wA);
      if (!lista.length) { pokazBlad("<p>W promieniu " + km(R) + " od tego miejsca nie ma szkół z naszych danych. Sprawdź adres albo wybierz większy promień.</p>"); return; }
      pokazStan("Szukamy szkół w promieniu " + km(R) + "…");
      Promise.all(lista.map(function (w) { return woj(w).catch(function () { return null; }); })).then(function (dane) {
        if (gen !== S.gen) return;
        dane = dane.filter(Boolean);
        if (!dane.length) throw new Error("dane");
        var ctx = kontekst(dane);
        S.ctx = ctx;
        var j0 = P.teryt ? jednostkaZTeryt(P.teryt, ctx) : null;
        S.jedn = j0 ? [j0] : [];
        S.miastaBezDz = [];
        // jednostka adresu: w mieście z dzielnicami tylko dzielnica (szkoły bez współrzędnych z całego miasta to za dużo zapytań)
        var kand = kandydaciWsp(dane, P.lat, P.lon, R, j0 ? j0.t7 + (j0.dz ? "|" + j0.dz : "") : null, ODL.odleglosc);
        S.kand = kand.map(function (x) {
          var p = zWiersza(x.r, x.g, x.d != null ? 0 : 1);
          if (p.wsp) S.znane[p.klucz] = p.wsp;
          return p;
        });
        S.rok = dane[0].rok;
        ustal(gen);
      }).catch(function () {
        if (gen === S.gen) pokazBlad("<p>Coś poszło nie tak przy wczytywaniu danych. Odśwież stronę i spróbuj ponownie.</p>");
      });
    }
    function zWiersza(r, g, ji) {
      var t7 = g[0];
      var p = { id: r[0], nazwa: r[1], k: new Set(r[2].split(" ")), s: r[10] || 0, rk: r[11] || 0, uczniowie: r[3],
        href: r[7], w: t7.slice(0, 2), t7: t7, dz: r[8] || "", adres: r[6], m: r[5],
        ul: r[12] || "", nr: r[13] || "", kod: r[14] || "", tel: r[9], wyn: r[17] || {}, gmina: g[1], jedn: ji, d: null,
        wsp: r[15] != null && r[16] != null ? [r[15], r[16]] : null };
      p.klucz = GEO.kluczPlacowki(p);
      return p;
    }
    function dzielnicaAdresu(P, sondy, ctx) {
      var s = sondy[0];
      if (P.teryt && s && s.dz) return s;
      for (var i = 0; i < sondy.length && i < 2; i++) if (sondy[i] && sondy[i].dz) return sondy[i];
      // część miasta z usługi adresowej (np. „Mokotów”), gdy pasuje do nazwy dzielnicy
      var miasto = sondy[0] && ctx.dzMiasta[sondy[0].t7] ? sondy[0].t7 : null;
      if (miasto && P.czesc) {
        var f = GEO.fold(P.czesc), dz = ctx.dzMiasta[miasto].filter(function (x) { return GEO.fold(x) === f; })[0];
        if (dz) return { t7: miasto, dz: dz };
      }
      return null;
    }
    // awaryjnie, gdy nie ma kodu TERYT: nazwa miejscowości z usługi adresowej w naszym indeksie gmin i miejscowości
    function zGminyNazwy(P) {
      var nazwa = GEO.fold((P.opis || "").split(",")[0]);
      if (!nazwa || !URL_IDX) return Promise.resolve(null);
      return fetch(URL_IDX).then(function (r) { return r.json(); }).then(function (idx) {
        var g = idx.g.filter(function (x) { return x[3] && GEO.fold(x[0].replace(/^gmina\s+/, "").replace(/\s*\(.*\)$/, "")) === nazwa; });
        return g.length === 1 ? g[0][3] : null;
      }).catch(function () { return null; });
    }
    function wybierzDzielnice(t7, ctx, gen) {
      ukryjStan();
      var miasto = ctx.gminy[t7] || "miasto";
      wybor.innerHTML = "<p><b>W której dzielnicy jest adres?</b> " + esc(miasto) + " ma " + liczba(ctx.dzMiasta[t7].length) +
        " dzielnic i dziesiątki szkół, więc zaczniemy od jednej. Dzielnice obok dodasz potem jednym kliknięciem.</p><ul class=\"nj-wyb\">" +
        ctx.dzMiasta[t7].map(function (d) { return '<li><button type="button" class="btn jasny" data-nj-dz="' + esc(d) + '">' + esc(d) + "</button></li>"; }).join("") + "</ul>";
      wybor.hidden = false;
      wybor.querySelectorAll("[data-nj-dz]").forEach(function (b) {
        b.addEventListener("click", function () {
          if (gen !== S.gen) return;
          wybor.hidden = true;
          S.dzAdresu = { t7: t7, dz: b.getAttribute("data-nj-dz") };
          szukajWokol();
        });
      });
      var b0 = wybor.querySelector("button");
      if (b0) b0.focus();
    }

    // ------------------------------------------------------------ 3–4. szkoły i ich położenie
    function zbierz(dane, ctx, gen) {
      var rank = {};
      S.jedn.forEach(function (j, i) { rank[kluczJedn(j)] = i; });
      var miastaJ = {};
      S.jedn.forEach(function (j, i) { if (j.dz && !(j.t7 in miastaJ)) miastaJ[j.t7] = i; });
      var kand = [];
      dane.forEach(function (d) {
        d.r.forEach(function (r) {
          var g = d.g[r[4]], t7 = g[0], k = t7 + (r[8] && ctx.dzMiasta[t7] ? "|" + r[8] : "");
          var ji = rank[k];
          if (ji === undefined && ctx.dzMiasta[t7] && !r[8] && t7 in miastaJ) ji = miastaJ[t7];  // bez przypisanej dzielnicy
          if (ji === undefined && rank[t7] !== undefined) ji = rank[t7];
          if (ji === undefined) return;
          var p = zWiersza(r, g, ji);
          if (p.wsp) S.znane[p.klucz] = p.wsp;  // współrzędne z pliku danych
          kand.push(p);
        });
      });
      S.kand = kand;
      S.rok = dane.length ? dane[0].rok : 0;
      ustal(gen);
    }
    function zPamieci(k) {
      if (S.znane[k]) return { lat: S.znane[k][0], lon: S.znane[k][1] };
      if (!pamiec.ma(k)) return undefined;
      var v = pamiec.daj(k);
      if (Array.isArray(v)) return { lat: v[0], lon: v[1] };
      if (typeof v === "number" && v < 0 && dzis + v <= WAZNOSC_BRAKU) return null;
      return undefined;
    }
    function ustal(gen) {
      // adresy z pamięci są za darmo, więc „Sprawdź kolejne” to po prostu następne MAKS_ADRESOW nowych adresów
      var z = zawez(S.kand, { kod: S.P.kod, limit: MAKS_ADRESOW, znane: function (k) { return zPamieci(k) !== undefined; } });
      S.zostalo = z.zostalo;
      S.wybrane = z.wybrane;
      var byKlucz = {}, noweZb = {};
      z.wybrane.forEach(function (p) { (byKlucz[p.klucz] = byKlucz[p.klucz] || []).push(p); });
      var nowe = z.nowe, ile = nowe.length;
      nowe.forEach(function (k) { noweZb[k] = 1; });
      S.zPam = z.wybrane.filter(function (p) { return !p.wsp && !noweZb[p.klucz]; }).length;
      S.bledy = {};
      if (!ile) { policz(gen); return; }
      var nPl = nowe.reduce(function (s, k) { return s + byKlucz[k].length; }, 0);
      var txt = "Ustalamy położenie " + liczba(nPl) + " " + odmiana(nPl, "szkoły", "szkół", "szkół") + "…";
      pokazStan(txt, ile, 0);
      var ster = S.ster = {};
      var zadania = nowe.map(function (k) {
        return function () {
          return GEO.geokodujPlacowke(byKlucz[k][0]).then(function (w) {
            if (w && w.lat != null) pamiec.ustaw(k, [Math.round(w.lat * 1e5) / 1e5, Math.round(w.lon * 1e5) / 1e5]);
            else if (w && w.pewny) pamiec.ustaw(k, -dzis);
            else S.bledy[k] = 1;
            return w;
          }, function (e) { S.bledy[k] = 1; throw e; });
        };
      });
      GEO.kolejka(zadania, ROWNOLEGLE, function (zr, n) {
        if (gen === S.gen) pokazStan(txt, n, zr);
      }, ster, 6).then(function (wyniki) {
        if (gen !== S.gen) return;
        nowe.forEach(function (k, i) { if (!wyniki[i]) S.bledy[k] = 1; });
        S.przerwane = !!ster.przerwane;
        pamiec.zapisz();
        policz(gen);
      });
    }

    // ------------------------------------------------------------ 5. wyniki
    function policz(gen) {
      if (gen !== S.gen) return;
      var P = S.P, R = S.R, ok = [], brak = [], bledy = [];
      S.zPamieci = 0;
      S.zDanych = 0;
      S.wybrane.forEach(function (p) {
        var w = p.wsp ? { lat: p.wsp[0], lon: p.wsp[1] } : zPamieci(p.klucz);
        if (p.wsp) S.zDanych++;
        p.d = null;
        if (w) { p.lat = w.lat; p.lon = w.lon; p.d = ODL.odleglosc(P.lat, P.lon, w.lat, w.lon); ok.push(p); }
        else if (w === null) brak.push(p);
        else bledy.push(p);
      });
      S.ok = ok; S.brak = brak; S.niesprawdzone = bledy;
      S.wPromieniu = wPromieniu(ok, R);
      ukryjStan();
      rysuj(true);
    }
    function kartaTop(p, i) {
      var pub = p.k.has("pub");
      return '<li class="nj-k"><span class="nj-nr" aria-hidden="true">' + (i + 1) + '</span><div class="nj-kb">' +
        '<h3 class="nj-kn"><span class="sr">' + (i + 1) + ". miejsce: </span><a href=\"" + esc(p.href) + '">' + esc(p.nazwa) + "</a></h3>" +
        '<div class="nj-liczby"><p class="nj-odl">' + (p.d != null ? "<b>" + ODL.km(p.d) + "</b> od adresu" : p.dz ? "<b>" + esc(p.dz) + "</b>" : S.cale && S.cale.zakres === "gmina" ? "<b>" + esc(p.m) + "</b>" : "") + "</p>" +
        '<p class="nj-oc">' + (p.s ? '<span class="ocw"><span class="' + ocKl(p.s) + '"><b>' + ocena(p.s) + '</b><span class="oc-z">/10</span></span>' +
          (p.s >= 90 ? '<span class="pasek-o" title="' + PASEK + '">z paskiem</span>' : "") + "</span> ocena wyników" : "bez oceny") + "</p></div>" +
        wyniki(p) +
        '<p class="rk-t"><span class="bd">' + (pub ? "publiczna" : "niepubliczna") + "</span>" + (p.k.has("malo") ? '<span class="bd bd-uw">mało zdających</span>' : "") + "</p>" +
        '<p class="nj-adr">' + esc(p.adres) + (p.dz ? ' <span class="rk-dz">' + esc(p.dz) + "</span>" : "") + "</p>" +
        '<p class="nj-akc"><button type="button" class="btn btn-j por-b por-b-d" data-por="' + p.id + '" data-por-w="' + p.w + '">Dodaj do porównania</button>' +
        '<a class="nj-wiecej" href="' + esc(p.href) + '">Zobacz szkołę</a></p>' +
        "</div></li>";
    }
    function kartaListy(p, top) {
      var pub = p.k.has("pub"), nr = top[p.id];
      return '<li class="nj-p"><p class="nj-pd"><b>' + (p.d != null ? ODL.km(p.d) : p.s ? ocena(p.s) : "–") + "</b>" + (nr ? '<span class="nj-pt">top ' + nr + "</span>" : "") + "</p>" +
        '<div class="nj-pb"><h3 class="rk-n"><a href="' + esc(p.href) + '">' + esc(p.nazwa) + "</a></h3>" +
        '<p class="rk-t"><span class="bd">' + (pub ? "publiczna" : "niepubliczna") + "</span>" +
        (p.s ? '<span class="bd bd-oc">ocena ' + ocena(p.s) + "</span>" : '<span class="bd">bez oceny</span>') +
        (p.k.has("malo") ? '<span class="bd bd-uw">mało zdających</span>' : "") + "</p>" +
        '<p class="rk-a">' + esc(p.adres) + (p.dz ? ' <span class="rk-dz">' + esc(p.dz) + "</span>" : "") + "</p>" + wyniki(p) +
        '<p class="nj-akc2">' + (p.tel ? '<a href="tel:+48' + String(p.tel).replace(/\D/g, "") + '">' + ik("tel") + esc(p.tel) + "</a>" : "") +
        '<a href="' + esc(p.href) + '">szczegóły</a><button type="button" class="por-b" data-por="' + p.id + '" data-por-w="' + p.w + '"></button></p>' +
        "</div></li>";
    }
    function rysuj(nowy) {
      if (S.cale) S.wPromieniu = filtrDz(S.kand);
      var R = S.R, lst = S.wPromieniu, t5 = top5(lst), top = {}, C = S.cale;
      t5.forEach(function (p, i) { top[p.id] = i + 1; });
      S.top = top;
      wyn.hidden = false;
      wyn.classList.remove("nj-stare");
      // podsumowanie
      var ctx = S.ctx, jedn = S.jedn;
      if (TRYB_WSP && lst.length) {   // ze współrzędnymi: gminy i dzielnice szkół w promieniu, od najliczniejszej
        var licz = {}, byl = {};
        jedn = [];
        lst.forEach(function (p) {
          var dz = ctx.dzMiasta[p.t7] ? p.dz || null : null, k = p.t7 + "|" + (dz || "");
          licz[k] = (licz[k] || 0) + 1;
          if (!byl[k]) { byl[k] = 1; jedn.push({ t7: p.t7, dz: dz, k: k }); }
        });
        jedn.sort(function (a, b) { return licz[b.k] - licz[a.k]; });
      }
      var jn = jedn.map(function (j) { return nazwaJedn(j, ctx); });
      var dokl = C ? "" : { ulica: " (znaleźliśmy ulicę bez numeru, liczymy od jej środka)", miejscowosc: " (znaleźliśmy tylko miejscowość, liczymy od jej środka)" }[S.P.dokl] || "";
      var zapyt = (GEO.licznik.uug - S.start.uug) + (GEO.licznik.uldk - S.start.uldk);
      $("[data-nj-od]").textContent = S.P.opis + dokl;
      $("[data-nj-r-txt]").textContent = km(R);
      $("[data-nj-gdzie]").textContent = jn.length > 6 ? jn.slice(0, 6).join(", ") + " i " + (jn.length - 6) + " " + odmiana(jn.length - 6, "inna", "inne", "innych") : jn.join(", ");
      $("[data-nj-wyn-pref]").hidden = !!C;
      var dzW = C ? Object.keys(C.dzF).sort(function (a, b) { return a.localeCompare(b, "pl"); }) : [];
      $("[data-nj-ile]").textContent = C ? "Wszystkie szkoły: " + C.nazwa + (dzW.length ? " – " + (dzW.length <= 3 ? dzW.join(", ") : "wybrane dzielnice") : "") + " (" + liczba(lst.length) + ")"
        : lst.length ? plac(lst.length) + " w promieniu " + km(R) : "brak szkół w promieniu " + km(R);
      root.querySelectorAll("[data-nj-r-row]").forEach(function (x) { x.hidden = !!C; });
      $("[data-nj-r-set]").hidden = !!C;
      $("[data-nj-leg-adr]").hidden = !!C;
      $("[data-nj-leg-tip]").textContent = C ? "Położenie według adresu z rejestru RSPO." : "Odległość w linii prostej, nie trasa.";
      var caleBox = $("[data-nj-cale]");
      caleBox.hidden = !C;
      if (C) {
        $("[data-nj-od]").textContent = C.zakres === "miasto" ? C.nazwa + " (cała miejscowość)" : S.P.opis + " – " + C.nazwa;
        $("[data-nj-gdzie]").innerHTML = '<a href="' + esc(C.href) + '">Ranking szkół – ' + esc(C.nazwa.replace(/^gmina /, "gmina ")) + "</a>" +
          (C.zakres === "miasto" && C.nGminy > S.kand.length ? ' (w całej gminie: ' + plac(C.nGminy) + ")" : "");
        caleBox.innerHTML = "<p>Adres to sama miejscowość, więc pokazujemy wszystkie " + (C.zakres === "miasto" ? "jej" : "jej gminy") + " szkoły, bez promienia. " +
          '<button type="button" class="lnk" data-nj-zawez>Zawęź do okolicy adresu – wpisz ulicę i numer domu</button></p>';
      }
      rysujDzielnice();
      rysujInne();
      $("[data-nj-zapyt]").textContent = "Zapytania do usług GUGiK w tym wyszukiwaniu: " + zapyt + "." +
        (TRYB_WSP ? " Położenie z naszych danych: " + plac(S.zDanych || 0) + "." : "") +
        (S.zPam ? " Z pamięci przeglądarki: " + plac(S.zPam) + "." : "");
      rysujDodaj();
      // niepełne wyniki
      var niepel = $("[data-nj-niepel]"), h = "";
      if (S.zostalo) h += "<p><b>Sprawdziliśmy położenie części szkół z okolicy.</b> Zostało jeszcze " + plac(S.zostalo) +
        " do sprawdzenia (najpierw sprawdzamy te z gminy albo dzielnicy adresu). Wyniki mogą się zmienić.</p>" +
        '<p><button type="button" class="btn" data-nj-dalej>Sprawdź kolejne ' + Math.min(S.zostalo, MAKS_ADRESOW) + "</button></p>";
      // szkoły, których położenia usługa nie podała (brak adresu albo brak odpowiedzi): bez komunikatu o błędzie,
      // tylko szara notka z listą pod wynikami (rysujBrak); następne wyszukiwanie zapyta o nie ponownie
      niepel.innerHTML = h;
      niepel.hidden = !h;
      // top 5
      var topBox = $("[data-nj-top]"), topH = $("[data-nj-top-h]");
      topH.textContent = C ? (t5.length >= 5 ? "Top 5" : "Najlepsze") + ": " + C.nazwa + (dzW.length ? " – " + (dzW.length <= 3 ? dzW.join(", ") : "wybrane dzielnice") : "")
        : !lst.length ? "Spróbuj większego promienia" : (t5.length >= 5 ? "Top 5" : "Najlepsze") + " w promieniu " + km(R);
      if (t5.length) topBox.innerHTML = '<ol class="nj-top">' + t5.map(kartaTop).join("") + "</ol>";
      else if (lst.length) topBox.innerHTML = '<p class="note">Szkoły w promieniu nie mają oceny: brak wyników egzaminu, za mało zdających albo szkoły specjalne. Zobacz listę niżej.</p>';
      else topBox.innerHTML = C ? '<p class="note">Brak szkół w wybranych dzielnicach.</p>' : pustyPromien();
      $("[data-nj-top-s]").classList.toggle("nj-pusto", !lst.length);
      // mapa
      var pk = lst.filter(function (p) { return p.lat != null; }).map(function (p) {
        return { lat: p.lat, lon: p.lon, nazwa: p.nazwa, href: p.href, pub: p.k.has("pub"), nr: top[p.id] || 0,
          opis: [p.d != null ? ODL.km(p.d) : (p.dz || ""), p.k.has("pub") ? "publiczna" : "niepubliczna", p.s ? "ocena " + ocena(p.s) + "/10" : ""].filter(Boolean).join(" · ") };
      });
      var mapBox = $("[data-nj-mapa]");
      $(".nj-mapa-s").hidden = !!(C && !pk.length);   // całe miasto bez żadnego punktu: lista bez mapy
      if (self.SW_MAPA && !(C && !pk.length)) {
        if (!S.mapa) S.mapa = self.SW_MAPA.utworz(mapBox, { kafle: mapBox.getAttribute("data-kafle"), opis: "Mapa: szkoły w okolicy" });
        if (C) S.mapa.pokaz({ punkty: pk });   // bez promienia: widok obejmuje wszystkie szkoły
        else S.mapa.pokaz({ srodek: [S.P.lat, S.P.lon], promien: R, adres: S.P.opis, punkty: pk });
      }
      rysujListe();
      rysujBrak();
      if (nowy) {
        wyn.classList.remove("nj-wejscie");
        void wyn.offsetWidth;
        wyn.classList.add("nj-wejscie");
        var h2 = $("[data-nj-wyn-h]");
        if (h2 && h2.getBoundingClientRect().top > window.innerHeight * 0.6) {
          h2.scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
        }
        if (h2) h2.focus({ preventScroll: true });
      }
      if (window.SW_POR) window.SW_POR.odswiez();
    }
    function pustyPromien() {
      var R = S.R, wieksze = PROMIENIE.filter(function (r) { return r > R; });
      var naj = S.ok.slice().sort(function (a, b) { return a.d - b.d; })[0];
      var h = "<div class=\"uwaga nj-brak-p\"><p><b>W promieniu " + km(R) + " nie znaleźliśmy szkoły z ustalonym położeniem.</b>";
      if (naj) h += " Najbliższe, które sprawdziliśmy: <a href=\"" + esc(naj.href) + "\">" + esc(naj.nazwa) + "</a>, " + ODL.km(naj.d) + " od adresu.";
      h += "</p>";
      if (wieksze.length) {
        var cel = wieksze.filter(function (r) { return !naj || r >= naj.d; })[0] || wieksze[wieksze.length - 1];
        h += '<p><button type="button" class="btn" data-nj-promien="' + cel + '">Szukaj w promieniu ' + km(cel) + "</button></p>";
      }
      return h + "</div>";
    }
    function rysujListe() {
      var lst = sortuj(filtruj(S.wPromieniu, S.f), S.f.sort), box = $("[data-nj-lista]");
      var n = lst.length, wszystkie = S.wPromieniu.length;
      $("[data-nj-lista-h]").textContent = S.cale ? "Wszystkie szkoły: " + S.cale.nazwa : "Wszystkie w promieniu " + km(S.R);
      $("[data-nj-lista-s]").hidden = !wszystkie;
      $("[data-nj-licz]").textContent = n === wszystkie ? plac(n) + (S.cale ? "" : ", odległość w linii prostej") : plac(n) + " z " + liczba(wszystkie) + " po filtrach";
      box.innerHTML = n ? '<ol class="nj-lista">' + lst.slice(0, S.pokaz).map(function (p) { return kartaListy(p, S.top); }).join("") + "</ol>"
        : '<p class="note">Żadna szkoła w promieniu nie spełnia wybranych warunków. <button type="button" class="lnk" data-nj-wyczysc>Wyczyść filtry</button></p>';
      var w = $("[data-nj-wiecej]");
      w.hidden = n <= S.pokaz;
      w.querySelector("button").textContent = "Pokaż kolejne " + Math.min(POKAZ, n - S.pokaz);
      if (window.SW_POR) window.SW_POR.odswiez();
    }
    function rysujBrak() {
      var box = $("[data-nj-brak]"), l = S.brak.concat(S.niesprawdzone || []);
      box.hidden = !l.length;
      if (!l.length) { box.open = false; return; }
      $("[data-nj-brak-l]").innerHTML = l.sort(function (a, b) { return a.nazwa.localeCompare(b.nazwa, "pl"); }).map(function (p) {
        return '<li><a href="' + esc(p.href) + '">' + esc(p.nazwa) + "</a> <span>" + esc(p.adres) + "</span></li>";
      }).join("");
      $("[data-nj-brak-n]").textContent = plac(l.length) + " z okolicy bez dokładnego położenia";
    }
    function rysujInne() {
      var box = $("[data-nj-inne]"), M = S.miejsca;
      if (!M) { box.hidden = true; box.innerHTML = ""; return; }
      var w = M.opcje[M.wyb].w;
      box.innerHTML = '<details class="nj-inne-d"><summary>Chodziło o inną miejscowość ' + esc(w.miasto) + "?</summary><ul class=\"nj-inne-l\">" +
        M.opcje.map(function (o, i) {
          return i === M.wyb ? "" : '<li><button type="button" class="lnk" data-nj-inna="' + i + '">' + esc(o.opis) + "</button></li>";
        }).join("") + "</ul></details>";
      box.hidden = false;
    }
    function rysujDodaj() {
      var box = $("[data-nj-dodaj]"), ctx = S.ctx, jest = {}, prop = [];
      if (TRYB_WSP) { box.hidden = true; box.innerHTML = ""; return; }   // ze współrzędnymi bierzemy wszystko w promieniu
      S.jedn.forEach(function (j) { jest[kluczJedn(j)] = 1; });
      S.jedn.forEach(function (j) {
        if (j.dz && SASIEDZI[j.t7] && SASIEDZI[j.t7][j.dz]) {
          SASIEDZI[j.t7][j.dz].forEach(function (d) {
            var x = { t7: j.t7, dz: d };
            if (!jest[kluczJedn(x)] && (ctx.dzMiasta[j.t7] || []).indexOf(d) >= 0) { jest[kluczJedn(x)] = 1; prop.push(x); }
          });
        } else if (!j.dz) {
          Object.keys(ctx.gminy).forEach(function (t) {
            if (t.slice(0, 4) === j.t7.slice(0, 4) && !jest[t] && !ctx.dzMiasta[t]) { jest[t] = 1; prop.push({ t7: t, dz: null }); }
          });
        }
      });
      prop = prop.slice(0, 8);
      // okolica sięga do miasta z dzielnicami, a usługa nie podała dzielnicy: odwiedzający wybiera ją z listy
      var miasta = (S.miastaBezDz || []).filter(function (t) { return ctx.dzMiasta[t] && !S.jedn.some(function (j) { return j.t7 === t; }); });
      var h = prop.length ? '<details class="nj-dod-d"><summary>Mieszkasz blisko granicy? Dodaj ' + (prop[0].dz ? "dzielnicę" : "gminę") + " obok</summary><ul>" +
        prop.map(function (j, i) {
          return '<li><button type="button" class="nj-chip" data-nj-dodaj-i="' + i + '">+ ' + esc(nazwaJedn(j, ctx)) + "</button></li>";
        }).join("") + "</ul></details>" : "";
      miasta.forEach(function (t) {
        h += '<label class="nj-dz-dodaj">Okolica sięga do miasta ' + esc(ctx.gminy[t]) + '. Dodaj dzielnicę <select data-nj-dz-dodaj="' + t + '"><option value="">wybierz</option>' +
          ctx.dzMiasta[t].map(function (d) { return '<option value="' + esc(d) + '">' + esc(d) + "</option>"; }).join("") + "</select></label>";
      });
      box.hidden = !h;
      box.innerHTML = h;
      function dodaj(j) {
        j.traf = 0;
        S.dodane.push(j);
        S.jedn.push(j);
        var gen = nowe();
        Promise.all(Object.keys(S.woj).map(function (w) { return woj(w).catch(function () { return null; }); })).then(function (dane) {
          if (gen !== S.gen) return;
          return zbierz(dane.filter(Boolean), S.ctx, gen);
        });
      }
      box.querySelectorAll("[data-nj-dodaj-i]").forEach(function (b) {
        b.addEventListener("click", function () { dodaj(prop[+b.getAttribute("data-nj-dodaj-i")]); });
      });
      box.querySelectorAll("[data-nj-dz-dodaj]").forEach(function (sel) {
        sel.addEventListener("change", function () { if (sel.value) dodaj({ t7: sel.getAttribute("data-nj-dz-dodaj"), dz: sel.value }); });
      });
    }

    // ------------------------------------------------------------ zdarzenia
    form.addEventListener("submit", function (e) { e.preventDefault(); szukajAdresu(wej.value); });
    bGps.hidden = !navigator.geolocation;
    bGps.addEventListener("click", lokalizacja);
    root.addEventListener("click", function (e) {
      var t = e.target.closest && e.target.closest("button");
      if (!t) return;
      if (t.hasAttribute("data-nj-gps2")) lokalizacja();
      else if (t.hasAttribute("data-nj-promien")) ustawPromien(+t.getAttribute("data-nj-promien"));
      else if (t.hasAttribute("data-nj-dalej")) { var g = nowe(); ustal(g); }
      else if (t.hasAttribute("data-nj-inna") && S.miejsca) {
        var mi = +t.getAttribute("data-nj-inna"), g3 = nowe(true);
        S.miejsca.wyb = mi;
        wej.value = S.miejsca.opcje[mi].w.miasto;
        ustawPunkt(punktZAdresu(S.miejsca.opcje[mi].w), g3);
      }
      else if (t.hasAttribute("data-nj-wyczysc")) { S.f = { sort: S.f.sort, pub: "", oc: 0 }; ustawFiltry(); rysujListe(); }
      else if (t.closest("[data-nj-wiecej]")) { S.pokaz += POKAZ; rysujListe(); }
      else if (t.hasAttribute("data-nj-link")) kopiujLink();
      else if (t.hasAttribute("data-nj-dz-f") && S.cale) {
        var x = t.getAttribute("data-nj-dz-f");
        if (!x) S.cale.dzF = {};
        else if (S.cale.dzF[x]) delete S.cale.dzF[x];
        else S.cale.dzF[x] = 1;
        S.pokaz = POKAZ;
        rysuj(false);
      }
      else if (t.hasAttribute("data-nj-zawez")) { wej.focus(); wej.select(); }
    });
    root.querySelectorAll("input[name=nj-r]").forEach(function (r) {
      r.addEventListener("change", function () { if (r.checked) ustawPromien(+r.value); });
    });
    function ustawPromien(R) {
      S.R = R;
      root.querySelectorAll("input[name=nj-r]").forEach(function (r) { r.checked = +r.value === R; });
      S.pokaz = POKAZ;
      if (S.P && !S.cale) { var g = nowe(); szukajWokol(g); }
    }
    var fSort = $("[data-nj-sort]"), fPub = $("[data-nj-pub]"), fOc = $("[data-nj-oc]");
    function ustawFiltry() {
      var opcje = S.cale ? [["ocena", "najwyższa ocena"], ["nazwa", "nazwa"]].concat(S.cale.dz ? [["dz", "dzielnica"]] : [])
        : [["odl", "najbliżej"], ["ocena", "najwyższa ocena"]];
      if (!opcje.some(function (o) { return o[0] === S.f.sort; })) S.f.sort = opcje[0][0];
      fSort.innerHTML = opcje.map(function (o) { return '<option value="' + o[0] + '">' + o[1] + "</option>"; }).join("");
      fSort.value = S.f.sort; fPub.value = S.f.pub; fOc.value = String(S.f.oc);
    }
    [fSort, fPub, fOc].forEach(function (x) {
      x.addEventListener("change", function () {
        S.f = { sort: fSort.value, pub: fPub.value, oc: +fOc.value || 0 };
        S.pokaz = POKAZ;
        rysujListe();
      });
    });
    // link do wyników: tylko zaokrąglone współrzędne (ok. 100 m) i promień, nigdy tekst adresu
    function kopiujLink() {
      var u = location.origin + location.pathname + (S.cale ? "#g=" + S.cale.t7 : "#p=" + S.P.lat.toFixed(3) + "," + S.P.lon.toFixed(3) + "&r=" + S.R);
      var pole = $("[data-nj-link-pole]"), info = $("[data-nj-link-info]");
      pole.value = u;
      pole.hidden = false;
      function gotowe(ok) { info.textContent = ok ? "Skopiowano link. Ma tylko przybliżone położenie (ok. 100 m) i promień, bez adresu." : "Skopiuj link z pola powyżej. Ma tylko przybliżone położenie (ok. 100 m) i promień, bez adresu."; }
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(u).then(function () { gotowe(true); }, function () { pole.select(); gotowe(false); });
      else { pole.select(); gotowe(false); }
    }
    function zFragmentu() {
      var mg = /^#g=(\d{7})$/.exec(location.hash);
      if (mg) {   // cała gmina albo miasto z linku (bez adresu)
        var gg = nowe();
        S.P = { lat: 0, lon: 0, opis: "", dokl: "miejscowosc", teryt: "", kod: "" };
        S.cale = null;
        caleMiasto(gg, mg[1]);
        return true;
      }
      var m = /^#p=(-?\d{1,2}\.\d{1,6}),(-?\d{1,3}\.\d{1,6})(?:&r=(\d{1,2}))?$/.exec(location.hash);
      if (!m) return false;
      var lat = +m[1], lon = +m[2], R = +m[3];
      if (!ODL.wPolsce(lat, lon)) return false;
      if (PROMIENIE.indexOf(R) >= 0) ustawPromien(R);
      var g = nowe();
      ustawPunkt(punktZWsp(lat, lon, "punkt z udostępnionego linku (dokładność ok. 100 m)", "link"), g);
      return true;
    }
    window.addEventListener("hashchange", zFragmentu);
    // start ze strony głównej albo innej strony (najblizej-pole.js): adres w sessionStorage, nie w adresie strony
    var st = null;
    try { st = JSON.parse(sessionStorage.getItem("sw-najb") || "null"); sessionStorage.removeItem("sw-najb"); } catch (e) { st = null; }
    if (!zFragmentu() && st) {
      if (PROMIENIE.indexOf(st.r) >= 0) ustawPromien(st.r);
      if (st.q) { wej.value = st.q; szukajAdresu(st.q); }
      else if (typeof st.lat === "number" && typeof st.lon === "number" && ODL.wPolsce(st.lat, st.lon)) {
        ustawPunkt(punktZWsp(st.lat, st.lon, "Twoja lokalizacja" + (st.dok || ""), "gps"), nowe());
      }
    }
  }

  return API;
});
