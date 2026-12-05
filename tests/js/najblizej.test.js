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

test("tryb ze współrzędnymi: województwa w promieniu", () => {
  const zasieg = { "14": [51.01, 19.26, 53.48, 23.13], "10": [50.84, 18.07, 52.40, 20.66], "22": [53.49, 16.70, 54.84, 19.65] };
  assert.deepEqual(ODL.wojewodztwa(52.08, 21.02, 2, zasieg), ["14"]);                  // Piaseczno
  assert.deepEqual(ODL.wojewodztwa(51.75, 20.30, 10, zasieg), ["10", "14"]);           // przy granicy łódzkiego
  assert.equal(ODL.doProstokata(52, 21, zasieg["14"]), 0);
  assert.deepEqual(ODL.wojewodztwa(52, 21, 5, {}), []);
});

test("tryb ze współrzędnymi: szkoły w promieniu i bez współrzędnych tylko z okolicy", () => {
  // wiersz /dane/woj: [rspo, nazwa, cechy, uczniowie, indeks gminy, m, adres, strona, dzielnica, tel, ocena, miejsce, ul, nr, kod, szer, dł, wyniki, miejsce w gminie, organ]
  const wiersz = (id, gi, dz, lat, lon) => [id, "S" + id, "pub", 0, gi, "M", "a", "/s/", dz, "", 50, id, "", "1", "", lat, lon, {}, 1, "gmina"];
  const d = { g: [["1418043", "Piaseczno", "piaseczno"], ["1465011", "Warszawa", "warszawa"], ["1418032", "Lesznowola", "lesznowola"]], r: [
    wiersz(1, 0, "", 52.081, 21.024),            // 0 km
    wiersz(2, 0, "", 52.090, 21.024),            // 1 km
    wiersz(3, 1, "Ursynów", 52.140, 21.045),     // 6,7 km
    wiersz(4, 1, "Ursynów", null, null),         // bez wsp., Ursynów (blisko: 6,7 km <= 5 + 2)
    wiersz(5, 1, "Bemowo", null, null),          // bez wsp., Bemowo daleko
    wiersz(6, 0, "", null, null),                // bez wsp., gmina adresu
    wiersz(7, 2, "", null, null)] };             // bez wsp., Lesznowola bez punktów w pobliżu
  const k = N.kandydaciWsp([d], 52.081, 21.024, 2, "1418043", ODL.odleglosc);
  assert.deepEqual(k.map(x => x.r[0]).sort((a, b) => a - b), [1, 2, 6]);
  assert.ok(k.find(x => x.r[0] === 2).d > 0.9 && k.find(x => x.r[0] === 2).d < 1.1);
  const k5 = N.kandydaciWsp([d], 52.081, 21.024, 5, "1418043", ODL.odleglosc);
  assert.deepEqual(k5.map(x => x.r[0]).sort((a, b) => a - b), [1, 2, 4, 6]);
});

test("całe miasto: zakres szkół dla samej miejscowości", () => {
  const rows = [[1, "a", "", 0, 0, "Gryfino"], [2, "b", "", 0, 0, "Wełtyń"], [3, "c", "", 0, 0, "Gryfino"]];
  const f = GEO.fold;
  assert.equal(N.zakresCalego("3261011", "Koszalin", "Koszalin", rows, f).zakres, "miasto");          // gmina miejska: wszystkie
  assert.equal(N.zakresCalego("3261011", "Koszalin", "Koszalin", rows, f).rows.length, 3);
  const g = N.zakresCalego("3206033", "Gryfino", "gryfino", rows, f);                                // miasto w gminie miejsko-wiejskiej
  assert.deepEqual([g.zakres, g.rows.map(r => r[0])], ["miasto", [1, 3]]);
  assert.equal(N.zakresCalego("3206033", "Gryfino", "Wełtyń", rows, f).zakres, "gmina");             // wieś: cała gmina
  assert.equal(N.zakresCalego("3206033", "Gryfino", "Wełtyń", rows, f).rows.length, 3);
  assert.equal(N.zakresCalego("1418032", "Lesznowola (piaseczyński)", "Lesznowola", rows, f).zakres, "gmina");
});

test("sortowanie listy: nazwa i dzielnica", () => {
  const sz = (id, nazwa, dz, s) => ({ id, nazwa, dz, s, rk: 100 - s, d: null, k: new Set(["pub"]) });
  const l = [sz(1, "Szkoła B", "Wola", 50), sz(2, "Szkoła A", "Mokotów", 40), sz(3, "Szkoła C", "Mokotów", 90), sz(4, "Szkoła Ą", "", 10)];
  assert.deepEqual(N.sortuj(l, "nazwa").map(p => p.id), [2, 4, 1, 3]);
  assert.deepEqual(N.sortuj(l, "dz").map(p => p.id), [3, 2, 1, 4]);
});

