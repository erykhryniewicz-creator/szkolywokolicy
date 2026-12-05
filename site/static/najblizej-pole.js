/* Pole „Szukaj najbliżej” na stronie głównej: adres albo lokalizacja trafia do sessionStorage („mp-najb”) i przechodzimy
   na /szukaj-najblizej/, która od razu szuka. Adres nie trafia do adresu strony (pole nie ma atrybutu name, więc bez JS
   formularz prowadzi po prostu na /szukaj-najblizej/) ani na nasz serwer. */
(function () {
  "use strict";
  document.querySelectorAll("[data-najb-pole]").forEach(function (f) {
    var inp = f.querySelector("input"), gps = f.querySelector("[data-najb-gps]"), info = f.querySelector("[data-najb-info]");
    var cel = f.getAttribute("action") || "/szukaj-najblizej/";
    function idz(dane) {
      try { sessionStorage.setItem("sw-najb", JSON.stringify(dane)); } catch (e) { /* bez sessionStorage: wpisze adres na stronie wyszukiwania */ }
      location.href = cel;
    }
    f.addEventListener("submit", function (e) {
      e.preventDefault();
      var q = inp.value.trim();
      if (q.length < 3) { inp.focus(); if (info) info.textContent = "Wpisz adres, np. Piaseczno, Kościuszki 5."; return; }
      idz({ q: q });
    });
    if (!gps) return;
    if (!navigator.geolocation) return;
    gps.hidden = false;
    gps.addEventListener("click", function () {
      var t = gps.textContent;
      gps.disabled = true;
      if (info) info.textContent = "Pytamy przeglądarkę o lokalizację…";
      navigator.geolocation.getCurrentPosition(function (p) {
        var a = p.coords.accuracy;
        idz({ lat: p.coords.latitude, lon: p.coords.longitude,
          dok: a > 150 ? " (dokładność ok. " + (a >= 1000 ? String(Math.round(a / 100) / 10).replace(".", ",") + " km" : Math.round(a / 10) * 10 + " m") + ")" : "" });
      }, function (e) {
        gps.disabled = false;
        gps.textContent = t;
        if (info) info.textContent = e && e.code === 1 ? "Nie mamy zgody na lokalizację. Wpisz adres." : "Nie udało się ustalić lokalizacji. Wpisz adres.";
      }, { enableHighAccuracy: false, timeout: 15000, maximumAge: 300000 });
    });
  });
})();
