// Única puerta de entrada a data/. Las páginas no leen archivos: usan lo que exporta este módulo,
// que ya excluye lo que no debe verse.
import { parse } from "yaml";
import type { Brecha, Entidad, Fuente } from "../generado/contrato.ts";
import { ROLES_CON_DATOS } from "./cruce.ts";
import { novedades, type Novedad } from "./novedades.ts";
import { esVisible } from "./visibilidad.ts";

export type Nota = Brecha["fuentes"][number];
export type Cita = Nota["citas"][number];
export interface Caso { ficha: Brecha; entidad: Entidad }
interface Termino { id: string; nombre: string; firme?: boolean }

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

export const conBorradores = __BORRADORES__;

/** Casos visibles, del más reciente al más antiguo. */
export const casos: Caso[] = brechas
  .filter((b) => esVisible(b.estado_editorial, conBorradores))
  .map((ficha) => ({
    ficha,
    entidad: exigir(entidadesPorSlug.get(ficha.entidad), `la entidad ${ficha.entidad}`),
  }))
  .sort((a, b) => b.ficha.fechas.publicacion.localeCompare(a.ficha.fechas.publicacion) || a.ficha.id.localeCompare(b.ficha.id));

/**
 * En qué lista va cada caso. Lo que solo afirma un atacante se aparta: no cuenta en el registro ni se
 * ofrece a los buscadores. Lo desmentido va en su propia lista.
 */
const estado = (c: Caso) => c.ficha.verificacion.estado;
export const noVerificado = (c: Caso): boolean => estado(c) === "afirmado_por_atacante";
export const desmentido = (c: Caso): boolean => estado(c) === "desmentido";
export const listaDe = (c: Caso): [nombre: string, ruta: string] =>
  noVerificado(c) ? ["Sin aclarar", "/sin-aclarar/"] : desmentido(c) ? ["Desmentidos", "/desmentidos/"] : ["Registro", "/registro/"];
export const noVerificados: Caso[] = casos.filter(noVerificado);
export const desmentidos: Caso[] = casos.filter(desmentido);
/** Los que cuentan: confirmados, o informados por la prensa y en revisión. */
export const principales: Caso[] = casos.filter((c) => !noVerificado(c) && !desmentido(c));
export const confirmados: Caso[] = principales.filter((c) => termino("verificacion", estado(c)).firme);
export const sinAclarar: Caso[] = principales.filter((c) => !confirmados.includes(c));
export const cambios: Novedad[] = novedades(casos.map((c) => c.ficha), brechas.filter((b) => b.estado_editorial === "retirado"));

export const terminos = (taxonomia: string): Termino[] => [...exigir(taxonomias.get(taxonomia), taxonomia).values()];

/** La nota y la cita a las que apunta una referencia como «f1.c2». */
export function buscarCita(ficha: Brecha, ref: string): { nota: Nota; cita: Cita } {
  const [f, c] = ref.split(".");
  const nota = exigir(ficha.fuentes.find((x) => x.id === f), `${ficha.id} ${ref}`);
  return { nota, cita: exigir(nota.citas.find((x) => x.id === c), `${ficha.id} ${ref}`) };
}

/** Hechos que se leen en las fuentes citadas. «No» quiere decir que no lo encontramos ahí. */
export function indicadores(ficha: Brecha) {
  const citas = ficha.fuentes.flatMap((f) => f.citas);
  const valor = ficha.respuesta_entidad?.comunicado_publico?.valor;
  const comunicado = valor === "hecho" || valor === "parcial";
  const autoridad = Boolean(termino("verificacion", ficha.verificacion.estado).firme) && citas.some((c) => c.emisor.rol === "autoridad" && c.postura === "afirma");
  return {
    comunicado,
    declaracion: citas.some((c) => c.emisor.rol === "entidad"),
    autoridad,
    fuente: autoridad && ficha.fuentes.some((f) => fuente(f.fuente).tipo === "oficial") ? "Autoridad" : comunicado ? "Comunicado oficial" : "Prensa formal",
  };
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

/** Su página solo lista reclamos no verificados: tampoco se ofrece a los buscadores. */
export const historialAislado = (h: Historial): boolean => [...h.propios, ...h.relacionados.map((r) => r.caso)].every(noVerificado);

/** Entidades cuyos datos se mencionan en algún caso visible, sin los reclamos no verificados. Por nombre. */
export const entidadesConDatos: Entidad[] = historiales
  .filter((h) => h.propios.some((c) => !noVerificado(c)) || h.relacionados.some((r) => !noVerificado(r.caso) && ROLES_CON_DATOS.includes(r.rol)))
  .map((h) => h.entidad)
  .sort((a, b) => a.nombre.localeCompare(b.nombre, "es"));

export const nombreEntidad = (slug: string): string => exigir(entidadesPorSlug.get(slug), `la entidad ${slug}`).nombre;

const TIPO = { publica: "Pública", privada: "Privada", mixta: "Mixta" };
export const nombreTipo = (tipo: Entidad["tipo"]): string => TIPO[tipo];
