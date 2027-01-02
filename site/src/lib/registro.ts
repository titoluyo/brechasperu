// Única puerta de entrada a data/. Las páginas no leen archivos: usan lo que exporta este módulo,
// que ya excluye lo que no debe verse.
import { parse } from "yaml";
import type { Brecha, Entidad, Fuente } from "../generado/contrato.ts";
import puntajes from "../generado/puntajes.json";
import { ROLES_CON_DATOS } from "./cruce.ts";
import { novedades, type Novedad } from "./novedades.ts";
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
export type Nota = Brecha["fuentes"][number];
export type Cita = Nota["citas"][number];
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

/** Siguen abiertos, con fecha para volver a revisarlos. Un desmentido no entra: la entidad ya respondió. */
export const sinAclarar: Caso[] = casos.filter((c) => c.ficha.verificacion.proxima_revision);
export const aclarados: Caso[] = casos.filter((c) => !sinAclarar.includes(c));

export const cambios: Novedad[] = novedades(casos.map((c) => c.ficha), brechas.filter((b) => b.estado_editorial === "retirado"));

export const metodo = puntajes.metodo;
export const terminos = (taxonomia: string): Termino[] => [...exigir(taxonomias.get(taxonomia), taxonomia).values()];

const NIVEL = { bajo: 1, medio: 2, alto: 3, muy_alto: 4 };
const gravedad = ({ puntajes: p }: Caso) => [
  p.riesgo.confirmado ? NIVEL[p.riesgo.confirmado] : 0,
  p.riesgo.potencial ? NIVEL[p.riesgo.potencial] : 0,
  p.escala.nivel,
];
/** Riesgo confirmado, luego potencial, luego escala (docs/puntajes.md). Entre iguales, el más reciente. */
export const porGravedad: Caso[] = casos.toSorted((a, b) => {
  const [x, y] = [gravedad(a), gravedad(b)];
  return y[0]! - x[0]! || y[1]! - x[1]! || y[2]! - x[2]!;
});

/** La nota y la cita a las que apunta una referencia como «f1.c2». */
export function buscarCita(ficha: Brecha, ref: string): { nota: Nota; cita: Cita } {
  const [f, c] = ref.split(".");
  const nota = exigir(ficha.fuentes.find((x) => x.id === f), `${ficha.id} ${ref}`);
  return { nota, cita: exigir(nota.citas.find((x) => x.id === c), `${ficha.id} ${ref}`) };
}

export interface Historial { entidad: Entidad; propios: Caso[]; relacionados: { caso: Caso; rol: string }[] }

/** Entidades con al menos un caso visible. Las demás no tienen página. */
export const historiales: Historial[] = listaEntidades
  .map((entidad) => ({
    entidad,
    propios: casos.filter((c) => c.ficha.entidad === entidad.slug),
    relacionados: casos.flatMap((caso) =>
      (caso.ficha.entidades_relacionadas ?? []).filter((r) => r.entidad === entidad.slug).map((r) => ({ caso, rol: r.rol })),
    ),
  }))
  .filter((h) => h.propios.length || h.relacionados.length);

/** Entidades cuyos datos se habrían expuesto en algún caso visible, por nombre. */
export const entidadesConDatos: Entidad[] = historiales
  .filter((h) => h.propios.length || h.relacionados.some((r) => ROLES_CON_DATOS.includes(r.rol)))
  .map((h) => h.entidad)
  .sort((a, b) => a.nombre.localeCompare(b.nombre, "es"));

export const nombreEntidad = (slug: string): string => exigir(entidadesPorSlug.get(slug), `la entidad ${slug}`).nombre;

const TIPO = { publica: "Pública", privada: "Privada", mixta: "Mixta" };
export const nombreTipo = (tipo: Entidad["tipo"]): string => TIPO[tipo];
