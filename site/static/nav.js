/* Menu na telefonie (zamykanie Esc i kliknięciem obok), przycisk „wróć na górę” i drukowanie. */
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
  var druk = document.querySelectorAll("[data-drukuj]");
  for (var i = 0; i < druk.length; i++) {
    druk[i].hidden = false;
    druk[i].addEventListener("click", function () { window.print(); });
  }
})();