// ---------------------------------------------------------------- kilka miejscowości o tej samej nazwie
// Odpowiedź UUG dla „warszawa” (5.12.2026): stolica i 9 wsi w 8 gminach (dwie wsie w gminie Wolbrom, teryt 121207).
const PUNKTY_WARSZAWA = [
  ["121207", "0947680", "małopolskie", "olkuski", "Wolbrom", 50.40, 19.70],
  ["121207", "0947697", "małopolskie", "olkuski", "Wolbrom", 50.36, 19.80],
  ["146501", "0918123", "mazowieckie", "Warszawa", "Warszawa", 52.2297, 21.0122],
  ["180206", "0362420", "podkarpackie", "brzozowski", "Nozdrzec", 49.80, 22.17],
  ["200903", "0756012", "podlaskie", "sejneński", "Krasnopol", 54.10, 23.20],
  ["220105", "0742261", "pomorskie", "bytowski", "Lipnica", 53.98, 17.45],
  ["260104", "0263110", "świętokrzyskie", "buski", "Pacanów", 50.40, 21.04],
  ["260106", "0264870", "świętokrzyskie", "buski", "Stopnica", 50.44, 20.94],
  ["260802", "0270125", "świętokrzyskie", "pińczowski", "Kije", 50.60, 20.57],
  ["302408", "0581233", "wielkopolskie", "szamotulski", "Wronki", 52.71, 16.38],
];
function odpowiedzUug(punkty, miasto, ulica, nr) {
  const res = {};
  punkty.forEach((x, i) => {
    const p = ODL.doPuwg92(x[5], x[6]);
    res[String(i + 1)] = Object.assign({ city: miasto, teryt: x[0], simc: x[1], voivodeship: x[2], county: x[3], commune: x[4],
      accuracy: ulica ? "address" : "city", geometry_wkt: "POINT(" + p[0].toFixed(2) + " " + p[1].toFixed(2) + ")" },
    ulica ? { street: ulica, number: nr, code: "00-00" + i } : {});
  });
  return JSON.stringify({ results: res });
}
const M = {
  g: { "1212073": ["Wolbrom", 9, 4], "1465011": ["Warszawa", 430, 430], "1802062": ["Nozdrzec", 6, 0], "2009032": ["Krasnopol", 3, 0],
    "2201052": ["Lipnica", 5, 0], "2601043": ["Pacanów", 4, 1], "2601063": ["Stopnica", 5, 1], "2608022": ["Kije", 4, 0],
    "3024083": ["Wronki", 7, 3], "1417011": ["Józefów", 6, 6], "0602073": ["Józefów", 5, 1] },
  p: { "1212": "olkuski", "1465": "Warszawa", "1802": "brzozowski", "2009": "sejneński", "2201": "bytowski", "2601": "buski",
    "2608": "pińczowski", "3024": "szamotulski", "1417": "otwocki", "0602": "biłgorajski" },
  w: { "06": "lubelskie", "12": "małopolskie", "14": "mazowieckie", "18": "podkarpackie", "20": "podlaskie", "22": "pomorskie",
    "26": "świętokrzyskie", "30": "wielkopolskie" },
};
const DZW = { "1465058": "Mokotów", "1465108": "Wola" };
function kopia(m) { return JSON.parse(JSON.stringify(m)); }

test("UUG: gmina, powiat, województwo i SIMC z odpowiedzi", () => {
  const l = GEO.parsujUug(odpowiedzUug(PUNKTY_WARSZAWA, "Warszawa"));
  assert.strictEqual(l.length, 10);
  assert.deepStrictEqual([l[0].teryt, l[0].simc, l[0].gmina, l[0].powiat, l[0].woj], ["121207", "0947680", "Wolbrom", "olkuski", "małopolskie"]);
});

test("„warszawa”: miasto od razu, wsie z jednej gminy razem, opisy różne", () => {
  const l = GEO.parsujUug(odpowiedzUug(PUNKTY_WARSZAWA, "Warszawa"));
  const r = N.miejscaTrafien(l, kopia(M), DZW, GEO.fold, ODL.odleglosc);
  assert.strictEqual(r.samaNazwa, true);
  assert.strictEqual(r.wybor, 0);
  assert.strictEqual(r.opcje[0].w.teryt, "146501");
  assert.strictEqual(r.opcje[0].opis, "Warszawa – miasto, mazowieckie");
  assert.strictEqual(r.opcje.length, 9);   // 10 trafień, dwie wsie w gminie Wolbrom dają ten sam wynik
  const opisy = r.opcje.map((o) => o.opis);
  assert.strictEqual(new Set(opisy).size, opisy.length, opisy.join("\n"));
  assert.ok(opisy.includes("Warszawa – wieś, gm. Wolbrom, pow. olkuski, małopolskie"), opisy.join("\n"));
  assert.ok(opisy.slice(1).every((o) => / – wieś, gm\. /.test(o)));
  // wsie według liczby szkół w gminie (cała gmina to wynik dla wsi)
  assert.deepStrictEqual(r.opcje.slice(1, 3).map((o) => o.j.gmina), ["Wolbrom", "Wronki"]);
});

