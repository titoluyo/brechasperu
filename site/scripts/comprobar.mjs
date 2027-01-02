// Revisa el sitio ya construido. Uso: node scripts/comprobar.mjs <carpeta> [--borradores]
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join, relative } from "node:path";
import { parse } from "yaml";
import { base, config } from "../src/config.ts";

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
if (hay("registro").replace(/,?index\.html/, "") !== visibles.map((b) => b.id).sort().join()) fallas.push("las fichas no coinciden con los casos visibles");

const paginas = archivos.filter((f) => f.endsWith(".html"));
const ruta = (f) => `/${relative(carpeta, f).replace(/index\.html$/, "")}`;

// Lo que solo afirma un atacante no se ofrece a los buscadores, ni las páginas que solo listan eso.
const estado = (b) => b.verificacion.estado;
const reclamos = visibles.filter((b) => estado(b) === "afirmado_por_atacante");
const conOtros = new Set(visibles.filter((b) => !reclamos.includes(b)).flatMap((b) => [b.entidad, ...(b.entidades_relacionadas ?? []).map((r) => r.entidad)]));
const aisladas = new Set(["/sin-aclarar/", ...reclamos.map((b) => `/registro/${b.id}/`), ...[...conCasos].filter((e) => !conOtros.has(e)).map((e) => `/entidad/${e}/`)]);
const abierto = (archivo) => texto(readFileSync(join(carpeta, archivo), "utf8"));
for (const b of visibles) {
  const html = abierto(`registro/${b.id}/index.html`);
  const [titulo, h1] = ["title", "h1"].map((e) => new RegExp(`<${e}[^>]*>([^<]*)`).exec(html)?.[1] ?? "");
  if (estado(b) === "desmentido") {
    if (![titulo, h1].every((t) => /^[^,;:()]{2,80}? desmiente /.test(t))) fallas.push(`${b.id}: el título debe abrir con el desmentido`);
    if (!(html.indexOf("Lo que declaró la entidad") > 0 && html.indexOf("Lo que declaró la entidad") < html.indexOf('id="que-paso"'))) fallas.push(`${b.id}: la declaración de la entidad debe ir antes del resumen`);
  }
  if (reclamos.includes(b)) {
    if (/brecha/i.test(titulo + h1)) fallas.push(`${b.id}: el título no puede decir «brecha»`);
    if (!html.includes("Reporte en prensa sobre presunto reclamo no verificado")) fallas.push(`${b.id}: falta la etiqueta de reclamo no verificado`);
  }
  // El registro y los desmentidos no se mezclan, y los reclamos solo salen en su lista.
  const lugar = reclamos.includes(b) ? "sin-aclarar" : estado(b) === "desmentido" ? "desmentidos" : "registro";
  for (const l of ["registro", "desmentidos", "index", "rss"]) {
    const esta = abierto(l === "index" ? "index.html" : l === "rss" ? "rss.xml" : `${l}/index.html`).includes(`/registro/${b.id}/`);
    if (esta && l !== lugar && !(l === "rss" && !reclamos.includes(b)) && !(l === "index" && lugar === "registro")) fallas.push(`${b.id}: no debería estar en ${l}`);
    if (!esta && l === lugar) fallas.push(`${b.id}: falta en ${l}`);
  }
}

if (!paginas.length) fallas.push("no hay páginas");
for (const f of paginas) {
  const html = readFileSync(f, "utf8");
  if (/"\/(?:brechas?|puntajes)\//.test(html)) fallas.push(`${f}: ruta antigua`);
  // El repositorio lleva el nombre de su dueño: el sitio no lo enlaza.
  if (html.includes("github.com")) fallas.push(`${f}: enlace a GitHub`);
  for (const t of ["Registro documental de noticias públicas", `mailto:${config.contacto}`, 'href="/legal/"', 'href="/criterios/"', 'href="/rectificacion/"']) if (!html.includes(t)) fallas.push(`${f}: falta «${t}» en el pie`);
  if (html.includes("[tudominio]")) fallas.push(`${f}: falta poner el dominio`);
  if ((html.match(/<h1[\s>]/g) ?? []).length !== 1) fallas.push(`${f}: debe tener un solo h1`);
  const indexable = config.lanzado && !borradores && !f.endsWith("404.html") && !aisladas.has(ruta(f));
  if (html.includes('name="robots" content="noindex') === indexable) fallas.push(`${f}: ${indexable ? "sobra" : "falta"} noindex`);
  // Lo bloquearía la política de seguridad de _headers, o avisaría a un tercero de la visita.
  // Los datos estructurados no se ejecutan: la política no los alcanza.
  if (/<style|<script(?![^>]*\ssrc="\/)(?! type="application\/ld\+json">)|\sstyle=/.test(html)) fallas.push(`${f}: estilo o script en línea`);
  if (/<(?:link(?! rel="canonical")|img|iframe|source)[^>]+(?:href|src)="(?:https?:)?\/\//.test(html)) fallas.push(`${f}: recurso de otro dominio`);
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

for (const f of paginas) {
  for (const [, json] of readFileSync(f, "utf8").matchAll(/<script type="application\/ld\+json">(.*?)<\/script>/gs)) {
    try { JSON.parse(json); } catch { fallas.push(`${f}: datos estructurados ilegibles`); }
  }
}

// Las direcciones del RSS y del mapa del sitio existen, y el mapa no olvida ninguna página.
const rutasDe = (archivo, etiqueta) =>
  [...readFileSync(join(carpeta, archivo), "utf8").matchAll(new RegExp(`<${etiqueta}>([^<]+)`, "g"))].map(([, url]) => {
    if (!url.startsWith(`${base}/`)) fallas.push(`${archivo}: ${url} no es de este sitio`);
    return url.slice(base.length);
  });
const mapa = rutasDe("sitemap.xml", "loc");
for (const ruta of [...mapa, ...rutasDe("rss.xml", "link")]) if (!existsSync(join(carpeta, ruta, "index.html"))) fallas.push(`RSS o mapa del sitio: no existe ${ruta}`);
const indexables = paginas.map(ruta).filter((r) => !["/404.html", "/sistema/"].includes(r) && !aisladas.has(r));
if (indexables.sort().join() !== mapa.toSorted().join()) fallas.push("el mapa del sitio no coincide con las páginas");

// Solo cuenta el bloque general: el de pages.dev lleva la etiqueta siempre.
const general = readFileSync(join(carpeta, "_headers"), "utf8").split(/\n(?=\S)/).find((b) => b.startsWith("/*\n")) ?? "";
if (config.lanzado === general.includes("X-Robots-Tag")) {
  fallas.push("X-Robots-Tag en public/_headers no coincide con «lanzado» en src/config.ts");
}

if (fallas.length) {
  console.error(fallas.map((x) => `ERROR  ${x}`).join("\n"));
  process.exit(1);
}
console.log(`${carpeta}: ${paginas.length} páginas, ${fichas.length} fichas comprobadas, sin fallas`);
