import assert from "node:assert/strict";
import { test } from "node:test";
import { coincide, escribirFragmento, leerFragmento, normalizar, type Fila } from "../src/lib/filtros.ts";

const fila: Fila = {
  texto: normalizar("Migraciones: datos de viajeros. Policía Nacional del Perú PNP"),
  anio: ["2025"], verificacion: ["reportado"], sector: ["gobierno"], dato: ["dni", "correo"], tipo: ["publica"],
};

test("sin filtros pasa todo; los filtros se combinan", () => {
  assert.ok(coincide(fila, {}));
  assert.ok(coincide(fila, { anio: "2025", dato: "correo", tipo: "publica" }));
  assert.ok(!coincide(fila, { anio: "2025", dato: "salud" }));
});

test("un caso sin valor no coincide con ningún filtro de esa clave", () => {
  assert.ok(!coincide({ ...fila, dato: [""] }, { dato: "dni" }));
});

test("la búsqueda ignora tildes, mayúsculas y orden", () => {
  assert.ok(coincide(fila, { q: "PERU  policia" }));
  assert.ok(!coincide(fila, { q: "peru banco" }));
  assert.ok(coincide(fila, { q: "   " }));
});

test("el fragmento va y vuelve, y descarta lo ajeno", () => {
  const f = { q: "policía & más", sector: "gobierno" };
  assert.deepEqual(leerFragmento(escribirFragmento(f)), f);
  assert.deepEqual(leerFragmento("#sector=salud&otra=1&riesgo=alto"), { sector: "salud" });
  assert.equal(escribirFragmento({ q: "", anio: "" }), "");
  assert.equal(leerFragmento("#contenido"), null);
  assert.deepEqual(leerFragmento(""), {});
});
