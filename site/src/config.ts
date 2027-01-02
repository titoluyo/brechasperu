// Lo que decide quien publica el sitio. Lo que está en null falta definirlo.
// El titular llega de variables de GitHub Actions, para no dejarlo en el historial.
const { SITIO_RESPONSABLE, SITIO_DIRECCION, SITIO_CONTACTO } = process.env;
const limpio = (s: string | undefined): string | null => s?.trim() || null;

export interface Config {
  /** Dirección definitiva, con https y sin barra final. */
  url: string | null;
  /** Quién publica: el nombre del proyecto o, si se constituye, su razón social y RUC. Nunca una persona ni su domicilio. */
  titular: { nombre: string; direccion: string | null };
  /** Correo para descargos y rectificaciones. Debe ser del dominio del sitio. */
  contacto: string;
  /** La variable SITIO_CONTACTO repite esa dirección cuando ya se creó y se probó. Hasta entonces no se puede lanzar. */
  correoActivo: boolean;
  /** Rectificación: horas para acusar recibo, horas en que se suele publicar y días como máximo. */
  plazos: { acuse: number; habitual: number; maximo: number };
  /** true permite que los buscadores indexen el sitio. También hay que quitar X-Robots-Tag del bloque «/*» de public/_headers. */
  lanzado: boolean;
}

const contacto = "rectificacion@brechas.org.pe";

export const config: Config = {
  url: "https://brechas.org.pe",
  titular: { nombre: limpio(SITIO_RESPONSABLE) ?? "brechasperu", direccion: limpio(SITIO_DIRECCION) },
  contacto,
  correoActivo: limpio(SITIO_CONTACTO)?.toLowerCase() === contacto,
  plazos: { acuse: 48, habitual: 72, maximo: 7 },
  lanzado: false,
};

/** Lo que falta para poder lanzar. Si `lanzado` es true y falta algo, no se despliega. */
export function faltantes(c: Config, repositorioPrivado: boolean): string[] {
  const dominio = /^https:\/\/([^/]+)$/.exec(c.url ?? "")?.[1];
  return [
    !dominio && "url",
    !(dominio && /^[^\s@]+@[^\s@]+$/.test(c.contacto) && c.contacto.endsWith(`@${dominio}`)) && "contacto del dominio",
    !c.correoActivo && "correo activo (SITIO_CONTACTO)",
    !repositorioPrivado && "repositorio privado",
  ].filter((x) => x !== false);
}

// «.invalid» nunca resuelve: un enlace absoluto de prueba no puede llevar al sitio de otra persona.
export const base = config.url ?? "https://brechasperu.invalid";
export const absoluta = (ruta: string): string => new URL(ruta, base).href;
