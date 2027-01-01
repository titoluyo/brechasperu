import { CLAVES, coincide, escribirFragmento, leerFragmento, type Fila, type Filtro } from "../lib/filtros.ts";

const formulario = document.querySelector<HTMLFormElement>("#filtros")!;
const lista = document.querySelector<HTMLOListElement>("#casos")!;
const cuenta = document.querySelector<HTMLElement>("#cuenta")!;
const vacio = document.querySelector<HTMLElement>("#sin-resultados")!;
const limpiar = document.querySelectorAll<HTMLButtonElement>("[data-limpiar]");

const filas = [...lista.children].map((el) => {
  const li = el as HTMLLIElement;
  const valores = Object.fromEntries(CLAVES.map((k) => [k, (li.dataset[k] ?? "").split(" ")]));
  return { li, grave: Number(li.dataset["grave"]), fila: { ...valores, texto: li.dataset["texto"] ?? "" } as Fila };
});
const controles = [...formulario.elements].filter(
  (el): el is HTMLSelectElement | HTMLInputElement => el instanceof HTMLSelectElement || el instanceof HTMLInputElement,
);

const leer = (): Filtro => Object.fromEntries(controles.map((c) => [c.name, c.value]));

function aplicar(filtro: Filtro): void {
  let n = 0;
  for (const { li, fila } of filas) {
    li.hidden = !coincide(fila, filtro);
    if (!li.hidden) n++;
  }
  // `filas` conserva el orden por fecha con que se construyó la página.
  const orden = filtro.orden === "riesgo" ? filas.toSorted((a, b) => a.grave - b.grave) : filas;
  lista.append(...orden.map((f) => f.li));
  cuenta.textContent = n === filas.length ? `${n} casos` : `${n} de ${filas.length} casos`;
  vacio.hidden = n > 0;
  limpiar[0]!.hidden = !CLAVES.some((k) => filtro[k]) && !filtro.q;
}

function desdeDireccion(): void {
  const filtro = leerFragmento(location.hash);
  if (!filtro) return;
  for (const c of controles) {
    c.value = filtro[c.name as keyof Filtro] ?? (c.name === "orden" ? "fecha" : "");
    // Un valor que no existe en la lista deja el control en blanco: se toma como «todos».
    if (c instanceof HTMLSelectElement && c.selectedIndex < 0) c.selectedIndex = 0;
  }
  aplicar(leer());
}

function cambiar(): void {
  const filtro = leer();
  aplicar(filtro);
  const fragmento = escribirFragmento({ ...filtro, orden: filtro.orden === "fecha" ? "" : (filtro.orden ?? "") });
  history.replaceState(null, "", fragmento || location.pathname);
}

formulario.addEventListener("input", cambiar);
formulario.addEventListener("submit", (e) => e.preventDefault());
for (const boton of limpiar) {
  boton.addEventListener("click", () => {
    for (const c of controles) if (c.name !== "orden") c.value = "";
    cambiar();
    controles[0]!.focus();
  });
}
window.addEventListener("hashchange", desdeDireccion);
formulario.hidden = false;
if (leerFragmento(location.hash)) desdeDireccion();
else aplicar(leer());
