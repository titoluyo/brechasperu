import assert from "node:assert/strict";
import { test } from "node:test";
import { faltantes, type Config } from "../src/config.ts";
import type { Brecha } from "../src/generado/contrato.ts";
import { actualizada, historial, novedades } from "../src/lib/novedades.ts";
import { escaparXml, fechaRss, jsonSeguro } from "../src/lib/xml.ts";

const lista: Config = {
  url: "https://ejemplo.pe", titular: { nombre: "proyecto", direccion: null }, contacto: "a@ejemplo.pe", correoActivo: true, plazos: { acuse: 48, habitual: 72, maximo: 7 }, lanzado: true,
};

test("no se puede lanzar sin dirección, correo activo del dominio ni repositorio privado", () => {
  assert.deepEqual(faltantes(lista, true), []);
  assert.deepEqual(faltantes(lista, false), ["repositorio privado"]);
  assert.deepEqual(faltantes({ ...lista, url: null, correoActivo: false }, true), ["url", "contacto del dominio", "correo activo (SITIO_CONTACTO)"]);
  for (const contacto of ["persona@correo.pe", "a@otro-ejemplo.pe", "@ejemplo.pe"]) assert.deepEqual(faltantes({ ...lista, contacto }, true), ["contacto del dominio"]);
});

test("el historial dice qué cambió, del más reciente al más antiguo", () => {
  const b = ficha({ correcciones: [{ fecha: "2026-03-01", cambio: "Cifra actualizada." }], descargos: [{ fecha: "2026-04-01", texto: "x" }] });
  assert.deepEqual(historial(b).map((h) => h.fecha), ["2026-04-01", "2026-03-01", "2026-02-01"]);
  assert.equal(historial(ficha({})).length, 1);
});

const ficha = (datos: object) => ({ id: "x-2026-01-01", titulo: "Caso X", verificacion: { estado: "reportado", fecha: "2026-02-01" }, ...datos }) as unknown as Brecha;

test("las correcciones nombran el caso; los retiros, no", () => {
  const cambios = novedades(
    [ficha({ correcciones: [{ fecha: "2026-03-01", cambio: "Cifra corregida." }] }), ficha({})],
    [ficha({ titulo: "Secreto", retiro: { fecha: "2026-04-01", motivo: "Era falso." } })],
  );
  assert.deepEqual(cambios, [
    { fecha: "2026-04-01", texto: "Era falso.", caso: null },
    { fecha: "2026-03-01", texto: "Cifra corregida.", caso: { id: "x-2026-01-01", titulo: "Caso X" } },
  ]);
});

test("la fecha de actualización es la más reciente", () => {
  assert.equal(actualizada(ficha({})), "2026-02-01");
  assert.equal(actualizada(ficha({ correcciones: [{ fecha: "2026-03-01", cambio: "" }, { fecha: "2026-01-05", cambio: "" }] })), "2026-03-01");
});

test("el texto de una ficha no rompe el XML ni el HTML", () => {
  assert.equal(escaparXml('<a> & "b"\u0007'), "&lt;a&gt; &amp; &quot;b&quot;");
  assert.ok(!jsonSeguro({ t: "</script>" }).includes("<"));
  assert.equal(JSON.parse(jsonSeguro({ t: "</script>" })).t, "</script>");
  assert.equal(fechaRss("2026-03-01"), "Sun, 01 Mar 2026 17:00:00 GMT");
});
