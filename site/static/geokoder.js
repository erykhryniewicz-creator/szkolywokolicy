/* Geokoder GUGiK dla „Szukaj najbliżej”. Działa w przeglądarce odwiedzającego (window.SW_GEO) i w Node (testy).
   Usługi (wzór: czydzialkabudowlana.pl, static/sprawdz.js):
   - UUG, usługa adresowa GUGiK: https://services.gugik.gov.pl/uug/?request=GetAddress&address=Miejscowość, ulica numer
     Odpowiedź JSON: {"results": {"1": {city, street, number, code, teryt (6 cyfr gminy), simc, commune, county, voivodeship,
     x, y, geometry_wkt}}}. Współrzędne w EPSG:2180. Sama nazwa miejscowości („warszawa”) daje wszystkie miejscowości o tej nazwie.
     Bierzemy geometry_wkt = POINT(wschód północ), a x/y tylko jako zapas (tak jak ilekredytu.pl).
   - ULDK: https://uldk.gugik.gov.pl/?request=GetCommuneByXY&xy=wschód,północ&result=teryt -> „0\n141804_4”: gmina w punkcie
     (odwrotne geokodowanie do kodu TERYT).
   Do GUGiK trafia tylko to, co trzeba: tekst adresu wpisanego przez odwiedzającego (jedno zapytanie UUG), adresy szkół
   z rejestru i współrzędne punktów w okolicy. Nic nie trafia na nasz serwer.
   Wyniki geokodowania szkół (dane publiczne) zapisujemy w localStorage („sw-geo”), zawsze w try/catch. */
