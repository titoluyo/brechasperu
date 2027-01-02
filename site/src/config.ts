// Lo que decide quien publica el sitio. Lo que está en null falta definirlo.
// El responsable y el contacto llegan de variables de GitHub Actions: el repositorio es público y su
// historial conservaría para siempre una dirección que después cambie.
const { SITIO_RESPONSABLE, SITIO_DIRECCION, SITIO_CONTACTO } = process.env;
const limpio = (s: string | undefined): string | null => s?.trim() || null;
const nombre = limpio(SITIO_RESPONSABLE);
const direccion = limpio(SITIO_DIRECCION);

export interface Config {
  /** Dirección definitiva, con https y sin barra final. */
  url: string | null;
  /** La Ley 26775, art. 2, pide mostrar el nombre de quien dirige el medio y su dirección. */
  responsable: { nombre: string; direccion: string } | null;
  /** Correo para descargos y rectificaciones. */
  contacto: string | null;
  /** Días para acusar recibo y para responder una rectificación. */
  plazos: { acuse: number; respuesta: number };
  /** true permite que los buscadores indexen el sitio. También hay que quitar X-Robots-Tag del bloque «/*» de public/_headers. */
  lanzado: boolean;
}

export const config: Config = {
  url: "https://brechas.org.pe",
  responsable: nombre && direccion ? { nombre, direccion } : null,
  contacto: limpio(SITIO_CONTACTO),
  plazos: { acuse: 2, respuesta: 7 },
  lanzado: false,
};

/** Lo que falta para poder lanzar. Si `lanzado` es true y falta algo, no se despliega. */
export function faltantes(c: Config): string[] {
  return [
    !/^https:\/\/[^/]+$/.test(c.url ?? "") && "url",
    !(c.responsable?.nombre.trim() && c.responsable.direccion.trim()) && "responsable",
    !/^\S+@\S+\.\S+$/.test(c.contacto ?? "") && "contacto",
  ].filter((x) => x !== false);
}

// «.invalid» nunca resuelve: un enlace absoluto de prueba no puede llevar al sitio de otra persona.
export const base = config.url ?? "https://brechasperu.invalid";
export const absoluta = (ruta: string): string => new URL(ruta, base).href;
