// Cruce de «Mis entidades». Corre en el navegador: la lista elegida no sale de ahí.

export interface CasoCruce {
  id: string;
  /** Entidades cuyos datos se habrían expuesto en el caso. */
  entidades: readonly string[];
  tipos: readonly string[];
  desmentido: boolean;
}

/** Roles que implican datos de esa otra entidad. Un proveedor o una matriz no lo implican. */
export const ROLES_CON_DATOS: readonly string[] = ["titular_base", "coafectada"];

/** Datos que identifican a una sola persona y por eso sirven para unir registros de casos distintos. */
export const IDENTIFICADORES: readonly string[] = ["dni", "carne_extranjeria", "telefono", "correo"];

export interface Cruce {
  casos: string[];
  /** Casos en los que aparece cada tipo de dato, sin contar los desmentidos. */
  tipos: Map<string, string[]>;
  /** Identificadores presentes en dos casos o más. */
  unen: string[];
}

export function cruzar(casos: readonly CasoCruce[], elegidas: ReadonlySet<string>): Cruce {
  const mios = casos.filter((c) => c.entidades.some((e) => elegidas.has(e)));
  const tipos = new Map<string, string[]>();
  for (const c of mios) if (!c.desmentido) for (const t of new Set(c.tipos)) tipos.set(t, [...(tipos.get(t) ?? []), c.id]);
  return { casos: mios.map((c) => c.id), tipos, unen: IDENTIFICADORES.filter((t) => (tipos.get(t)?.length ?? 0) > 1) };
}

/** Lo guardado puede estar dañado o nombrar entidades que ya no se muestran. */
export function leerLista(texto: string | null, validas: ReadonlySet<string>): Set<string> {
  try {
    const lista: unknown = JSON.parse(texto ?? "[]");
    return new Set(Array.isArray(lista) ? lista.filter((x): x is string => typeof x === "string" && validas.has(x)) : []);
  } catch {
    return new Set();
  }
}

// La entidad viaja en el fragmento, que el navegador no envía al servidor.
export const enlaceAgregar = (slug: string): string => `/mis-entidades/#agregar=${slug}`;
export const porAgregar = (fragmento: string): string | null => new URLSearchParams(fragmento.replace(/^#/, "")).get("agregar");

export function resumen(entidades: number, casos: number, tipos: number): string {
  if (!entidades) return "No has elegido ninguna entidad.";
  const n = (x: number, uno: string, varios: string) => `${x} ${x === 1 ? uno : varios}`;
  return `${n(entidades, "entidad elegida", "entidades elegidas")}: ${n(casos, "caso", "casos")} y ${n(tipos, "tipo de dato", "tipos de dato")}.`;
}
