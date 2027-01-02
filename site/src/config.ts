// Lo que decide quien publica el sitio. Lo que está en null falta definirlo.
// El titular y el contacto llegan de variables de GitHub Actions, para no dejarlos en el historial.
const { SITIO_RESPONSABLE, SITIO_DIRECCION, SITIO_CONTACTO } = process.env;
const limpio = (s: string | undefined): string | null => s?.trim() || null;

export interface Config {
  /** Dirección definitiva, con https y sin barra final. */
  url: string | null;
  /** Quién publica: el nombre del proyecto o, si se constituye, su razón social y RUC. Nunca una persona ni su domicilio. */
  titular: { nombre: string; direccion: string | null };
  /** Correo para descargos y rectificaciones. Debe ser del dominio del sitio. */
  contacto: string | null;
  /** Rectificación: horas para acusar recibo, horas en que se suele publicar y días como máximo. */
  plazos: { acuse: number; habitual: number; maximo: number };
  /** true permite que los buscadores indexen el sitio. También hay que quitar X-Robots-Tag del bloque «/*» de public/_headers. */
  lanzado: boolean;
}

export const config: Config = {
  url: "https://brechas.org.pe",
  titular: { nombre: limpio(SITIO_RESPONSABLE) ?? "brechasperu", direccion: limpio(SITIO_DIRECCION) },
  contacto: limpio(SITIO_CONTACTO),
  plazos: { acuse: 48, habitual: 72, maximo: 7 },
  lanzado: false,
};

/** Lo que falta para poder lanzar. Si `lanzado` es true y falta algo, no se despliega. */
export function faltantes(c: Config, repositorioPrivado: boolean): string[] {
  const dominio = /^https:\/\/([^/]+)$/.exec(c.url ?? "")?.[1];
  return [
    !dominio && "url",
    !(dominio && /^[^\s@]+@[^\s@]+$/.test(c.contacto ?? "") && c.contacto!.endsWith(`@${dominio}`)) && "contacto del dominio",
    !repositorioPrivado && "repositorio privado",
  ].filter((x) => x !== false);
}

// «.invalid» nunca resuelve: un enlace absoluto de prueba no puede llevar al sitio de otra persona.
export const base = config.url ?? "https://brechasperu.invalid";
export const absoluta = (ruta: string): string => new URL(ruta, base).href;
