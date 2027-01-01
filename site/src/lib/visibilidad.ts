import type { Brecha } from "../generado/contrato.ts";

/** Lo retirado nunca se muestra; los borradores, solo si se pidieron de forma explícita. */
export function esVisible(estado: Brecha["estado_editorial"], borradores: boolean): boolean {
  return estado === "publicado" || (borradores && estado === "borrador");
}
