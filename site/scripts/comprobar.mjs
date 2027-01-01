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

// Una entidad solo tiene página si aparece en algún caso visible.
const visibles = fichas.filter((b) => b.estado_editorial === "publicado" || (borradores && b.estado_editorial === "borrador"));
const conCasos = new Set(visibles.flatMap((b) => [b.entidad, ...(b.entidades_relacionadas ?? []).map((r) => r.entidad)]));
const hay = (dir) => (existsSync(join(carpeta, dir)) ? readdirSync(join(carpeta, dir)).sort().join() : "");
if (hay("entidad") !== [...conCasos].sort().join()) fallas.push("las páginas de entidad no coinciden con los casos visibles");
if (hay("brecha") !== visibles.map((b) => b.id).sort().join()) fallas.push("las fichas no coinciden con los casos visibles");

const paginas = archivos.filter((f) => f.endsWith(".html"));
if (!paginas.length) fallas.push("no hay páginas");
for (const f of paginas) {
  const html = readFileSync(f, "utf8");
  if ((html.match(/<h1[\s>]/g) ?? []).length !== 1) fallas.push(`${f}: debe tener un solo h1`);
  if (!html.includes('name="robots" content="noindex')) fallas.push(`${f}: falta noindex`);
  // Lo bloquearía la política de seguridad de _headers, o avisaría a un tercero de la visita.
  if (/<style|<script(?![^>]*\ssrc="\/)|\sstyle=/.test(html)) fallas.push(`${f}: estilo o script en línea`);
  if (/<(?:link|img|iframe|source)[^>]+(?:href|src)="(?:https?:)?\/\//.test(html)) fallas.push(`${f}: recurso de otro dominio`);
  for (const [, ruta] of html.matchAll(/(?:href|src)="(\/[^"#?]*)/g)) {
    if (!existsSync(join(carpeta, ruta.endsWith("/") ? `${ruta}index.html` : ruta))) fallas.push(`${f}: enlace roto a ${ruta}`);
  }
}

// Los datos de una ficha enlazan a la cita que los sostiene.
for (const f of paginas) {
  const html = readFileSync(f, "utf8");
  const ids = [...html.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1]);
  if (new Set(ids).size !== ids.length) fallas.push(`${f}: id repetido`);
  for (const [, ancla] of html.matchAll(/href="#([^"]+)"/g)) if (!ids.includes(ancla)) fallas.push(`${f}: ancla rota a #${ancla}`);
}

if (fallas.length) {
  console.error(fallas.map((x) => `ERROR  ${x}`).join("\n"));
  process.exit(1);
}
console.log(`${carpeta}: ${paginas.length} páginas, ${fichas.length} fichas comprobadas, sin fallas`);
