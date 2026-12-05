/* Menu na telefonie (zamykanie Esc i kliknięciem obok), przycisk „wróć na górę”, drukowanie, liczniki na stronie
   głównej (liczą w górę, poza prefers-reduced-motion) i mapa województw na stronie głównej (przełącza panel
   „Najlepsze szkoły”, bez skryptu kafelki prowadzą do stron województw). */
(function () {
  "use strict";
  var menu = document.querySelector("[data-menu]");
  if (menu) {
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && menu.open) {
        menu.open = false;
        menu.querySelector("summary").focus();
      }
    });
    document.addEventListener("click", function (e) {
      if (menu.open && (!menu.contains(e.target) || e.target === menu)) menu.open = false;
    });
  }
  var gora = document.querySelector("[data-gora]");
  if (gora && document.body.scrollHeight > window.innerHeight * 2.5) {
    var widac = false;
    var sprawdz = function () {
      var t = window.scrollY > window.innerHeight * 1.4;
      if (t !== widac) {
        widac = t;
        gora.hidden = !t;
      }
    };
    window.addEventListener("scroll", sprawdz, { passive: true });
    sprawdz();
  }
  // ------------------------------------------------------------ liczniki na stronie głównej (pierścienie ocen i słupki
  // wykresów animuje sam CSS: @keyframes przy pojawieniu się na ekranie, bez skryptu)
  var cicho = !window.matchMedia || window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  function licz(el) {
    var cel = +el.getAttribute("data-licznik"), t0 = 0, ms = 1200;
    function krok(t) {
      if (!t0) t0 = t;
      var x = Math.min(1, (t - t0) / ms), v = Math.round(cel * (1 - Math.pow(1 - x, 3)));
      el.textContent = String(v).replace(/\B(?=(\d{3})+(?!\d))/g, "\u00a0");
      if (x < 1) requestAnimationFrame(krok);
    }
    requestAnimationFrame(krok);
  }
  if (!cicho) document.querySelectorAll("[data-licznik]").forEach(licz);

  // ------------------------------------------------------------ mapa województw na stronie głównej
  var mapaW = document.querySelector("[data-mapa-woj]");
  if (mapaW) {
    mapaW.addEventListener("click", function (e) {
      var a = e.target.closest && e.target.closest("[data-woj]");
      if (!a) return;
      e.preventDefault();
      var w = a.getAttribute("data-woj");
      mapaW.querySelectorAll("[data-woj]").forEach(function (x) { if (x === a) x.setAttribute("aria-current", "true"); else x.removeAttribute("aria-current"); });
      document.querySelectorAll("[data-woj-panel]").forEach(function (pn) {
        var ten = pn.getAttribute("data-woj-panel") === w;
        pn.hidden = !ten;
        if (ten) { pn.classList.remove("wp-wej"); void pn.offsetWidth; pn.classList.add("wp-wej"); }
      });
    });
  }

  var druk = document.querySelectorAll("[data-drukuj]");
  for (var i = 0; i < druk.length; i++) {
    druk[i].hidden = false;
    druk[i].addEventListener("click", function () { window.print(); });
  }
})();
