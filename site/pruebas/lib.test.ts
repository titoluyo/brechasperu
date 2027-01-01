import assert from "node:assert/strict";
import { test } from "node:test";
import { fechaCorta, fechaLarga, numero } from "../src/lib/formato.ts";
import { textoFalta, textoRiesgo, trazoCita, trazoEstado } from "../src/lib/textos.ts";
import { esVisible } from "../src/lib/visibilidad.ts";

test("solo lo publicado se ve, salvo que se pidan borradores; lo retirado nunca", () => {
  assert.deepEqual((["publicado", "borrador", "retirado"] as const).map((e) => esVisible(e, false)), [true, false, false]);
  assert.deepEqual((["publicado", "borrador", "retirado"] as const).map((e) => esVisible(e, true)), [true, true, false]);
});

test("fechas completas e incompletas", () => {
  assert.equal(fechaLarga("2025-09-04"), "4 de setiembre de 2025");
  assert.equal(fechaLarga("2026-06"), "junio de 2026");
  assert.equal(fechaLarga("2018"), "2018");
  assert.equal(fechaCorta("2025-09-04"), "4 set");
});

test("miles con espacio duro desde cinco cifras", () => {
  assert.deepEqual([1714, 44000, 15000000].map(numero), ["1714", "44\u00a0000", "15\u00a0000\u00a0000"]);
});

test("el riesgo no confirmado se llama potencial", () => {
  assert.equal(textoRiesgo({ confirmado: null, potencial: "muy_alto" }), "Riesgo potencial muy alto");
  assert.equal(textoRiesgo({ confirmado: "medio", potencial: "alto" }), "Riesgo medio, potencial alto");
  assert.equal(textoRiesgo({ confirmado: null, potencial: null }), "Riesgo sin evaluar");
});

test("la advertencia dice quién falta y a qué fecha", () => {
  const base = { estado: "reportado", fecha: "2027-01-01" };
  assert.equal(
    textoFalta({ ...base, falta_confirmar: ["entidad", "autoridad"] }),
    "Sin confirmación de la entidad ni de una autoridad al 1 de enero de 2027",
  );
  assert.equal(textoFalta(base), null);
});

test("el trazo no presenta como firme lo que no está confirmado", () => {
  assert.equal(trazoEstado("afirmado_por_atacante"), "punteado");
  assert.equal(trazoEstado("no_confirmado"), "discontinuo");
  assert.equal(trazoCita("entidad", "niega"), "doble");
  assert.equal(trazoCita("prensa", "afirma"), "discontinuo");
});
