// Filtros del listado. Corren en el navegador y su estado va en el fragmento de la dirección (#…),
// que se puede compartir y nunca se envía al servidor.
export const CLAVES = ["anio", "riesgo", "verificacion", "sector", "dato", "tipo"] as const;
export type Clave = (typeof CLAVES)[number];
export type Filtro = Partial<Record<Clave | "q" | "orden", string>>;
export type Fila = Record<Clave, readonly string[]> & { texto: string };

export const normalizar = (s: string): string =>
  s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();

/** `fila.texto` debe llegar normalizado. Cada palabra buscada debe aparecer. */
export function coincide(fila: Fila, filtro: Filtro): boolean {
  return (
    CLAVES.every((k) => !filtro[k] || fila[k].includes(filtro[k])) &&
    normalizar(filtro.q ?? "").split(/\s+/).every((palabra) => fila.texto.includes(palabra))
  );
}

/** null si el fragmento no es un filtro, como el ancla «#contenido». */
export function leerFragmento(fragmento: string): Filtro | null {
  const s = fragmento.replace(/^#/, "");
  if (s && !s.includes("=")) return null;
  const validas: readonly string[] = [...CLAVES, "q", "orden"];
  return Object.fromEntries([...new URLSearchParams(s)].filter(([k, v]) => v && validas.includes(k)));
}

export function escribirFragmento(filtro: Filtro): string {
  const s = new URLSearchParams(Object.entries(filtro).filter(([, v]) => v)).toString();
  return s && `#${s}`;
}
