// Lo que cambia después de publicar: correcciones y retiros.
import type { Brecha } from "../generado/contrato.ts";

export interface Novedad { fecha: string; texto: string; caso: { id: string; titulo: string } | null }

/** De lo retirado solo sale la fecha y el motivo: nombrar el caso repetiría la acusación. */
export function novedades(visibles: readonly Brecha[], retiradas: readonly Brecha[]): Novedad[] {
  return [
    ...visibles.flatMap((b) => (b.correcciones ?? []).map((c) => ({ fecha: c.fecha, texto: c.cambio, caso: { id: b.id, titulo: b.titulo } }))),
    ...retiradas.flatMap((b) => (b.retiro ? [{ fecha: b.retiro.fecha, texto: b.retiro.motivo, caso: null }] : [])),
  ].sort((a, b) => b.fecha.localeCompare(a.fecha));
}

/** Último día en que la ficha cambió o se revisó. */
export const actualizada = (b: Brecha): string =>
  [b.verificacion.fecha, ...(b.correcciones ?? []).map((c) => c.fecha)].sort().at(-1)!;