test("same wsie: pytamy, opisy różne, a bez pliku miejscowości – opisy z odpowiedzi usługi", () => {
  const l = GEO.parsujUug(odpowiedzUug(PUNKTY_WARSZAWA.filter((x) => x[0] !== "146501"), "Warszawa"));
  const r = N.miejscaTrafien(l, kopia(M), DZW, GEO.fold, ODL.odleglosc);
  assert.strictEqual(r.wybor, -1);
  assert.strictEqual(r.opcje.length, 8);
  const bez = N.miejscaTrafien(l, null, DZW, GEO.fold, ODL.odleglosc);
  assert.strictEqual(bez.wybor, -1);
  const opisy = bez.opcje.map((o) => o.opis);
  assert.strictEqual(new Set(opisy).size, opisy.length, opisy.join("\n"));
  assert.ok(opisy.includes("Warszawa – gm. Kije, pow. pińczowski, świętokrzyskie"), opisy.join("\n"));
});

test("dwa miasta o tej samej nazwie: to z większą liczbą szkół, drugie na liście „inne”", () => {
  const l = GEO.parsujUug(odpowiedzUug([["060207", "", "lubelskie", "biłgorajski", "Józefów", 50.48, 23.05],
    ["141701", "", "mazowieckie", "otwocki", "Józefów", 52.13, 21.23], ["180206", "", "podkarpackie", "brzozowski", "Nozdrzec", 49.8, 22.17]], "Józefów"));
  const r = N.miejscaTrafien(l, kopia(M), DZW, GEO.fold, ODL.odleglosc);
  assert.strictEqual(r.wybor, 0);
  assert.deepStrictEqual(r.opcje.map((o) => o.opis), ["Józefów – miasto, pow. otwocki, mazowieckie",
    "Józefów – miasto, pow. biłgorajski, lubelskie", "Józefów – wieś, gm. Nozdrzec, pow. brzozowski, podkarpackie"]);
});

test("adres z ulicą w kilku miejscowościach: miasto od razu, wsie – pytanie z ulicą w opisie", () => {
  const pk = PUNKTY_WARSZAWA.slice(0, 4);
  const l = GEO.parsujUug(odpowiedzUug(pk, "Warszawa", "ulica Lipowa", "5"));
  const r = N.miejscaTrafien(l, kopia(M), DZW, GEO.fold, ODL.odleglosc);
  assert.strictEqual(r.samaNazwa, false);
  assert.strictEqual(r.wybor, 0);
  assert.strictEqual(r.opcje[0].opis, "Warszawa, ul. Lipowa 5 – miasto, mazowieckie");
  assert.strictEqual(r.opcje.length, 4);   // dwie różne wsie w gminie Wolbrom: przy adresie z ulicą osobno
  const opisy = r.opcje.map((o) => o.opis);
  assert.strictEqual(new Set(opisy).size, opisy.length, opisy.join("\n"));
  const wsie = N.miejscaTrafien(GEO.parsujUug(odpowiedzUug(pk.filter((x) => x[0] !== "146501"), "Warszawa", "ulica Lipowa", "5")),
    kopia(M), DZW, GEO.fold, ODL.odleglosc);
  assert.strictEqual(wsie.wybor, -1);
  assert.ok(wsie.opcje.every((o) => /^Warszawa, ul\. Lipowa 5 – wieś, gm\. /.test(o.opis)), wsie.opcje.map((o) => o.opis).join("\n"));
});

test("ta sama ulica w dwóch dzielnicach jednego miasta: pytamy, w opisie dzielnica", () => {
  const l = GEO.parsujUug(odpowiedzUug([["146505", "", "mazowieckie", "Warszawa", "Mokotów", 52.19, 21.02],
    ["146510", "", "mazowieckie", "Warszawa", "Wola", 52.235, 20.96]], "Warszawa", "ulica Lipowa", "5"));
  const r = N.miejscaTrafien(l, kopia(M), DZW, GEO.fold, ODL.odleglosc);
  assert.strictEqual(r.wybor, -1);
  assert.deepStrictEqual(r.opcje.map((o) => o.opis).sort(), ["Warszawa, ul. Lipowa 5 – miasto (Mokotów), mazowieckie",
    "Warszawa, ul. Lipowa 5 – miasto (Wola), mazowieckie"]);
});
