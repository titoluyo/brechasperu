import { absoluta } from "../config.ts";
import { fechaLarga } from "../lib/formato.ts";
import { cambios, casos, conBorradores, termino } from "../lib/registro.ts";
import { textoFalta } from "../lib/textos.ts";
import { escaparXml as x, fechaRss } from "../lib/xml.ts";

interface Entrada { titulo: string; enlace: string; id: string; fecha?: string; texto: string }

const entradas: Entrada[] = [
  ...cambios.map((c, i): Entrada => ({
    titulo: c.caso ? `Corrección: ${c.caso.titulo}` : "Retiramos una ficha",
    enlace: absoluta(c.caso ? `/brecha/${c.caso.id}/` : "/correcciones/"),
    id: `correccion:${c.caso?.id ?? "retiro"}:${c.fecha}:${cambios.slice(0, i).filter((o) => o.fecha === c.fecha && o.caso?.id === c.caso?.id).length}`,
    fecha: c.fecha,
    texto: c.texto,
  })),
  // Sin pubDate: la fecha del caso es la de su divulgación, no la de su llegada a este registro.
  ...casos.map(({ ficha }): Entrada => ({
    titulo: `${ficha.titulo} (${termino("verificacion", ficha.verificacion.estado).nombre.toLowerCase()})`,
    enlace: absoluta(`/brecha/${ficha.id}/`),
    id: absoluta(`/brecha/${ficha.id}/`),
    texto: [
      `${termino("verificacion", ficha.verificacion.estado).nombre}.`,
      textoFalta(ficha.verificacion)?.concat("."),
      ficha.resumen.trim(),
      `Divulgado el ${fechaLarga(ficha.fechas.publicacion)}.`,
    ].filter(Boolean).join(" "),
  })),
];

export const GET = () => new Response(`<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
<title>brechasperu${conBorradores ? " (vista previa con borradores)" : ""}</title>
<link>${absoluta("/")}</link>
<atom:link href="${absoluta("/rss.xml")}" rel="self" type="application/rss+xml"/>
<description>Filtraciones de datos reportadas en Perú y correcciones al registro. Cada caso indica quién lo sostiene.</description>
<language>es-pe</language>
${entradas.map((e) => `<item>
<title>${x(e.titulo)}</title>
<link>${x(e.enlace)}</link>
<guid isPermaLink="${e.id === e.enlace}">${x(e.id)}</guid>${e.fecha ? `\n<pubDate>${fechaRss(e.fecha)}</pubDate>` : ""}
<description>${x(e.texto)}</description>
</item>`).join("\n")}
</channel>
</rss>
`, { headers: { "Content-Type": "application/rss+xml; charset=utf-8" } });
