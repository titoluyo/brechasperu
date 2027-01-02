import { absoluta } from "../config.ts";
import { guias } from "../lib/guias.ts";
import { actualizada } from "../lib/novedades.ts";
import { casos, historiales } from "../lib/registro.ts";

const paginas: [ruta: string, fecha?: string][] = [
  ...["/", "/brechas/", "/sin-aclarar/", "/mis-entidades/", "/guias/", "/solicitud/", "/criterios/", "/puntajes/", "/rectificacion/", "/correcciones/", "/legal/"].map((r): [string] => [r]),
  ...guias.map((g): [string] => [`/guia/${g.slug}/`]),
  ...casos.map(({ ficha }): [string, string] => [`/brecha/${ficha.id}/`, actualizada(ficha)]),
  ...historiales.map((h): [string] => [`/entidad/${h.entidad.slug}/`]),
];

export const GET = () => new Response(`<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${paginas.map(([ruta, fecha]) => `<url><loc>${absoluta(ruta)}</loc>${fecha ? `<lastmod>${fecha}</lastmod>` : ""}</url>`).join("\n")}
</urlset>
`, { headers: { "Content-Type": "application/xml; charset=utf-8" } });
