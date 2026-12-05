/* Porównywarka szkół (wzór: mapaprzedszkoli.pl, static/porownaj.js).
   - Przyciski [data-por] („+ Porównaj”, „Dodaj do porównania”) na stronach szkół, w rankingach i w „Szukaj najbliżej”.
   - Wybór (najwyżej 4 szkoły) w localStorage „sw-por”, zawsze w try/catch (tryb prywatny, blokada ciasteczek).
   - Pasek „Porównaj (n)” na dole ekranu.
   - Strona /porownaj/?id=a,b,c: stan w adresie; dane z plików województw /dane/woj/<w>.json, a województwo szkoły
     z małego indeksu /dane/porownaj.json (numery RSPO rosnąco, zapisane jako różnice). */
(function () {
  "use strict";
  var KLUCZ = "sw-por", MAX = 4;
  var strona = document.querySelector("[data-porownaj]");
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function czytaj() {
    try {
      var v = JSON.parse(localStorage.getItem(KLUCZ) || "[]");
      return Array.isArray(v) ? v.filter(function (x) { return x && /^\d+$/.test(x.id); }).slice(0, MAX) : [];
    } catch (e) { return []; }
  }
  function zapisz() { try { localStorage.setItem(KLUCZ, JSON.stringify(lista)); } catch (e) { /* bez zapisu */ } }
  var lista = czytaj();
  function ma(id) { return lista.some(function (x) { return x.id === id; }); }
  function adres(l) { return "/porownaj/?id=" + l.map(function (x) { return x.id; }).join(","); }

  // ------------------------------------------------------------ pasek na dole ekranu
  var pasek = null, info = null;
  function rysujPasek() {
    if (strona) return;
    if (!pasek) {
      pasek = document.createElement("div");
      pasek.className = "por-pasek";
      pasek.setAttribute("role", "region");
      pasek.setAttribute("aria-label", "Porównanie szkół");
      pasek.innerHTML = '<div class="wrap por-p-in"><span class="por-p-t" aria-live="polite"></span>' +
        '<a class="btn por-p-a" href="/porownaj/">Porównaj</a><button type="button" class="lnk por-p-x">Wyczyść</button></div>';
      document.body.appendChild(pasek);
      pasek.querySelector(".por-p-x").addEventListener("click", function () { lista = []; zapisz(); odswiez(); });
    }
    var n = lista.length;
    pasek.hidden = !n;
    document.body.classList.toggle("z-paskiem", n > 0);
    pasek.querySelector(".por-p-t").textContent = info || (n === 1 ? "Wybrana 1 szkoła. Dodaj drugą, żeby porównać." : "Wybrane: " + n + " z " + MAX);
    var a = pasek.querySelector(".por-p-a");
    a.textContent = "Porównaj (" + n + ")";
    a.href = adres(lista);
    a.classList.toggle("por-p-1", n < 2);
  }
  function odswiez() {
    document.querySelectorAll("[data-por]").forEach(function (b) {
      var on = ma(b.getAttribute("data-por")), duzy = b.classList.contains("por-b-d");
      b.setAttribute("aria-pressed", on ? "true" : "false");
      b.textContent = on ? (duzy ? "W porównaniu" : "Porównujesz") : (duzy ? "Dodaj do porównania" : "+ Porównaj");
      b.hidden = false;
    });
    rysujPasek();
  }
  function przelacz(id, w) {
    info = null;
    if (ma(id)) lista = lista.filter(function (x) { return x.id !== id; });
    else if (lista.length >= MAX) info = "Możesz porównać najwyżej 4 szkoły. Usuń którąś albo wyczyść wybór.";
    else lista.push({ id: id, w: w || "" });
    zapisz();
    odswiez();
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-por]");
    if (!b) return;
    e.preventDefault();
    przelacz(b.getAttribute("data-por"), b.getAttribute("data-por-w"));
  });
  window.SW_POR = { odswiez: odswiez };

  if (!strona) { odswiez(); return; }

  // ------------------------------------------------------------ strona /porownaj/
  var wynik = strona.querySelector("[data-por-wynik]"), pusto = strona.querySelector("[data-por-pusto]");
  var URL_W = strona.getAttribute("data-woj"), URL_IDX = strona.getAttribute("data-idx");
  var PRZ = ["język polski", "matematyka", "język angielski"];
  var STN = ["", "najniższy", "bardzo niski", "niski", "niżej średni", "średni", "wyżej średni", "wysoki", "bardzo wysoki", "najwyższy"];
  var cache = {}, indeks = null;
  function pobierz(u) { if (!cache[u]) cache[u] = fetch(u).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); return cache[u]; }
  function idZAdresu() {
    var m = /[?&]id=([\d,]+)/.exec(location.search);
    return m ? m[1].split(",").filter(function (x, i, a) { return x && a.indexOf(x) === i; }).slice(0, MAX) : null;
  }
  function wojDla(id) {
    var z = lista.filter(function (x) { return x.id === id && x.w; })[0];
    if (z) return Promise.resolve(z.w);
    return (indeks ? Promise.resolve(indeks) : pobierz(URL_IDX).then(function (d) {
      indeks = {};
      Object.keys(d).forEach(function (w) { var s = 0; d[w].forEach(function (x) { s += x; indeks[s] = w; }); });
      return indeks;
    })).then(function (ix) { return ix[id] || ""; });
  }
  function zaladuj() {
    var ids = idZAdresu();
    if (ids) {
      var stare = {};
      lista.forEach(function (x) { stare[x.id] = x.w; });
      lista = ids.map(function (id) { return { id: id, w: stare[id] || "" }; });
      zapisz();
    } else if (lista.length) {
      history.replaceState(null, "", adres(lista));
    }
    if (!lista.length) { pusto.hidden = false; wynik.innerHTML = ""; return; }
    pusto.hidden = true;
    wynik.innerHTML = '<p class="note">Wczytuję dane…</p>';
    Promise.all(lista.map(function (x) {
      return wojDla(x.id).then(function (w) {
        if (!w) return null;
        x.w = w;
        return pobierz(URL_W.replace("{w}", w)).then(function (d) {
          for (var i = 0; i < d.r.length; i++) if (String(d.r[i][0]) === x.id) return { r: d.r[i], g: d.g[d.r[i][4]], rok: d.rok, kraj: d.kraj };
          return null;
        });
      });
    })).then(function (rows) {
      zapisz();
      rysuj(rows);
    }).catch(function () { wynik.innerHTML = '<p class="uwaga">Nie udało się wczytać danych. Odśwież stronę.</p>'; });
  }
  function proc(x) { return x == null ? "–" : String(Math.round(x * 10) / 10).replace(".", ",") + "%"; }
  function brak(t) { return '<span class="por-n">' + (t || "brak danych") + "</span>"; }
  function rysuj(rows) {
    var ok = [], nie = [];
    rows.forEach(function (x, i) { if (x) ok.push(x); else nie.push(lista[i].id); });
    if (!ok.length) { wynik.innerHTML = '<p class="uwaga">Nie znaleźliśmy tych szkół w rejestrze. Mogły zostać zlikwidowane.</p>'; return; }
    var rok = ok[0].rok, kraj = ok[0].kraj[String(rok)] || [];
    var lata = Object.keys(ok[0].kraj).sort().reverse();
    var naj = Math.max.apply(null, ok.map(function (x) { return x.r[10] || 0; }));
    var kol = ok.map(function (x) {
      var r = x.r, k = new Set(r[2].split(" ")), s = r[10] || 0, w = (r[17] || {})[String(rok)];
      var c = {
        id: String(r[0]), naj: s && s === naj && ok.length > 1,
        glowa: '<a class="por-nazwa" href="' + esc(r[7]) + '">' + esc(r[1]) + '</a><span class="por-gdzie">' + esc(r[5]) + (r[8] ? ", " + esc(r[8]) : "") + "</span>" +
          '<button type="button" class="lnk por-usun" data-usun="' + r[0] + '">usuń</button>',
        ocena: s ? '<span class="ocw"><span class="oc g' + s + " oc-" + (s >= 70 ? "hi" : s >= 40 ? "mid" : "lo") + (s >= 90 ? " oc-pasek" : "") + '"><b>' +
          Math.floor(s / 10) + "," + (s % 10) + '</b><span class="oc-z">/10</span></span>' +
          (s >= 90 ? '<span class="pasek-o" title="Ocena 9,0 i wyżej – jak czerwony pasek na świadectwie">z paskiem</span>' : "") + "</span>" +
          (s === naj && ok.length > 1 ? '<span class="por-naj">najwyższa</span>' : "") : brak("bez oceny"),
        miejsce: r[18] ? r[18] + ". w gminie" + (r[11] ? ", " + r[11] + ". w Polsce" : "") : brak("–"),
        rodzaj: (k.has("pub") ? "publiczna" : "niepubliczna") + (r[19] ? ", organ: " + esc(r[19]) : "") + (k.has("spec") ? ", specjalna" : ""),
        uczniowie: r[3] ? String(r[3]) : brak(),
        adres: esc(r[6]),
        tel: r[9] ? '<a href="tel:+48' + r[9].replace(/\D/g, "") + '">' + esc(r[9]) + "</a>" : brak("brak w rejestrze")
      };
      PRZ.forEach(function (_, i) {
        var v = w && w[i];
        c["p" + i] = v ? '<b class="por-v">' + proc(v[1]) + "</b>" + (v[2] ? '<span class="st st' + v[2] + '" title="stanin ' + v[2] + ": " + STN[v[2]] + '">' + v[2] + "</span>" : "") +
          '<span class="por-zd">' + v[0] + " zd.</span>" : brak("brak wyniku");
      });
      c.zd = w && w[0] ? String(w[0][0]) + (k.has("malo") ? ' <span class="bd bd-uw">mało zdających</span>' : "") : brak("–");
      c.lata = lata.map(function (y) {
        var v = (r[17] || {})[y];
        return v ? "<span>" + y + ": " + v.map(function (z) { return z ? proc(z[1]) : "–"; }).join(" / ") + "</span>" : "";
      }).filter(Boolean).join("") || brak();
      return c;
    });
    var WIERSZE = [["ocena", "Ocena wyników"], ["miejsce", "Miejsce w rankingu"]];
    PRZ.forEach(function (p, i) { WIERSZE.push(["p" + i, p.charAt(0).toUpperCase() + p.slice(1) + " " + rok + (kraj[i] != null ? '<span class="por-kr">Polska ' + proc(kraj[i]) + "</span>" : "")]); });
    WIERSZE = WIERSZE.concat([["zd", "Zdających w " + rok], ["lata", "Polski / matematyka / angielski w latach"], ["rodzaj", "Rodzaj"],
      ["uczniowie", "Liczba uczniów"], ["adres", "Adres"], ["tel", "Telefon"]]);
    var h = '<div class="por-tw por-wej"><table class="por-tab"><caption class="sr">Porównanie wybranych szkół</caption><thead><tr><td></td>' +
      kol.map(function (c) { return '<th scope="col"' + (c.naj ? ' class="por-k-naj"' : "") + ">" + c.glowa + "</th>"; }).join("") + "</tr></thead><tbody>";
    WIERSZE.forEach(function (w) {
      h += '<tr><th scope="row">' + w[1] + "</th>" + kol.map(function (c) { return "<td" + (c.naj ? ' class="por-k-naj"' : "") + ">" + c[w[0]] + "</td>"; }).join("") + "</tr>";
    });
    h += "</tbody></table></div>";
    if (ok.length < 2) h += '<p class="por-dodaj">Dodaj co najmniej jeszcze jedną szkołę: wróć do rankingu gminy albo do „Szukaj najbliżej” i kliknij „+ Porównaj”.</p>';
    if (nie.length) h += '<p class="note">Nie znaleźliśmy w rejestrze szkół o numerach RSPO: ' + nie.join(", ") + ".</p>";
    h += '<p class="note">Link do tego porównania możesz skopiować z paska adresu i wysłać.</p>';
    wynik.innerHTML = h;
    wynik.querySelectorAll("[data-usun]").forEach(function (b) {
      b.addEventListener("click", function () {
        var id = b.getAttribute("data-usun");
        lista = lista.filter(function (x) { return x.id !== id; });
        zapisz();
        history.replaceState(null, "", lista.length ? adres(lista) : "/porownaj/");
        zaladuj();
      });
    });
  }
  zaladuj();
})();
