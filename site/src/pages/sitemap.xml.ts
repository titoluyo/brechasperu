import { absoluta } from "../config.ts";
import { guias } from "../lib/guias.ts";
import { actualizada } from "../lib/novedades.ts";
import { casos, historiales, historialAislado, noVerificado } from "../lib/registro.ts";

// Lo que lleva «noindex» propio no se anuncia: /sin-aclarar/, los reclamos no verificados y las entidades que solo tienen esos.
const paginas: [ruta: string, fecha?: string][] = [
  ...["/", "/registro/", "/desmentidos/", "/mis-entidades/", "/guias/", "/solicitud/", "/criterios/", "/rectificacion/", "/correcciones/", "/legal/"].map((r): [string] => [r]),
  ...guias.map((g): [string] => [`/guia/${g.slug}/`]),
  ...casos.filter((c) => !noVerificado(c)).map(({ ficha }): [string, string] => [`/registro/${ficha.id}/`, actualizada(ficha)]),
  ...historiales.filter((h) => !historialAislado(h)).map((h): [string] => [`/entidad/${h.entidad.slug}/`]),
];

export const GET = () => new Response(`<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${paginas.map(([ruta, fecha]) => `<url><loc>${absoluta(ruta)}</loc>${fecha ? `<lastmod>${fecha}</lastmod>` : ""}</url>`).join("\n")}
</urlset>
`, { headers: { "Content-Type": "application/xml; charset=utf-8" } });
