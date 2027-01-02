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

/** Qué cambió en una ficha y cuándo, sin repetir lo que decía antes. */
export function historial(b: Brecha): { fecha: string; texto: string }[] {
  return [
    ...(b.correcciones ?? []).map((c) => ({ fecha: c.fecha, texto: c.cambio })),
    ...(b.descargos ?? []).map((d) => ({ fecha: d.fecha, texto: "Se incorporó el descargo de la entidad." })),
    { fecha: b.verificacion.fecha, texto: "Se revisaron las fuentes y el estado del caso." },
  ].sort((a, c) => c.fecha.localeCompare(a.fecha));
}

/** Último día en que la ficha cambió o se revisó. */
export const actualizada = (b: Brecha): string =>
  historial(b)[0]!.fecha;
