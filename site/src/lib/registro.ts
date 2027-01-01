// Única puerta de entrada a data/. Las páginas no leen archivos: usan lo que exporta este módulo,
// que ya excluye lo que no debe verse.
import { parse } from "yaml";
import type { Brecha, Entidad, Fuente } from "../generado/contrato.ts";
import puntajes from "../generado/puntajes.json";
import type { Nivel, Riesgo } from "./textos.ts";
import { esVisible } from "./visibilidad.ts";

export interface Comunicacion {
  puntaje: number | null;
  minimo: number | null;
  maximo: number | null;
  cobertura: number;
  comparable: boolean;
  motivo: "caso_no_confirmado" | "datos_insuficientes" | null;
}
export interface Puntajes {
  riesgo: Riesgo;
  escala: { nivel: number; cifra: number | null; respaldo: string | null };
  comunicacion: Comunicacion;
  confianza: number | null;
}
export interface Caso { ficha: Brecha; entidad: Entidad; puntajes: Puntajes }
interface Termino { id: string; nombre: string; riesgo?: Nivel; firme?: boolean }

const leer = <T>(archivos: Record<string, unknown>): T[] => Object.values(archivos).map((t) => parse(t as string) as T);

const brechas = leer<Brecha>(import.meta.glob("../../../data/brechas/*.yaml", { query: "?raw", import: "default", eager: true }));
const listaEntidades = leer<Entidad>(import.meta.glob("../../../data/entidades/*.yaml", { query: "?raw", import: "default", eager: true }));
const listaFuentes = leer<Fuente>(import.meta.glob("../../../data/fuentes/*.yaml", { query: "?raw", import: "default", eager: true }));
const taxonomias = new Map(
  leer<{ taxonomia: string; terminos: Termino[] }>(import.meta.glob("../../../data/taxonomias/*.yaml", { query: "?raw", import: "default", eager: true }))
    .map((t) => [t.taxonomia, new Map(t.terminos.map((x) => [x.id, x]))] as const),
);

function exigir<T>(valor: T | undefined, que: string): T {
  if (valor === undefined) throw new Error(`No existe ${que}`);
  return valor;
}

export const termino = (taxonomia: string, id: string): Termino =>
  exigir(taxonomias.get(taxonomia)?.get(id), `${taxonomia}/${id}`);

const fuentesPorSlug = new Map(listaFuentes.map((f) => [f.slug, f]));
export const fuente = (slug: string): Fuente => exigir(fuentesPorSlug.get(slug), `la fuente ${slug}`);

const entidadesPorSlug = new Map(listaEntidades.map((e) => [e.slug, e]));
const calculados = puntajes.brechas as unknown as Record<string, Puntajes>;

export const conBorradores = __BORRADORES__;

/** Casos visibles, del más reciente al más antiguo. */
export const casos: Caso[] = brechas
  .filter((b) => esVisible(b.estado_editorial, conBorradores))
  .map((ficha) => ({
    ficha,
    entidad: exigir(entidadesPorSlug.get(ficha.entidad), `la entidad ${ficha.entidad}`),
    puntajes: exigir(calculados[ficha.id], `el puntaje de ${ficha.id}`),
  }))
  .sort((a, b) => b.ficha.fechas.publicacion.localeCompare(a.ficha.fechas.publicacion) || a.ficha.id.localeCompare(b.ficha.id));
