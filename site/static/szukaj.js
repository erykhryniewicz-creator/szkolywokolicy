/* Wyszukiwarka gmin, dzielnic i szkół po nazwie (/szukaj/, strona 404).
   Indeks /dane/szukaj.json pobiera przeglądarka przy pierwszym użyciu pola; to, co wpisujesz, nie trafia na serwer.
   Pole to combobox (ARIA): strzałki wybierają podpowiedź, Enter przechodzi, Escape zamyka. */
(function () {
  "use strict";
  function fold(s) {
    return String(s || "").toLowerCase().replace(/ł/g, "l").normalize("NFD").replace(/[̀-ͯ]/g, "")
      .replace(/[^a-z0-9]+/g, " ").trim();
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  document.querySelectorAll("form[data-szukaj]").forEach(function (f) {
    var inp = f.querySelector("input"), lb = f.querySelector("[role=listbox]"), url = f.getAttribute("data-szukaj");
    var lista = document.querySelector("[data-szukaj-lista]");
    var idx = null, laduje = null, traf = [], akt = -1;
    function zaladuj() {
      if (!laduje) {
        laduje = fetch(url).then(function (r) { return r.json(); }).then(function (d) {
          idx = { g: d.g.map(function (x) { return { n: x[0], o: x[1], u: x[2], f: fold(x[0].replace(/^gmina /, "")) }; }),
            s: d.s.map(function (x) { return { n: x[0], o: x[1], u: "/szkola/" + x[2] + "/", oc: x[3], f: fold(x[0] + " " + x[1]) }; }) };
          return idx;
        });
      }
      return laduje;
    }
    function szukaj(q) {
      var t = fold(q).split(" ").filter(Boolean);
      if (!t.length || !idx) return [];
      // liczby (numer szkoły) jako całe słowa: „nr 1” nie znajduje „nr 17”
      function pasuje(x) { return t.every(function (w) { return /^\d+$/.test(w) ? (" " + x.f + " ").indexOf(" " + w + " ") >= 0 : x.f.indexOf(w) >= 0; }); }
      var g = idx.g.filter(pasuje)
        .sort(function (a, b) { return (b.f.indexOf(t[0]) === 0) - (a.f.indexOf(t[0]) === 0) || a.n.length - b.n.length; }).slice(0, 6);
      var s = idx.s.filter(pasuje)
        .sort(function (a, b) { return (b.oc || 0) - (a.oc || 0); });
      return g.map(function (x) { x.typ = "g"; return x; }).concat(s.slice(0, lista ? 60 : 10).map(function (x) { x.typ = "s"; return x; }));
    }
    function opcja(x, i) {
      var oc = x.typ === "s" && x.oc ? ' <span class="sz-oc-m">' + Math.floor(x.oc / 10) + "," + (x.oc % 10) + "/10</span>" : "";
      return '<li role="option" id="op' + i + '" aria-selected="' + (i === akt) + '" data-i="' + i + '"><a href="' + esc(x.u) + '" tabindex="-1">' +
        '<b>' + esc(x.n) + "</b>" + oc + "<span>" + (x.typ === "g" ? esc(x.o) : "szkoła, " + esc(x.o)) + "</span></a></li>";
    }
    function rysuj(bezPodpowiedzi) {
      var q = inp.value.trim();
      traf = q.length >= 1 ? szukaj(q) : [];
      var pod = bezPodpowiedzi ? [] : traf.slice(0, 10);
      lb.innerHTML = pod.map(opcja).join("");
      lb.hidden = !pod.length;
      inp.setAttribute("aria-expanded", pod.length ? "true" : "false");
      if (lista) {
        lista.innerHTML = q.length < 1 ? "" : (traf.length ? '<p class="note">' + traf.length + (traf.length >= 60 ? "+" : "") + " wyników</p><ul class=\"sz-wyn\">" +
          traf.map(function (x) {
            return '<li><a href="' + esc(x.u) + '"><b>' + esc(x.n) + "</b>" + (x.typ === "s" && x.oc ? ' <span class="sz-oc-m">' + Math.floor(x.oc / 10) + "," + (x.oc % 10) + "/10</span>" : "") +
              "<span>" + (x.typ === "g" ? esc(x.o) : "szkoła, " + esc(x.o)) + "</span></a></li>";
          }).join("") + "</ul>" : '<p class="uwaga">Nic nie znaleźliśmy. Wpisz nazwę miejscowości, gminy albo fragment nazwy szkoły, np. „nr 12 Koszalin”.</p>');
      }
    }
    function ustaw(i) {
      akt = i;
      lb.querySelectorAll("[role=option]").forEach(function (o) { o.setAttribute("aria-selected", String(+o.getAttribute("data-i") === i)); });
      if (i >= 0) inp.setAttribute("aria-activedescendant", "op" + i); else inp.removeAttribute("aria-activedescendant");
    }
    inp.addEventListener("focus", zaladuj);
    inp.addEventListener("input", function () { akt = -1; zaladuj().then(rysuj); });
    inp.addEventListener("keydown", function (e) {
      var n = Math.min(traf.length, 10);
      if (e.key === "ArrowDown" && n) { e.preventDefault(); ustaw((akt + 1) % n); }
      else if (e.key === "ArrowUp" && n) { e.preventDefault(); ustaw((akt - 1 + n) % n); }
      else if (e.key === "Escape") { lb.hidden = true; inp.setAttribute("aria-expanded", "false"); ustaw(-1); }
    });
    f.addEventListener("submit", function (e) {
      e.preventDefault();
      zaladuj().then(function () {
        if (!traf.length) rysuj();
        var x = traf[akt >= 0 ? akt : 0];
        if (x) location.href = x.u;
      });
    });
    document.addEventListener("click", function (e) { if (!f.contains(e.target)) { lb.hidden = true; inp.setAttribute("aria-expanded", "false"); } });
    var q = /[?&]q=([^&]+)/.exec(location.search);
    if (q) { inp.value = decodeURIComponent(q[1].replace(/\+/g, " ")); zaladuj().then(function () { rysuj(true); }); }
  });
})();
