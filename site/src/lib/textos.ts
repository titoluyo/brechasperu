import type { Brecha } from "../generado/contrato.ts";
import { fechaLarga } from "./formato.ts";

export type Nivel = "bajo" | "medio" | "alto" | "muy_alto";
export const NIVELES: readonly Nivel[] = ["bajo", "medio", "alto", "muy_alto"];
export const NOMBRE_NIVEL: Record<Nivel, string> = { bajo: "bajo", medio: "medio", alto: "alto", muy_alto: "muy alto" };

export interface Riesgo { confirmado: Nivel | null; potencial: Nivel | null }

export function textoRiesgo({ confirmado, potencial }: Riesgo): string {
  if (confirmado && potencial) return `Riesgo ${NOMBRE_NIVEL[confirmado]}, potencial ${NOMBRE_NIVEL[potencial]}`;
  if (confirmado) return `Riesgo ${NOMBRE_NIVEL[confirmado]}`;
  if (potencial) return `Riesgo potencial ${NOMBRE_NIVEL[potencial]}`;
  return "Riesgo sin evaluar";
}

/** Para la columna que ya se titula «Riesgo». Lo potencial se sigue diciendo. */
export const textoRiesgoCorto = (riesgo: Riesgo): string =>
  textoRiesgo(riesgo).replace(/^Riesgo /, "").replace(/^./, (l) => l.toUpperCase());

/** Quién falta que confirme y a qué fecha (sección 11.3 del plan). */
export function textoFalta({ falta_confirmar, fecha }: Brecha["verificacion"]): string | null {
  if (!falta_confirmar?.length) return null;
  const quienes = { entidad: "la entidad", autoridad: "una autoridad" };
  const lista = falta_confirmar.map((q) => quienes[q]);
  return `Sin confirmación de ${lista.join(" ni de ")} al ${fechaLarga(fecha)}`;
}

/**
 * Qué dijo la entidad en un caso sin confirmar del todo. Solo cuenta lo que recogen las fuentes citadas:
 * no dice que la entidad calló, porque pudo responder en otro lugar.
 */
export function textoAclaracion({ verificacion, fuentes }: Pick<Brecha, "verificacion" | "fuentes">): string | null {
  if (!verificacion.falta_confirmar?.length) return null;
  const posturas = new Set(fuentes.flatMap((f) => f.citas).filter((c) => c.emisor.rol === "entidad").map((c) => c.postura));
  const fecha = fechaLarga(verificacion.fecha);
  if (posturas.has("afirma") && posturas.has("niega")) return `Las fuentes citadas recogen versiones distintas de la entidad. Al ${fecha}, el caso sigue sin aclararse.`;
  if (posturas.has("niega")) return `La entidad niega lo informado. Al ${fecha}, las fuentes citadas no recogen que una autoridad lo haya confirmado ni descartado.`;
  if (posturas.size) return `La entidad se pronunció, pero al ${fecha} las fuentes citadas no recogen que haya confirmado ni descartado lo informado.`;
  return `Al ${fecha}, las fuentes citadas no recogen que la entidad haya confirmado ni descartado lo informado.`;
}

/** La cita en que la entidad niega el hecho, para mostrarla arriba. Prefiere sus palabras a las del medio. */
export function declaracionEntidad({ fuentes }: Pick<Brecha, "fuentes">) {
  const niega = fuentes.flatMap((nota) => nota.citas.map((cita) => ({ nota, cita }))).filter(({ cita }) => cita.emisor.rol === "entidad" && cita.postura === "niega");
  return niega.find(({ cita }) => cita.tipo === "textual") ?? niega[0] ?? null;
}

/** Cómo se dibuja la línea lateral: quién sostiene lo que se lee. */
export type Trazo = "firme" | "discontinuo" | "punteado" | "doble";

const TRAZO_ESTADO: Record<string, Trazo> = {
  confirmado_entidad: "firme",
  confirmado_autoridad: "firme",
  verificado: "firme",
  afirmado_por_atacante: "punteado",
  desmentido: "doble",
};
export const trazoEstado = (estado: string): Trazo => TRAZO_ESTADO[estado] ?? "discontinuo";

const TRAZO_ROL: Record<string, Trazo> = { entidad: "firme", entidad_relacionada: "firme", autoridad: "firme", atacante: "punteado" };
export const trazoCita = (rol: string, postura: string): Trazo =>
  postura === "niega" ? "doble" : (TRAZO_ROL[rol] ?? "discontinuo");

/** Un dato se dibuja según su mejor respaldo. */
export function trazoDato(roles: readonly string[]): Trazo {
  const trazos = roles.map((r) => trazoCita(r, "afirma"));
  return trazos.find((t) => t === "firme") ?? trazos.find((t) => t === "discontinuo") ?? "punteado";
}

export function masGraves<T extends { riesgo?: Nivel }>(tipos: readonly T[]): T[] {
  const nivel = (t: T) => (t.riesgo ? NIVELES.indexOf(t.riesgo) : -1);
  const maximo = Math.max(...tipos.map(nivel));
  return tipos.filter((t) => nivel(t) === maximo);
}

type Precision = Brecha["afectados"][number]["precision"];
export const textoCifra = (precision: Precision): string =>
  ({ exacta: "", aproximada: "Cerca de ", minimo: "Al menos ", maximo: "Hasta " })[precision ?? "exacta"];

export const NOMBRE_RESPUESTA = {
  comunicado_publico: "Comunicado público",
  aviso_directo_afectados: "Aviso directo a los afectados",
  detalle: "Detalle de lo ocurrido",
  medidas: "Medidas",
  seguimiento: "Informó novedades",
  nego_y_luego_admitio: "Negó el hecho y luego lo admitió",
};
export const VALOR_RESPUESTA = { hecho: "Sí", parcial: "En parte", ausente: "No, a la fecha de la fuente" };