(function (root, fabryka) {
  "use strict";
  var odl = (typeof module === "object" && module.exports) ? require("./odleglosc.js") : root.SW_ODL;
  var api = fabryka(odl);
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.SW_GEO = api;
})(typeof self !== "undefined" ? self : this, function (ODL) {
  "use strict";
  var USLUGI = { uug: "https://services.gugik.gov.pl/uug/", uldk: "https://uldk.gugik.gov.pl/" };
  var licznik = { uug: 0, uldk: 0 };

  function qs(o) { return Object.keys(o).map(function (k) { return k + "=" + encodeURIComponent(o[k]); }).join("&"); }
  function fold(s) {
    return String(s || "").toLowerCase().replace(/ł/g, "l").normalize("NFD").replace(/[̀-ͯ]/g, "")
      .replace(/[^a-z0-9]+/g, " ").trim();
  }
  function blad(kod, msg) { var e = new Error(msg || kod); e.kod = kod; return e; }

  // fetch z limitem czasu; błędy: „limit” (429/503), „http”, „czas”, „siec”
  function pobierz(url, ms, rodzaj) {
    licznik[rodzaj] = (licznik[rodzaj] || 0) + 1;
    var ctl = typeof AbortController === "function" ? new AbortController() : null;
    var t = setTimeout(function () { if (ctl) ctl.abort(); }, ms || 15000);
    return fetch(url, ctl ? { signal: ctl.signal, credentials: "omit" } : { credentials: "omit" }).then(function (r) {
      if (r.status === 429 || r.status === 503) throw blad("limit", "HTTP " + r.status);
      if (!r.ok) throw blad("http", "HTTP " + r.status);
      return r.text();
    }).then(function (txt) { clearTimeout(t); return txt; }, function (e) {
      clearTimeout(t);
      if (e && e.kod) throw e;
      throw blad(e && e.name === "AbortError" ? "czas" : "siec", String((e && e.message) || e));
    });
  }

  // ---------------------------------------------------------------- adres odwiedzającego
  // usługa oczekuje „Miejscowość, ulica numer”, więc próbujemy kilku wariantów (jak addrCandidates w czydzialkabudowlana.pl)
  function kandydaciAdresu(q) {
    var s = String(q || "").replace(/\b\d{2}-\d{3}\b/g, " ").replace(/\s+/g, " ").replace(/\s*,\s*/g, ", ")
      .replace(/^,\s*|,\s*$/g, "").trim();
    if (!s) return [];
    var c = [s];
    if (s.indexOf(",") >= 0) {
      var parts = s.split(",").map(function (x) { return x.trim(); }).filter(Boolean);
      if (parts.length >= 2) {
        c.push(parts[parts.length - 1] + ", " + parts.slice(0, -1).join(" "));
        c.push(parts[0] + ", " + parts.slice(1).join(" "));
      }
    } else {
      var m = s.match(/^(.*\d\S*)\s+([^\d,]+)$/);
      if (m) c.push(m[2] + ", " + m[1]);
      var m2 = s.match(/^([^\d,]+?)\s+([^\d,]+\s+\d\S*)$/);
      if (m2) c.push(m2[1] + ", " + m2[2]);
    }
    c = c.map(function (x) { return x.replace(/(^|,\s*)(ul\.?|ulica)\s+/gi, "$1").trim(); });
    return c.filter(function (x, i) { return x && c.indexOf(x) === i; }).slice(0, 4);
  }
  function kodZTekstu(q) { var m = /\b(\d{2}-\d{3})\b/.exec(String(q || "")); return m ? m[1] : ""; }

  // ---------------------------------------------------------------- odpowiedzi usług
  function punkt(a, b) {
    if (!isFinite(a) || !isFinite(b)) return null;
    var ll = ODL.doWgs84(a, b);
    if (ODL.wPolsce(ll[0], ll[1])) return { E: a, N: b, lat: ll[0], lon: ll[1] };
    var ll2 = ODL.doWgs84(b, a);  // zamienione osie
    if (ODL.wPolsce(ll2[0], ll2[1])) return { E: b, N: a, lat: ll2[0], lon: ll2[1] };
    return null;
  }
  function wynikUug(r) {
    if (!r || typeof r !== "object") return null;
    var m = String(r.geometry_wkt || "").match(/POINT\s*\(\s*(-?[\d.]+)\s+(-?[\d.]+)\s*\)/i);
    var p = m ? punkt(parseFloat(m[1]), parseFloat(m[2])) : punkt(parseFloat(r.x), parseFloat(r.y));
    if (!p) return null;
    p.miasto = String(r.city || "");
    p.czesc = String(r.citypart || "");
    p.ulica = String(r.street || "");
    p.nr = String(r.number || "");
    p.kod = String(r.code || "");
    p.teryt = String(r.teryt || "").replace(/\D/g, "");
    // przy kilku miejscowościach o tej samej nazwie: opis przycisku (gmina, powiat, województwo) i rozróżnienie wsi
    p.simc = String(r.simc || "");
    p.gmina = String(r.commune || "");
    p.powiat = String(r.county || "");
    p.woj = String(r.voivodeship || "");
    return p;
  }
  function parsujUug(txt) {
    var j;
    try { j = JSON.parse(txt); } catch (e) { return null; }
    var res = j && j.results ? (Array.isArray(j.results) ? j.results : Object.keys(j.results).map(function (k) { return j.results[k]; })) : [];
    var out = [];
    res.forEach(function (r) {
      var p = wynikUug(r);
      if (p && !out.some(function (q) { return Math.abs(q.E - p.E) < 1 && Math.abs(q.N - p.N) < 1; })) out.push(p);
    });
    return out;
  }
  function parsujUldk(txt) {
    var lines = String(txt || "").trim().split(/\r?\n/);
    if (!lines.length || /^-1/.test(lines[0])) return null;
    var reszta = /^\d+\s*$/.test(lines[0]) && lines.length > 1 ? lines.slice(1).join("\n") : lines.join("\n");
    var m = /(\d{6})_(\d)/.exec(reszta) || /\b(\d{6})(\d)\b/.exec(reszta);
    return m ? m[1] + m[2] : null;
  }

  // numer budynku bez lokalu: „12/5” -> „12”, „14 a” -> „14A”
  function numerBudynku(nr) {
    return String(nr || "").trim().split(/\s*(?:\/|\\|\bm\.|\blok\.?)\s*/i)[0].replace(/\s+/g, "").toUpperCase();
  }
  function bezPrzedrostka(ul, wszystkie) {
    var re = wszystkie ? /^\s*(ul\.?|ulica|al\.?|aleja|aleje|pl\.?|plac|os\.?|osiedle|skwer|rondo)\s+/i : /^\s*(ul\.?|ulica)\s+/i;
    return String(ul || "").replace(re, "").trim();
  }
  // zapytania dla szkoły z rejestru: najwyżej 2
  function kandydaciPlacowki(p) {
    var nr = numerBudynku(p.nr), m = String(p.m || "").trim(), c = [];
    if (!m || !nr) return [];
    if (p.ul) {
      var u1 = bezPrzedrostka(p.ul), u2 = bezPrzedrostka(p.ul, true);
      c.push(m + ", " + u1 + " " + nr);
      if (u2 !== u1) c.push(m + ", " + u2 + " " + nr);
      else if (/[A-Z]$/.test(nr) && /^\d/.test(nr)) c.push(m + ", " + u1 + " " + nr.replace(/[A-Z]+$/, ""));
    } else {
      c.push(m + " " + nr);
      c.push(m + ", " + nr);
    }
    return c.map(function (x) { return x.replace(/\s+/g, " "); }).filter(function (x, i, a) { return a.indexOf(x) === i; }).slice(0, 2);
  }
  function kluczPlacowki(p) { return [fold(p.m), fold(bezPrzedrostka(p.ul, true)), numerBudynku(p.nr)].join("|"); }

  // Wynik dokładnie dla adresu szkoły: ten sam numer budynku i ta sama miejscowość, przy kilku – ten sam kod pocztowy.
  // Środek ulicy albo miejscowości nie wystarcza (wtedy „nie udało się ustalić położenia”).
  function wybierzWynik(lista, p) {
    var nr = numerBudynku(p.nr), m = fold(p.m), kod = p.kod || "";
    var nrBez = nr.replace(/^(\d+)[A-Z]+$/, "$1");  // „14A” nie ma w usłudze, jest „14”: ten sam budynek albo tuż obok
    var ok = (lista || []).filter(function (w) {
      var wn = numerBudynku(w.nr);
      if (!w.nr || (wn !== nr && wn !== nrBez)) return false;
      return !w.miasto || fold(w.miasto) === m || fold(w.miasto).indexOf(m) === 0 || m.indexOf(fold(w.miasto)) === 0;
    });
    if (ok.length > 1 && kod) {
      var zk = ok.filter(function (w) { return w.kod === kod; });
      if (zk.length) ok = zk;
    }
    if (!ok.length) return null;
    // kilka różnych punktów dalej niż 300 m od siebie: nie zgadujemy
    var a = ok[0];
    if (ok.some(function (w) { return ODL.odleglosc(a.lat, a.lon, w.lat, w.lon) > 0.3; })) return null;
    return a;
  }

  // ---------------------------------------------------------------- zapytania
  function uug(adres) {
    return pobierz(USLUGI.uug + "?" + qs({ request: "GetAddress", address: adres }), 15000, "uug").then(function (t) {
      var w = parsujUug(t);
      if (w === null) throw blad("format");
      return w;
    });
  }
  // adres wpisany przez odwiedzającego -> lista trafień (pusta: nie znaleziono); błąd tylko, gdy usługa nie odpowiada
  function szukajAdresu(q) {
    var c = kandydaciAdresu(q), bledy = 0, ostatni = null;
    function proba(i) {
      if (i >= c.length) {
        if (bledy === c.length && c.length) throw ostatni || blad("uug");
        return [];
      }
      return uug(c[i]).then(function (w) { return w.length ? w : proba(i + 1); },
        function (e) { bledy++; ostatni = e; return proba(i + 1); });
    }
    return Promise.resolve().then(function () { return proba(0); });
  }
  function czekaj(ms) { return new Promise(function (ok) { setTimeout(ok, ms); }); }
  // szkoła -> {lat, lon} albo {brak: true, pewny} (nie znaleziono co do adresu; „pewny”, gdy usługa odpowiedziała
  // poprawnym JSON-em – tylko taki wynik zapisujemy w pamięci). Błąd usługi po ponownej próbie -> wyjątek.
  function geokodujPlacowke(p) {
    var c = kandydaciPlacowki(p), pewny = true;
    function format(e) { if (e.kod === "format") { pewny = false; return []; } throw e; }
    function zapytaj(adres) {
      return uug(adres).catch(function (e) {
        if (e.kod === "format") return format(e);
        return czekaj(e.kod === "limit" ? 2500 : 1200).then(function () { return uug(adres); }).catch(format);
      });
    }
    function proba(i) {
      if (i >= c.length) return { brak: true, pewny: pewny };
      return zapytaj(c[i]).then(function (w) {
        var hit = wybierzWynik(w, p);
        return hit ? { lat: hit.lat, lon: hit.lon } : proba(i + 1);
      });
    }
    return Promise.resolve().then(function () { return proba(0); });
  }
  function jednostka(E, N) {
    return pobierz(USLUGI.uldk + "?" + qs({ request: "GetCommuneByXY", xy: E.toFixed(1) + "," + N.toFixed(1), result: "teryt" }),
      12000, "uldk").then(parsujUldk);
  }

  // ---------------------------------------------------------------- pamięć w przeglądarce
  function Pamiec(klucz, wersja, maks) {
    var dane = {}, timer = null;
    try {
      var v = JSON.parse(localStorage.getItem(klucz) || "null");
      if (v && v.w === wersja && v.a && typeof v.a === "object") dane = v.a;
    } catch (e) { /* brak dostępu do localStorage */ }
    function zapisz() {
      try {
        var k = Object.keys(dane);
        if (k.length > maks) k.slice(0, k.length - maks).forEach(function (x) { delete dane[x]; });
        localStorage.setItem(klucz, JSON.stringify({ w: wersja, a: dane }));
      } catch (e) { /* pełna pamięć albo tryb prywatny: działa bez zapisu */ }
    }
    return {
      ma: function (k) { return Object.prototype.hasOwnProperty.call(dane, k); },
      daj: function (k) { return dane[k]; },
      ustaw: function (k, v) { delete dane[k]; dane[k] = v; clearTimeout(timer); timer = setTimeout(zapisz, 500); },
      zapisz: zapisz,
      rozmiar: function () { return Object.keys(dane).length; }
    };
  }

  // kolejka z ograniczeniem równoległości; ster.stop = true przerywa (nowe wyszukiwanie);
  // po `maksBledow` błędach usługi z rzędu kolejka staje (np. limit zapytań GUGiK)
  function kolejka(zadania, rownolegle, naPostep, ster, maksBledow) {
    ster = ster || {};
    maksBledow = maksBledow || 6;
    return new Promise(function (gotowe) {
      var i = 0, aktywne = 0, zrobione = 0, zRzedu = 0, wyniki = new Array(zadania.length);
      function dalej() {
        if (ster.stop || zRzedu >= maksBledow) ster.przerwane = ster.przerwane || zRzedu >= maksBledow;
        if (aktywne === 0 && (i >= zadania.length || ster.stop || zRzedu >= maksBledow)) { gotowe(wyniki); return; }
        while (!ster.stop && zRzedu < maksBledow && aktywne < rownolegle && i < zadania.length) start(i++);
      }
      function start(k) {
        aktywne++;
        Promise.resolve().then(zadania[k]).then(function (v) { wyniki[k] = { ok: true, v: v }; zRzedu = 0; },
          function (e) { wyniki[k] = { ok: false, e: e }; zRzedu++; })
          .then(function () {
            aktywne--; zrobione++;
            if (naPostep && !ster.stop) naPostep(zrobione, zadania.length);
            dalej();
          });
      }
      dalej();
    });
  }

  return {
    USLUGI: USLUGI, licznik: licznik, fold: fold, kandydaciAdresu: kandydaciAdresu, kodZTekstu: kodZTekstu,
    parsujUug: parsujUug, parsujUldk: parsujUldk, numerBudynku: numerBudynku, kandydaciPlacowki: kandydaciPlacowki,
    kluczPlacowki: kluczPlacowki, wybierzWynik: wybierzWynik, szukajAdresu: szukajAdresu, geokodujPlacowke: geokodujPlacowke,
    jednostka: jednostka, Pamiec: Pamiec, kolejka: kolejka, pobierz: pobierz
  };
});
