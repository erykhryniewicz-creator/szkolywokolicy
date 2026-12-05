/* Odległości i układy współrzędnych dla „Szukaj najbliżej”. Bez zależności; działa w przeglądarce (window.SW_ODL)
   i w Node (testy: tests/js/).
   - odleglosc(): wzór haversine na kuli o promieniu średnim Ziemi (6371,0088 km), wynik w km. To odległość w linii prostej.
   - doWgs84() / doPuwg92(): EPSG:2180 (PUWG 1992, odwzorowanie Gaussa-Krügera na GRS80, południk 19°, k0 = 0,9993,
     przesunięcia 500 000 m i −5 300 000 m) <-> szerokość i długość geograficzna. Szeregi Krügera do n³ (błąd poniżej 1 mm
     w granicach Polski). E = wschód (easting), N = północ (northing).
   - punktyOkregu(): punkty na okręgu o zadanym promieniu (do sprawdzania, w których gminach leży okolica adresu). */
(function (root, fabryka) {
  "use strict";
  var api = fabryka();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.SW_ODL = api;
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";
  var R_ZIEMI = 6371.0088;
  var RAD = Math.PI / 180;

  function odleglosc(lat1, lon1, lat2, lon2) {
    var dLat = (lat2 - lat1) * RAD, dLon = (lon2 - lon1) * RAD;
    var s = Math.sin(dLat / 2), t = Math.sin(dLon / 2);
    var h = s * s + Math.cos(lat1 * RAD) * Math.cos(lat2 * RAD) * t * t;
    return 2 * R_ZIEMI * Math.asin(Math.min(1, Math.sqrt(h)));
  }

  // ---------------------------------------------------------------- EPSG:2180
  var A_ELI = 6378137, F_ELI = 1 / 298.257222101;   // GRS80
  var K0 = 0.9993, L0 = 19 * RAD, FE = 500000, FN = -5300000;
  var n = F_ELI / (2 - F_ELI), n2 = n * n, n3 = n2 * n;
  var AA = A_ELI / (1 + n) * (1 + n2 / 4 + n2 * n2 / 64);
  var ALFA = [n / 2 - 2 * n2 / 3 + 5 * n3 / 16, 13 * n2 / 48 - 3 * n3 / 5, 61 * n3 / 240];
  var BETA = [n / 2 - 2 * n2 / 3 + 37 * n3 / 96, n2 / 48 + n3 / 15, 17 * n3 / 480];
  var DELTA = [2 * n - 2 * n2 / 3 - 2 * n3, 7 * n2 / 3 - 8 * n3 / 5, 56 * n3 / 15];
  var C2N = 2 * Math.sqrt(n) / (1 + n);
  function atanh(x) { return 0.5 * Math.log((1 + x) / (1 - x)); }
  function sinh(x) { return (Math.exp(x) - Math.exp(-x)) / 2; }
  function cosh(x) { return (Math.exp(x) + Math.exp(-x)) / 2; }

  function doPuwg92(lat, lon) {
    var fi = lat * RAD, dl = lon * RAD - L0, sf = Math.sin(fi);
    var t = sinh(atanh(sf) - C2N * atanh(C2N * sf));
    var xi = Math.atan2(t, Math.cos(dl)), eta = atanh(Math.sin(dl) / Math.sqrt(1 + t * t));
    var x = xi, y = eta;
    for (var j = 1; j <= 3; j++) {
      x += ALFA[j - 1] * Math.sin(2 * j * xi) * cosh(2 * j * eta);
      y += ALFA[j - 1] * Math.cos(2 * j * xi) * sinh(2 * j * eta);
    }
    return [FE + K0 * AA * y, FN + K0 * AA * x];
  }

  function doWgs84(E, N) {
    var xi = (N - FN) / (K0 * AA), eta = (E - FE) / (K0 * AA), x = xi, y = eta;
    for (var j = 1; j <= 3; j++) {
      x -= BETA[j - 1] * Math.sin(2 * j * xi) * cosh(2 * j * eta);
      y -= BETA[j - 1] * Math.cos(2 * j * xi) * sinh(2 * j * eta);
    }
    var chi = Math.asin(Math.sin(x) / cosh(y)), fi = chi;
    for (var k = 1; k <= 3; k++) fi += DELTA[k - 1] * Math.sin(2 * k * chi);
    return [fi / RAD, (L0 + Math.atan2(sinh(y), Math.cos(x))) / RAD];
  }

  // granice Polski z zapasem (prostokąt): odrzuca współrzędne spoza kraju albo z zamienionymi osiami
  function wPolsce(lat, lon) { return lat > 48.95 && lat < 54.95 && lon > 14.0 && lon < 24.2; }

  // punkt odległy o km w kierunku azymutu (stopnie), na kuli
  function przesun(lat, lon, km, azymut) {
    var d = km / R_ZIEMI, b = azymut * RAD, f1 = lat * RAD, l1 = lon * RAD;
    var f2 = Math.asin(Math.sin(f1) * Math.cos(d) + Math.cos(f1) * Math.sin(d) * Math.cos(b));
    var l2 = l1 + Math.atan2(Math.sin(b) * Math.sin(d) * Math.cos(f1), Math.cos(d) - Math.sin(f1) * Math.sin(f2));
    return [f2 / RAD, l2 / RAD];
  }
  function punktyOkregu(lat, lon, km, ile, obrot) {
    var out = [];
    for (var i = 0; i < ile; i++) out.push(przesun(lat, lon, km, (obrot || 0) + 360 * i / ile));
    return out;
  }

  // „850 m”, „1,2 km”, „12,4 km” (odległość w linii prostej)
  function km(d) {
    if (!(d >= 0)) return "";
    if (d < 0.995) return Math.max(10, Math.round(d * 100) * 10) + " m";
    return (Math.round(d * 10) / 10).toFixed(1).replace(".", ",") + " km";
  }

  // odległość od punktu do prostokąta [min szer., min dł., max szer., max dł.] (0 w środku); jak w mapaprzedszkoli.pl
  function doProstokata(lat, lon, b) {
    var la = Math.min(Math.max(lat, b[0]), b[2]), lo = Math.min(Math.max(lon, b[1]), b[3]);
    return odleglosc(lat, lon, la, lo);
  }
  // kody województw, których szkoły mogą być w promieniu r km (zapas 1 km)
  function wojewodztwa(lat, lon, r, zasieg) {
    return Object.keys(zasieg || {}).filter(function (w) { return doProstokata(lat, lon, zasieg[w]) <= r + 1; }).sort();
  }

  return { odleglosc: odleglosc, doPuwg92: doPuwg92, doWgs84: doWgs84, wPolsce: wPolsce, przesun: przesun,
    punktyOkregu: punktyOkregu, km: km, doProstokata: doProstokata, wojewodztwa: wojewodztwa, R_ZIEMI: R_ZIEMI };
});
