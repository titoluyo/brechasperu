import assert from "node:assert/strict";
import { test } from "node:test";
import { cruzar, enlaceAgregar, leerLista, porAgregar, resumen, type CasoCruce } from "../src/lib/cruce.ts";

const caso = (id: string, entidades: string[], tipos: string[], desmentido = false): CasoCruce => ({ id, entidades, tipos, desmentido });
const casos = [
  caso("a", ["banco"], ["dni", "nombre"]),
  caso("b", ["salud", "reniec"], ["dni", "nombre", "salud"]),
  caso("c", ["banco"], ["telefono"], true),
  caso("d", ["otra"], ["telefono"]),
];

test("cruza solo las entidades elegidas", () => {
  const r = cruzar(casos, new Set(["banco", "salud"]));
  assert.deepEqual(r.casos, ["a", "b", "c"]);
  assert.deepEqual(Object.fromEntries(r.tipos), { dni: ["a", "b"], nombre: ["a", "b"], salud: ["b"] });
});

test("solo une lo que identifica a una persona y está en dos casos", () => {
  assert.deepEqual(cruzar(casos, new Set(["banco", "salud"])).unen, ["dni"]);
  assert.deepEqual(cruzar(casos, new Set(["banco"])).unen, []);
});

test("un caso desmentido se lista, pero no suma datos", () => {
  const r = cruzar(casos, new Set(["banco"]));
  assert.ok(r.casos.includes("c"));
  assert.ok(!r.tipos.has("telefono"));
});

test("un caso de dos entidades elegidas cuenta una vez", () => {
  const r = cruzar(casos, new Set(["salud", "reniec"]));
  assert.deepEqual(r.tipos.get("dni"), ["b"]);
  assert.deepEqual(r.unen, []);
});

test("una lista dañada no rompe la página", () => {
  const validas = new Set(["banco", "salud"]);
  for (const mala of [null, "", "{", "3", "null", '{"a":1}']) assert.equal(leerLista(mala, validas).size, 0);
  assert.deepEqual([...leerLista('["banco","retirada",5,"banco"]', validas)], ["banco"]);
});

test("el enlace para agregar va y vuelve, y el resumen concuerda en número", () => {
  const enlace = enlaceAgregar("banco");
  assert.equal(porAgregar(enlace.slice(enlace.indexOf("#"))), "banco");
  assert.equal(porAgregar(""), null);
  assert.equal(resumen(1, 1, 1), "1 entidad elegida: 1 caso y 1 tipo de dato.");
  assert.equal(resumen(2, 3, 0), "2 entidades elegidas: 3 casos y 0 tipos de dato.");
});
