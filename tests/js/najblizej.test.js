// Testy części „Szukaj najbliżej” bez DOM: node --test tests/js/
"use strict";
const test = require("node:test");
const assert = require("node:assert");
const N = require("../../site/static/najblizej.js");
const ODL = require("../../site/static/odleglosc.js");
const GEO = require("../../site/static/geokoder.js");

function sz(id, rk, s, d, pub) {
  return { id: id, rk: rk, s: s, d: d, k: new Set([pub === false ? "npub" : "pub"]) };
}

test("top 5: kolejność rankingu, bez szkół bez oceny", () => {
  const l = [sz(1, 40, 70, 0.5), sz(2, 3, 95, 1.9), sz(3, 0, 0, 0.1), sz(4, 12, 88, 1.0), sz(5, 7, 91, 1.5),
    sz(6, 300, 40, 0.2), sz(7, 150, 52, 0.3), sz(8, 90, 60, 0.4)];
  assert.deepStrictEqual(N.top5(l).map((x) => x.id), [2, 5, 4, 1, 8]);
});

test("sortowanie i filtry listy", () => {
  const l = [sz(1, 40, 70, 0.5), sz(2, 3, 95, 1.9, false), sz(3, 0, 0, 0.1)];
  assert.deepStrictEqual(N.sortuj(l, "odl").map((x) => x.id), [3, 1, 2]);
  assert.deepStrictEqual(N.sortuj(l, "ocena").map((x) => x.id), [2, 1, 3]);
  assert.deepStrictEqual(N.filtruj(l, { pub: "npub", oc: 0 }).map((x) => x.id), [2]);
  assert.deepStrictEqual(N.filtruj(l, { pub: "", oc: 80 }).map((x) => x.id), [2]);
  assert.deepStrictEqual(N.wPromieniu(l, 1).map((x) => x.id), [1, 3]);
});

test("TERYT z ULDK -> gmina albo dzielnica", () => {
  const ctx = { gminy: { "1465011": "Warszawa", "1418043": "Piaseczno" }, dz: { "1465058": "Mokotów" } };
  assert.deepStrictEqual(N.jednostkaZTeryt("146505_8", ctx), { t7: "1465011", dz: "Mokotów" });
  assert.deepStrictEqual(N.jednostkaZTeryt("141804_4", ctx), { t7: "1418043", dz: null });
  assert.strictEqual(N.jednostkaZTeryt("999999_1", ctx), null);
});

test("odległość i układ PUWG 1992", () => {
  const d = ODL.odleglosc(52.2297, 21.0122, 50.0647, 19.945);
  assert.ok(Math.abs(d - 252) < 3, d);
  const p = ODL.doPuwg92(52.2297, 21.0122), w = ODL.doWgs84(p[0], p[1]);
  assert.ok(Math.abs(w[0] - 52.2297) < 1e-6 && Math.abs(w[1] - 21.0122) < 1e-6);
});

test("adres szkoły do geokodowania", () => {
  const c = GEO.kandydaciPlacowki({ m: "Warszawa", ul: "ul. Puławska", nr: "12/3" });
  assert.deepStrictEqual(c, ["Warszawa, Puławska 12"]);
});
