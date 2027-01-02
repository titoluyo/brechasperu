import assert from "node:assert/strict";
import { test } from "node:test";
import { iniciales, diasEntre, fechaCorta, fechaLarga, numero } from "../src/lib/formato.ts";
import { masGraves, declaracionEntidad, textoAclaracion, textoFalta, textoRiesgo, textoRiesgoCorto, trazoCita, trazoDato, trazoEstado } from "../src/lib/textos.ts";
import { esVisible } from "../src/lib/visibilidad.ts";

test("solo lo publicado se ve, salvo que se pidan borradores; lo retirado nunca", () => {
  assert.deepEqual((["publicado", "borrador", "retirado"] as const).map((e) => esVisible(e, false)), [true, false, false]);
  assert.deepEqual((["publicado", "borrador", "retirado"] as const).map((e) => esVisible(e, true)), [true, true, false]);
});

test("fechas completas e incompletas", () => {
  assert.equal(fechaLarga("2025-09-04"), "4 de setiembre de 2025");
  assert.equal(fechaLarga("2026-06"), "junio de 2026");
  assert.equal(fechaLarga("2018"), "2018");
  assert.equal(fechaCorta("2025-09-04"), "4 set 2025");
  assert.equal(diasEntre("2026-10-07", "2026-10-13"), 6);
  assert.equal(diasEntre("2018", "2019-12-03"), null);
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

test("la aclaración dice qué recogen las fuentes, sin afirmar que la entidad calló", () => {
  type Args = Parameters<typeof textoAclaracion>[0];
  const caso = (citas: [string, string][], falta = true) => ({
    verificacion: { estado: "reportado", fecha: "2027-01-01", ...(falta && { falta_confirmar: ["entidad", "autoridad"] }) },
    fuentes: [{ citas: citas.map(([rol, postura]) => ({ emisor: { rol }, postura })) }],
  }) as unknown as Args;
  const texto = (...citas: [string, string][]) => textoAclaracion(caso(citas)) ?? "";
  assert.equal(texto(["atacante", "afirma"]), "Al 1 de enero de 2027, las fuentes citadas no recogen que la entidad haya confirmado ni descartado lo informado.");
  assert.match(texto(["autoridad", "niega"]), /^Al 1 de enero/);
  assert.match(texto(["entidad", "contexto"]), /^La entidad se pronunció, pero/);
  assert.match(texto(["entidad", "contexto"], ["entidad", "niega"]), /^La entidad niega lo informado/);
  assert.match(texto(["entidad", "afirma"], ["entidad", "niega"]), /versiones distintas/);
  assert.equal(textoAclaracion(caso([["entidad", "afirma"]], false)), null);
});

test("la declaración de la entidad se muestra con sus palabras si las hay", () => {
  type Args = Parameters<typeof declaracionEntidad>[0];
  const cita = (rol: string, postura: string, tipo: string, texto: string) => ({ emisor: { rol }, postura, tipo, texto });
  const de = (...citas: ReturnType<typeof cita>[]) => declaracionEntidad({ fuentes: [{ citas }] } as unknown as Args)?.cita.texto ?? null;
  assert.equal(de(cita("entidad", "niega", "parafrasis", "a"), cita("entidad", "niega", "textual", "b")), "b");
  assert.equal(de(cita("entidad", "niega", "parafrasis", "a")), "a");
  assert.equal(de(cita("autoridad", "niega", "textual", "a"), cita("entidad", "contexto", "textual", "b")), null);
});

test("el trazo no presenta como firme lo que no está confirmado", () => {
  assert.equal(trazoEstado("afirmado_por_atacante"), "punteado");
  assert.equal(trazoEstado("no_confirmado"), "discontinuo");
  assert.equal(trazoCita("entidad", "niega"), "doble");
  assert.equal(trazoCita("prensa", "afirma"), "discontinuo");
});

test("un dato usa su mejor respaldo", () => {
  assert.equal(trazoDato(["atacante"]), "punteado");
  assert.equal(trazoDato(["atacante", "prensa"]), "discontinuo");
  assert.equal(trazoDato(["prensa", "entidad"]), "firme");
});

test("los datos más graves son todos los del nivel más alto", () => {
  const tipos = [{ riesgo: "alto" }, { riesgo: "bajo" }, { riesgo: "alto" }] as const;
  assert.equal(masGraves(tipos).length, 2);
});

test("la etiqueta corta del riesgo conserva lo potencial", () => {
  assert.equal(textoRiesgoCorto({ confirmado: "alto", potencial: null }), "Alto");
  assert.equal(textoRiesgoCorto({ confirmado: null, potencial: "muy_alto" }), "Potencial muy alto");
  assert.equal(textoRiesgoCorto({ confirmado: "medio", potencial: "alto" }), "Medio, potencial alto");
  assert.equal(textoRiesgoCorto({ confirmado: null, potencial: null }), "Sin evaluar");
});

test("las iniciales de una entidad omiten artículos y preposiciones", () => {
  assert.equal(iniciales("Banco de la Nación"), "BN");
  assert.equal(iniciales("Interbank"), "IN");
  assert.equal(iniciales("Universidad Peruana de Ciencias Aplicadas (UPC)"), "UP");
  assert.equal(iniciales("Órgano y Ética"), "ÓÉ");
});
