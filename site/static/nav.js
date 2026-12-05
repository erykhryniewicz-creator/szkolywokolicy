/* Menu na telefonie (zamykanie Esc i kliknięciem obok), przycisk „wróć na górę”, drukowanie, liczniki na stronie
   głównej (liczą w górę, poza prefers-reduced-motion) i wybór województwa w karcie „Najlepsze szkoły podstawowe”
   (bez skryptu: Polska i linki do rankingów województw). */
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

  // ------------------------------------------------------------ strona główna: najlepsze szkoły – Polska albo województwo
  var wybTop = document.querySelector("[data-top-woj]");
  if (wybTop) {
    wybTop.value = "pl";
    document.querySelector("[data-top-wybor]").hidden = false;
    var linkiW = document.querySelector("[data-top-linki]");
    if (linkiW) linkiW.hidden = true;   // bez skryptu: linki do rankingów województw zamiast wyboru
    wybTop.addEventListener("change", function () {
      document.querySelectorAll("[data-top-panel]").forEach(function (pn) {
        var ten = pn.getAttribute("data-top-panel") === wybTop.value;
        pn.hidden = !ten;
        if (ten) { pn.classList.remove("tp-wej"); void pn.offsetWidth; pn.classList.add("tp-wej"); }
      });
    });
  }
  // „Szkoły w Twojej okolicy”: do pola adresu na górze strony i od razu do pisania
  document.querySelectorAll("[data-do-pola]").forEach(function (a) {
    a.addEventListener("click", function (e) {
      var pole = document.querySelector(a.getAttribute("href"));
      if (!pole) return;
      e.preventDefault();
      pole.scrollIntoView({ block: "center", behavior: cicho ? "auto" : "smooth" });
      pole.focus({ preventScroll: true });
    });
  });

  var druk = document.querySelectorAll("[data-drukuj]");
  for (var i = 0; i < druk.length; i++) {
    druk[i].hidden = false;
    druk[i].addEventListener("click", function () { window.print(); });
  }
})();
