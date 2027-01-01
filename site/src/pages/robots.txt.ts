import { absoluta, config } from "../config.ts";

// Antes del lanzamiento no se cierra el paso: un buscador que no puede leer la página tampoco ve su «noindex».
export const GET = () => new Response(`User-agent: *\nAllow: /\n${config.lanzado ? `\nSitemap: ${absoluta("/sitemap.xml")}\n` : ""}`);
