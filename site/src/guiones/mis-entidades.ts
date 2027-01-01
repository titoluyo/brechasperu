import { normalizar } from "../lib/filtros.ts";
import { cruzar, leerLista, porAgregar, resumen, type CasoCruce } from "../lib/cruce.ts";

const CLAVE = "mis-entidades";
const todos = <T extends HTMLElement>(selector: string): T[] => [...document.querySelectorAll<T>(selector)];
const uno = <T extends HTMLElement>(selector: string): T => document.querySelector<T>(selector)!;
const partes = (texto: string | undefined): string[] => (texto ?? "").split(" ").filter(Boolean);

const casillas = todos<HTMLInputElement>("#entidades input[type=checkbox]");
const buscar = uno<HTMLInputElement>("#buscar");
const filas = todos("#mis-casos > li");
const casos: CasoCruce[] = filas.map((li) => ({
  id: li.dataset["caso"]!,
  entidades: partes(li.dataset["entidades"]),
  tipos: partes(li.dataset["tipos"]),
  desmentido: li.dataset["desmentido"] === "true",
}));
const validas = new Set(casillas.map((c) => c.value));

const elegidas = (): Set<string> => new Set(casillas.filter((c) => c.checked).map((c) => c.value));
const marcar = (lista: ReadonlySet<string>): void => { for (const c of casillas) c.checked = lista.has(c.value); };

// El navegador puede tener bloqueado el almacenamiento: la página sigue sirviendo, sin recordar.
function guardar(lista: ReadonlySet<string>): void {
  try {
    if (lista.size) localStorage.setItem(CLAVE, JSON.stringify([...lista]));
    else localStorage.removeItem(CLAVE);
    uno("#sin-guardar").hidden = true;
  } catch {
    uno("#sin-guardar").hidden = false;
  }
}
function cargar(): Set<string> {
  try { return leerLista(localStorage.getItem(CLAVE), validas); } catch { return new Set(); }
}

function mostrar(): void {
  const lista = elegidas();
  const { casos: mios, tipos, unen } = cruzar(casos, lista);
  uno("#resumen").textContent = resumen(lista.size, mios.length, tipos.size);
  uno("#borrar").hidden = !lista.size;
  uno("#resultado").hidden = !lista.size;
  for (const li of filas) li.hidden = !mios.includes(li.dataset["caso"]!);
  for (const li of todos("#mis-datos > li")) {
    const en = tipos.get(li.dataset["tipo"]!) ?? [];
    li.hidden = !en.length;
    for (const sub of li.querySelectorAll<HTMLElement>("[data-en]")) sub.hidden = !en.includes(sub.dataset["en"]!);
  }
  for (const li of todos("#unen > li")) {
    const n = tipos.get(li.dataset["tipo"]!)?.length ?? 0;
    li.hidden = !unen.includes(li.dataset["tipo"]!);
    li.querySelector("[data-n]")!.textContent = String(n);
  }
  uno("#juntar").hidden = !unen.length;
  uno("#sin-datos").hidden = tipos.size > 0;
  uno("#con-datos").hidden = !tipos.size;
  for (const li of todos("#mis-guias > li")) li.hidden = !partes(li.dataset["tipos"]).some((t) => tipos.has(t));
  for (const li of todos("#preguntar > li")) li.hidden = !lista.has(li.dataset["entidad"]!);
}

function cambiar(): void {
  guardar(elegidas());
  mostrar();
}

function agregarDesdeEnlace(): void {
  const casilla = casillas.find((c) => c.value === porAgregar(location.hash));
  if (!casilla) return;
  casilla.checked = true;
  // Sin esto, recargar la página volvería a agregar una entidad que se quitó.
  history.replaceState(null, "", location.pathname);
  cambiar();
}

uno("#entidades").addEventListener("change", (e) => { if (e.target !== buscar) cambiar(); });
buscar.addEventListener("input", () => {
  const texto = normalizar(buscar.value);
  let n = 0;
  for (const c of casillas) {
    const li = c.closest("li")!;
    li.hidden = !li.dataset["texto"]!.includes(texto);
    if (!li.hidden) n++;
  }
  uno("#ninguna").hidden = n > 0;
});
uno("#borrar").addEventListener("click", () => {
  marcar(new Set());
  cambiar();
  buscar.focus();
});
window.addEventListener("hashchange", agregarDesdeEnlace);
// La lista cambió en otra pestaña.
window.addEventListener("storage", (e) => {
  if (e.key !== CLAVE && e.key !== null) return;
  marcar(cargar());
  mostrar();
});

marcar(cargar());
mostrar();
agregarDesdeEnlace();
uno("#herramienta").hidden = false;
