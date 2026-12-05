/* Mapa z ulicami: kafelki OpenStreetMap i pinezki. Przeniesiona z mapazlobkow.pl i mapaprzedszkoli.pl (static/mapa.js) i przerobiona tak,
   żeby „Szukaj najbliżej” mogło ją rysować po każdym wyszukiwaniu: okrąg promienia, pinezka adresu, numery top 5.
   Bez bibliotek zewnętrznych (CSP: kafelki jako obrazki z adresu w data-kafle, img-src w nagłówku).
   Zasady OSMF dla kafelków: widoczny podpis „© OpenStreetMap”, zwykłe wczytywanie przez przeglądarkę (bez pobierania
   na zapas), nagłówek Referer wysyłany domyślnie (tylko domena serwisu – Referrer-Policy).
   API: var m = SW_MAPA.utworz(kontener, {kafle, opis}); m.pokaz({srodek: [lat, lon] (opcjonalnie), promien: km (opcjonalnie),
   adres: "opis", ten: true (środek to „ta szkoła”, nie adres), punkty: [{lat, lon, nazwa, href, pub, nr (1–5 albo 0), opis}]},
   zachowaj). zachowaj = true: nowe pinezki bez zmiany widoku (kolejne porcje wyników tego samego wyszukiwania).
   Bez promienia widok obejmuje wszystkie punkty.
   Mapy ze stron (gmina, szkoła): <div data-omap data-kafle data-opis data-pkt="[[szer, dł, nazwa, adres, flagi, ocena, km], …]"
   [data-krag="szer,dł,km"]> z przyciskiem [data-omap-start]; start po przewinięciu w pobliże albo po kliknięciu.
   Flagi: 1 publiczna, 8 ta szkoła (środek okręgu). */
