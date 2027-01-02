// Por qué se puede filtrar el listado. Lo usan los controles, los atributos de cada fila y la portada,
// así que un conteo de la portada coincide siempre con lo que muestra el filtro.
import { normalizar, type Clave } from "./filtros.ts";
import { nombreTipo, principales, termino, type Caso } from "./registro.ts";

const VALORES: Record<Clave, (c: Caso) => string[]> = {
  anio: (c) => [c.ficha.fechas.publicacion.slice(0, 4)],
  verificacion: (c) => [c.ficha.verificacion.estado],
  sector: (c) => [c.entidad.sector],
  dato: (c) => [...new Set(c.ficha.datos_expuestos.map((d) => d.tipo))],
  tipo: (c) => [c.entidad.tipo],
};

export const atributos = (caso: Caso): Record<string, string> => ({
  ...Object.fromEntries(Object.entries(VALORES).map(([k, valores]) => [`data-${k}`, valores(caso).join(" ")])),
  "data-texto": normalizar([caso.ficha.titulo, caso.entidad.nombre, ...(caso.entidad.alias ?? [])].join(" ")),
});

export interface Opcion { valor: string; nombre: string; casos: number }
export interface Faceta { clave: Clave; etiqueta: string; todos: string; opciones: Opcion[] }

// Solo se ofrecen opciones que tienen algún caso.
function opciones(clave: Clave, nombre: (v: string) => string): Opcion[] {
  const grupos = Map.groupBy(principales.flatMap((c) => VALORES[clave](c)), (v) => v);
  return [...grupos].map(([valor, veces]) => ({ valor, nombre: nombre(valor), casos: veces.length }))
    .sort((a, b) => a.nombre.localeCompare(b.nombre, "es"));
}

export const facetas: Faceta[] = [
  { clave: "anio", etiqueta: "Año", todos: "Todos los años", opciones: opciones("anio", (v) => v).reverse() },
  { clave: "verificacion", etiqueta: "Verificación", todos: "Todos los estados", opciones: opciones("verificacion", (v) => termino("verificacion", v).nombre) },
  { clave: "sector", etiqueta: "Sector", todos: "Todos los sectores", opciones: opciones("sector", (v) => termino("sector", v).nombre) },
  { clave: "dato", etiqueta: "Tipo de dato", todos: "Todos los datos", opciones: opciones("dato", (v) => termino("tipo_dato", v).nombre) },
  { clave: "tipo", etiqueta: "Tipo de entidad", todos: "Públicas y privadas", opciones: opciones("tipo", (v) => nombreTipo(v as Caso["entidad"]["tipo"])) },
];
