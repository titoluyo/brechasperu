const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre", "octubre", "noviembre", "diciembre"];

/** Acepta fechas incompletas: «2018», «2026-06» o «2026-06-03». */
export function fechaLarga(fecha: string): string {
  const [anio, mes, dia] = fecha.split("-");
  if (!mes) return anio!;
  const nombre = MESES[Number(mes) - 1];
  return dia ? `${Number(dia)} de ${nombre} de ${anio}` : `${nombre} de ${anio}`;
}

export function fechaCorta(fecha: string): string {
  const [anio, mes, dia] = fecha.split("-");
  if (!mes) return anio!;
  const nombre = MESES[Number(mes) - 1]!.slice(0, 3);
  return dia ? `${Number(dia)} ${nombre} ${anio}` : `${nombre} ${anio}`;
}

/** Días entre dos fechas completas; null si alguna falta o es parcial. */
export function diasEntre(desde: string | null | undefined, hasta: string | null | undefined): number | null {
  if (desde?.length !== 10 || hasta?.length !== 10) return null;
  return Math.round((Date.parse(hasta) - Date.parse(desde)) / 86_400_000);
}

/** Espacio duro entre miles desde cinco cifras, como en las fichas. */
export function numero(n: number): string {
  const s = String(n);
  return s.length < 5 ? s : s.replace(/\B(?=(\d{3})+$)/g, "\u00a0");
}

const VACIAS = new Set(["de", "del", "la", "las", "los", "el", "y", "e", "en", "para", "por"]);

/** Dos letras para identificar a una entidad sin usar su logotipo. Una sigla entre paréntesis manda. */
export function iniciales(nombre: string): string {
  const sigla = /\(([^)\s]+)\)/.exec(nombre)?.[1];
  const palabras = (sigla ?? nombre).split(/[\s/–-]+/).filter((p) => /^[\p{L}\d]/u.test(p) && !VACIAS.has(p.toLowerCase()));
  const letras = palabras.length > 1 ? palabras[0]![0]! + palabras[1]![0]! : (palabras[0] ?? nombre).slice(0, 2);
  return letras.toUpperCase();
}
