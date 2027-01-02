import assert from "node:assert/strict";
import { test } from "node:test";
import { config, faltantes, type Config } from "../src/config.ts";
import type { Brecha } from "../src/generado/contrato.ts";
import { actualizada, novedades } from "../src/lib/novedades.ts";
import { escaparXml, fechaRss, jsonSeguro } from "../src/lib/xml.ts";

const lista: Config = {
  url: "https://ejemplo.pe", responsable: { nombre: "Nombre", direccion: "Calle 1" }, contacto: "a@ejemplo.pe", plazos: { acuse: 2, respuesta: 7 }, lanzado: true,
};

test("no se puede lanzar sin dirección, responsable ni contacto", () => {
  assert.deepEqual(faltantes(lista), []);
  assert.deepEqual(faltantes({ ...lista, url: null, responsable: null, contacto: null }), ["url", "responsable", "contacto"]);
  assert.deepEqual(faltantes({ ...lista, url: "http://ejemplo.pe", responsable: { nombre: "Nombre", direccion: " " } }), ["url", "responsable"]);
  assert.ok(!config.lanzado || process.env.SITIO_DESPLIEGUE !== "1" || faltantes(config).length === 0);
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
