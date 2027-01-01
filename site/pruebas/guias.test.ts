import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { parse } from "yaml";
import { guias, guiasPara } from "../src/lib/guias.ts";
import { enlaceSolicitud, entidadDe, redactar, VACIA } from "../src/lib/solicitud.ts";

const { terminos } = parse(readFileSync(new URL("../../data/taxonomias/tipo_dato.yaml", import.meta.url), "utf8")) as { terminos: { id: string }[] };

test("cada tipo de dato tiene exactamente una guía", () => {
  assert.deepEqual(guias.flatMap((g) => g.tipos).sort(), terminos.map((t) => t.id).sort());
  assert.equal(new Set(guias.map((g) => g.slug)).size, guias.length);
});

test("los trámites enlazan a una página oficial", () => {
  for (const g of guias) for (const p of [...g.ahora, ...g.siPaso]) if (p.fuente) assert.match(p.fuente.url, /^https:\/\/www\.gob\.pe\/\d+$/, p.titulo);
});

test("un caso muestra cada guía una sola vez", () => {
  assert.deepEqual(guiasPara(["telefono", "correo", "dni"]).map((g) => g.slug), ["documento-de-identidad", "telefono-y-correo"]);
  assert.deepEqual(guiasPara([]), []);
});

const llena = { ...VACIA, entidad: "Entidad  & Cía", nombre: " Ana Pérez ", numero: "00000000", respuesta: "ana@ejemplo.pe", fecha: "2027-01-01" };

test("la solicitud lleva lo que exige el reglamento", () => {
  const t = redactar(llena);
  for (const parte of ["1 de enero de 2027", "Entidad & Cía", "Ana Pérez", "DNI 00000000", "ana@ejemplo.pe", "artículo 75", "Firma:", "copia de mi documento"]) assert.ok(t.includes(parte), parte);
  assert.ok(!t.includes("["), "no quedan huecos");
  assert.ok(t.includes("incidente de seguridad"));
  assert.ok(!redactar({ ...llena, incidente: false }).includes("incidente"));
  assert.ok(redactar({ ...llena, referencia: "soy cliente" }).includes("Para ubicar mis datos: soy cliente"));
});

test("sin datos, la solicitud muestra qué completar", () => {
  for (const hueco of ["[fecha]", "[nombre de la entidad]", "[tu nombre completo]", "[número]", "[tu correo o dirección]"]) assert.ok(redactar(VACIA).includes(hueco), hueco);
});

test("el nombre de la entidad va y vuelve por el fragmento", () => {
  const enlace = enlaceSolicitud("Cía. Ñ & Hijos #1");
  assert.ok(enlace.startsWith("/solicitud/#entidad="));
  assert.equal(entidadDe(enlace.slice(enlace.indexOf("#"))), "Cía. Ñ & Hijos #1");
  assert.equal(entidadDe(""), "");
});