(function () {
  "use strict";
  var T = 256, minZ = 6, maxZ = 18;

  function px(lat, lon, z) {
    var s = T * Math.pow(2, z), sin = Math.sin(lat * Math.PI / 180);
    return [(lon + 180) / 360 * s, (0.5 - Math.log((1 + sin) / (1 - sin)) / (4 * Math.PI)) * s];
  }
  function mNaPiksel(lat, z) { return 156543.03392 * Math.cos(lat * Math.PI / 180) / Math.pow(2, z); }
  function el(tag, cls, txt) { var e = document.createElement(tag); if (cls) e.className = cls; if (txt) e.textContent = txt; return e; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  function utworz(box, opcje) {
    var URL_K = (opcje && opcje.kafle) || box.getAttribute("data-kafle");
    box.innerHTML = "";
    var okno = el("div", "om-okno"), kaf = el("div", "om-kaf"), warstwa = el("div", "om-piny"), dymek = el("div", "om-dymek");
    var krag = el("div", "om-krag");
    dymek.hidden = true;
    dymek.setAttribute("role", "dialog");
    dymek.setAttribute("aria-label", "Opis miejsca na mapie");
    okno.appendChild(kaf); okno.appendChild(krag); okno.appendChild(warstwa); okno.appendChild(dymek);
    var ster = el("div", "om-ster");
    var bPlus = el("button", "om-b", "+"), bMinus = el("button", "om-b", "−");
    bPlus.type = bMinus.type = "button";
    bPlus.setAttribute("aria-label", "Przybliż"); bMinus.setAttribute("aria-label", "Oddal");
    ster.appendChild(bPlus); ster.appendChild(bMinus);
    var podpis = el("div", "om-osm");
    podpis.innerHTML = '© <a href="https://www.openstreetmap.org/copyright" rel="noopener">OpenStreetMap</a>';
    var hint = el("div", "om-hint", "Przesuń mapę dwoma palcami");
    hint.hidden = true;
    okno.appendChild(ster); okno.appendChild(podpis); okno.appendChild(hint);
    box.appendChild(okno);
    okno.tabIndex = 0;
    okno.setAttribute("role", "region");
    okno.setAttribute("aria-label", (opcje && opcje.opis) || box.getAttribute("data-opis") || "Mapa");

    var W = 600, H = 360, z = 14, srodek = [0, 0], kafle = {}, lista = [], dane = null;

    function rysuj() {
      W = okno.clientWidth || W; H = okno.clientHeight || H;
      var x0 = srodek[0] - W / 2, y0 = srodek[1] - H / 2, n = Math.pow(2, z);
      var tx0 = Math.floor(x0 / T), ty0 = Math.floor(y0 / T), tx1 = Math.floor((x0 + W) / T), ty1 = Math.floor((y0 + H) / T);
      var uzyte = {};
      for (var ty = ty0; ty <= ty1; ty++) {
        if (ty < 0 || ty >= n) continue;
        for (var tx = tx0; tx <= tx1; tx++) {
          var wx = ((tx % n) + n) % n, k = z + "/" + wx + "/" + ty, img = kafle[k];
          if (!img) {
            img = new Image(T, T);
            img.alt = "";
            img.draggable = false;
            img.decoding = "async";
            img.className = "om-t";
            img.src = URL_K.replace("{z}", z).replace("{x}", wx).replace("{y}", ty);
            kafle[k] = img;
            kaf.appendChild(img);
          }
          img.style.left = Math.round(tx * T - x0) + "px";
          img.style.top = Math.round(ty * T - y0) + "px";
          uzyte[k] = 1;
        }
      }
      Object.keys(kafle).forEach(function (k) { if (!uzyte[k]) { kaf.removeChild(kafle[k]); delete kafle[k]; } });
      lista.forEach(function (g) {
        var q = px(g.lat, g.lon, z);
        g.el.style.left = Math.round(q[0] - x0) + "px";
        g.el.style.top = Math.round(q[1] - y0) + "px";
      });
      if (dane && dane.promien && dane.srodek) {
        var c = px(dane.srodek[0], dane.srodek[1], z), r = dane.promien * 1000 / mNaPiksel(dane.srodek[0], z);
        krag.hidden = false;
        krag.style.left = Math.round(c[0] - x0 - r) + "px";
        krag.style.top = Math.round(c[1] - y0 - r) + "px";
        krag.style.width = krag.style.height = Math.round(2 * r) + "px";
      } else krag.hidden = true;
      if (!dymek.hidden && dymek.g) ustawDymek(dymek.g);
      bPlus.disabled = z >= maxZ; bMinus.disabled = z <= minZ;
    }
    function opis(p) {
      if (p.adres && p.ten) return "<li><b>" + esc(p.nazwa) + "</b><span>ta szkoła</span></li>";
      if (p.adres) return "<li><b>Punkt startowy</b><span>" + esc(p.nazwa) + "</span></li>";
      return "<li>" + (p.nr ? '<span class="om-d-nr">Top 5: miejsce ' + p.nr + "</span>" : "") + '<a href="' + esc(p.href) + '">' + esc(p.nazwa) + "</a>" +
        (p.opis ? "<span>" + esc(p.opis) + "</span>" : "") + "</li>";
    }
    function ustawDymek(g) {
      var q = px(g.lat, g.lon, z), x = q[0] - (srodek[0] - W / 2), y = q[1] - (srodek[1] - H / 2);
      var dw = dymek.offsetWidth, dh = dymek.offsetHeight;
      var lx = Math.min(Math.max(8, x - dw / 2), W - dw - 8), ly = y - dh - 22;
      if (ly < 8) ly = y + 18;
      dymek.style.left = Math.round(lx) + "px";
      dymek.style.top = Math.round(ly) + "px";
    }
    function pokazDymek(g) {
      dymek.innerHTML = '<button type="button" class="om-x" aria-label="Zamknij">×</button><ul>' + g.p.map(opis).join("") + "</ul>";
      dymek.hidden = false;
      dymek.g = g;
      ustawDymek(g);
      var a = dymek.querySelector("a") || dymek.querySelector(".om-x");
      if (a) a.focus({ preventScroll: true });
    }
    function zamknij() { if (!dymek.hidden) { dymek.hidden = true; if (dymek.g) dymek.g.el.focus({ preventScroll: true }); dymek.g = null; } }
    dymek.addEventListener("click", function (e) { if (e.target.closest(".om-x")) zamknij(); });

    function zoom(d, fx, fy) {
      var nz = Math.max(minZ, Math.min(maxZ, z + d));
      if (nz === z) return;
      fx = fx === undefined ? W / 2 : fx; fy = fy === undefined ? H / 2 : fy;
      var k = Math.pow(2, nz - z), wx = srodek[0] - W / 2 + fx, wy = srodek[1] - H / 2 + fy;
      srodek = [wx * k - fx + W / 2, wy * k - fy + H / 2];
      z = nz;
      Object.keys(kafle).forEach(function (kk) { kaf.removeChild(kafle[kk]); delete kafle[kk]; });
      rysuj();
    }
    bPlus.addEventListener("click", function () { zoom(1); });
    bMinus.addEventListener("click", function () { zoom(-1); });
    // mysz: przeciąganie. Palec: jeden przewija stronę (bez pułapki przewijania), dwa przesuwają i przybliżają mapę.
    var drag = null, hintT, dot = null;
    okno.addEventListener("pointerdown", function (e) {
      if (e.pointerType === "touch") return;
      if (e.target.closest(".om-pin, .om-dymek, .om-ster, .om-osm")) return;
      drag = { x: e.clientX, y: e.clientY, s: srodek.slice(), ruch: false };
      okno.setPointerCapture(e.pointerId);
    });
    okno.addEventListener("pointermove", function (e) {
      if (!drag) return;
      var dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (Math.abs(dx) + Math.abs(dy) > 3) drag.ruch = true;
      srodek = [drag.s[0] - dx, drag.s[1] - dy];
      rysuj();
    });
    okno.addEventListener("pointerup", function (e) {
      if (drag && !drag.ruch && !e.target.closest(".om-dymek")) zamknij();
      drag = null;
    });
    okno.addEventListener("pointercancel", function () { drag = null; });
    function srod(t) { return [(t[0].clientX + t[1].clientX) / 2, (t[0].clientY + t[1].clientY) / 2, Math.hypot(t[0].clientX - t[1].clientX, t[0].clientY - t[1].clientY)]; }
    okno.addEventListener("touchstart", function (e) {
      if (e.touches.length === 2) { e.preventDefault(); dot = { m: srod(e.touches), s: srodek.slice() }; hint.hidden = true; }
    }, { passive: false });
    okno.addEventListener("touchmove", function (e) {
      if (e.touches.length === 2 && dot) {
        e.preventDefault();
        var m = srod(e.touches), r = okno.getBoundingClientRect();
        srodek = [dot.s[0] - (m[0] - dot.m[0]), dot.s[1] - (m[1] - dot.m[1])];
        if (m[2] > dot.m[2] * 1.5 || m[2] < dot.m[2] / 1.5) {
          zoom(m[2] > dot.m[2] ? 1 : -1, m[0] - r.left, m[1] - r.top);
          dot = { m: m, s: srodek.slice() };
        } else rysuj();
      } else if (e.touches.length === 1 && !e.target.closest(".om-dymek")) {
        hint.hidden = false;
        clearTimeout(hintT);
        hintT = setTimeout(function () { hint.hidden = true; }, 1400);
      }
    }, { passive: false });
    okno.addEventListener("touchend", function (e) { if (e.touches.length < 2) dot = null; });
    okno.addEventListener("dblclick", function (e) {
      if (e.target.closest(".om-pin, .om-dymek, .om-ster")) return;
      var r = okno.getBoundingClientRect();
      zoom(1, e.clientX - r.left, e.clientY - r.top);
    });
    okno.addEventListener("keydown", function (e) {
      if (e.target !== okno) { if (e.key === "Escape") zamknij(); return; }
      var d = { ArrowLeft: [-60, 0], ArrowRight: [60, 0], ArrowUp: [0, -60], ArrowDown: [0, 60] }[e.key];
      if (d) { e.preventDefault(); srodek = [srodek[0] + d[0], srodek[1] + d[1]]; rysuj(); }
      else if (e.key === "+" || e.key === "=") zoom(1);
      else if (e.key === "-") zoom(-1);
      else if (e.key === "Escape") zamknij();
    });
    window.addEventListener("resize", function () { if (dane) rysuj(); });

    function pokaz(d, zachowaj) {
      var tenSam = zachowaj && dane && dane.srodek && d.srodek && dane.srodek[0] === d.srodek[0] && dane.srodek[1] === d.srodek[1] &&
        dane.promien === d.promien;
      dane = d;
      if (!tenSam) zamknij();
      warstwa.innerHTML = "";
      W = okno.clientWidth || W; H = okno.clientHeight || H;
      // grupy punktów o tych samych współrzędnych (kilka szkół w jednym budynku)
      var grupy = {};
      lista = [];
      var pkt = (d.srodek ? [{ lat: d.srodek[0], lon: d.srodek[1], nazwa: d.adres || "Twój adres", adres: true, ten: !!d.ten, href: d.href }] : [])
        .concat(d.punkty || []);
      pkt.forEach(function (p) {
        var k = p.adres ? "adres" : p.lat.toFixed(5) + "," + p.lon.toFixed(5);
        if (!grupy[k]) { grupy[k] = { lat: p.lat, lon: p.lon, p: [] }; lista.push(grupy[k]); }
        grupy[k].p.push(p);
      });
      lista.forEach(function (g) { g.p.sort(function (a, b) { return (a.nr || 9) - (b.nr || 9); }); });
      // kolejność rysowania: zwykłe, potem top 5 (piątka pod jedynką), na końcu adres
      function waga(g) { var p = g.p[0]; return p.adres ? 100 : (p.nr ? 50 - p.nr : 0); }
      lista.sort(function (a, b) { return waga(a) - waga(b) || b.lat - a.lat; });
      if (lista.length > 70) okno.classList.add("om-gesto"); else okno.classList.remove("om-gesto");
      lista.forEach(function (g) {
        var p = g.p[0], b;
        if (p.adres && p.ten) {  // ta szkoła (strona szkoły)
          b = el("button", "om-pin om-ten");
          b.setAttribute("aria-label", p.nazwa + " (ta szkoła)");
        } else if (p.adres) {  // pinezka punktu wyszukiwania
          b = el("button", "om-pin om-adres");
          b.setAttribute("aria-label", "Punkt startowy: " + p.nazwa);
          b.appendChild(el("span", "om-adres-i"));
        } else if (p.nr) {
          b = el("button", "om-pin om-nr", String(p.nr));
          b.setAttribute("aria-label", g.p.map(function (q) { return (q.nr ? q.nr + ". " : "") + q.nazwa; }).join("; "));
        } else {
          b = el("button", "om-pin " + (g.p.some(function (q) { return q.pub; }) ? "om-pub" : "om-npub"));
          b.setAttribute("aria-label", g.p.map(function (q) { return q.nazwa; }).join("; "));
          if (g.p.length > 1) b.appendChild(el("span", "om-ile", String(g.p.length)));
        }
        b.type = "button";
        b.addEventListener("click", function (e) { e.stopPropagation(); pokazDymek(g); });
        g.el = b;
        warstwa.appendChild(b);
      });
      if (tenSam) { if (!dymek.hidden && dymek.g) dymek.hidden = true; rysuj(); return; }
      // widok: cały okrąg promienia z marginesem, a bez promienia – wszystkie punkty
      var latN, latS, lonW, lonE, c;
      if (d.promien && d.srodek) {
        var r = d.promien, dl = r / (111.32 * Math.cos(d.srodek[0] * Math.PI / 180));
        c = d.srodek; latN = c[0] + r / 111.2; latS = c[0] - r / 111.2; lonW = c[1] - dl; lonE = c[1] + dl;
      } else {
        var la = pkt.map(function (q) { return q.lat; }), lo = pkt.map(function (q) { return q.lon; });
        latN = Math.max.apply(null, la); latS = Math.min.apply(null, la); lonW = Math.min.apply(null, lo); lonE = Math.max.apply(null, lo);
        c = [(latN + latS) / 2, (lonW + lonE) / 2];
      }
      for (z = 16; z > minZ; z--) {
        var a = px(latN, lonW, z), b2 = px(latS, lonE, z);
        if (b2[0] - a[0] < W - 48 && b2[1] - a[1] < H - 48) break;
      }
      srodek = px(c[0], c[1], z);
      Object.keys(kafle).forEach(function (kk) { kaf.removeChild(kafle[kk]); delete kafle[kk]; });
      rysuj();
    }
    return { pokaz: pokaz, odswiez: rysuj };
  }

  window.SW_MAPA = { utworz: utworz };

  // ------------------------------------------------------------ mapy ze stron (data-omap)
  function km(x) { return x < 1 ? Math.max(10, Math.round(x * 100) * 10) + " m" : (Math.round(x * 10) / 10).toFixed(1).replace(".", ",") + " km"; }
  function startStatyczna(box) {
    if (box.getAttribute("data-gotowa")) return;
    box.setAttribute("data-gotowa", "1");
    var pkt = [];
    try { pkt = JSON.parse(box.getAttribute("data-pkt") || "[]"); } catch (e) { return; }
    var krag = (box.getAttribute("data-krag") || "").split(",").map(Number);
    if (krag.length !== 3 || !krag.every(isFinite)) krag = null;
    var ten = pkt.filter(function (p) { return p[4] & 8; })[0];
    var punkty = pkt.filter(function (p) { return !(p[4] & 8); }).map(function (p) {
      var o = [p[6] >= 0 ? km(p[6]) : "", p[4] & 1 ? "publiczna" : "niepubliczna", p[5] ? "ocena " + Math.floor(p[5] / 10) + "," + (p[5] % 10) + "/10" : ""];
      return { lat: p[0], lon: p[1], nazwa: p[2], href: p[3], pub: !!(p[4] & 1), nr: 0, opis: o.filter(Boolean).join(" · ") };
    });
    var m = utworz(box, { kafle: box.getAttribute("data-kafle"), opis: box.getAttribute("data-opis") });
    m.pokaz({ srodek: ten ? [ten[0], ten[1]] : null, ten: true, adres: ten ? ten[2] : "", promien: krag ? krag[2] : null, punkty: punkty });
  }
  var statyczne = document.querySelectorAll("[data-omap]");
  statyczne.forEach(function (box) {
    var b = box.querySelector("[data-omap-start]");
    if (b) b.addEventListener("click", function () { startStatyczna(box); });
  });
  if (statyczne.length && "IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (wpisy) {
      wpisy.forEach(function (w) { if (w.isIntersecting) { io.unobserve(w.target); startStatyczna(w.target); } });
    }, { rootMargin: "250px 0px" });
    statyczne.forEach(function (b) { io.observe(b); });
  } else statyczne.forEach(startStatyczna);
})();
