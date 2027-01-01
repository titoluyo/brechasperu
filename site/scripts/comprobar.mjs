// Revisa el sitio ya construido. Uso: node scripts/comprobar.mjs <carpeta> [--borradores]
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { parse } from "yaml";

const [carpeta, modo] = process.argv.slice(2);
const borradores = modo === "--borradores";
const datos = new URL("../../data/brechas/", import.meta.url);
const fichas = readdirSync(datos).map((f) => parse(readFileSync(new URL(f, datos), "utf8")));
const texto = (html) => html.replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(n)).replace(/&quot;/g, '"').replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");

const archivos = readdirSync(carpeta, { recursive: true, withFileTypes: true })
  .filter((d) => d.isFile() && /\.(html|xml|json|js|txt)$/.test(d.name))
  .map((d) => join(d.parentPath, d.name));
const todo = archivos.map((f) => texto(readFileSync(f, "utf8"))).join("\n");
const fallas = [];

for (const b of fichas) {
  const esperado = b.estado_editorial === "publicado" || (borradores && b.estado_editorial === "borrador");
  const presente = todo.includes(b.titulo) || todo.includes(b.id);
  if (presente !== esperado) fallas.push(`${b.id} (${b.estado_editorial}): ${presente ? "no debería verse" : "falta"}`);
}

const paginas = archivos.filter((f) => f.endsWith(".html"));
if (!paginas.length) fallas.push("no hay páginas");
for (const f of paginas) {
  const html = readFileSync(f, "utf8");
  if ((html.match(/<h1[\s>]/g) ?? []).length !== 1) fallas.push(`${f}: debe tener un solo h1`);
  if (!html.includes('name="robots" content="noindex')) fallas.push(`${f}: falta noindex`);
  // Lo bloquearía la política de seguridad de _headers, o avisaría a un tercero de la visita.
  if (/<style|<script|\sstyle=/.test(html)) fallas.push(`${f}: estilo o script en línea`);
  if (/<(?:link|img|iframe|source)[^>]+(?:href|src)="(?:https?:)?\/\//.test(html)) fallas.push(`${f}: recurso de otro dominio`);
  for (const [, ruta] of html.matchAll(/(?:href|src)="(\/[^"#?]*)/g)) {
    if (!existsSync(join(carpeta, ruta.endsWith("/") ? `${ruta}index.html` : ruta))) fallas.push(`${f}: enlace roto a ${ruta}`);
  }
}

if (fallas.length) {
  console.error(fallas.map((x) => `ERROR  ${x}`).join("\n"));
  process.exit(1);
}
console.log(`${carpeta}: ${paginas.length} páginas, ${fichas.length} fichas comprobadas, sin fallas`);
