import { entidadDe, redactar } from "../lib/solicitud.ts";

const formulario = document.querySelector<HTMLFormElement>("#datos")!;
const carta = document.querySelector<HTMLElement>("#carta")!;
const aviso = document.querySelector<HTMLElement>("#aviso")!;
const entidad = formulario.elements.namedItem("entidad") as HTMLInputElement;

// Fecha local: con la de UTC, en Perú saldría la de mañana desde las siete de la noche.
const hoy = (): string => {
  const d = new Date();
  return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((n) => String(n).padStart(2, "0")).join("-");
};

function actualizar(): void {
  const campos = new FormData(formulario);
  const de = (nombre: string) => String(campos.get(nombre) ?? "");
  carta.textContent = redactar({
    entidad: de("entidad"), nombre: de("nombre"), documento: de("documento"), numero: de("numero"),
    respuesta: de("respuesta"), referencia: de("referencia"), incidente: campos.has("incidente"), fecha: hoy(),
  });
  aviso.textContent = "";
}

const desdeDireccion = (): void => {
  entidad.value = entidadDe(location.hash) || entidad.value;
  actualizar();
};

formulario.addEventListener("input", actualizar);
formulario.addEventListener("submit", (e) => e.preventDefault());
window.addEventListener("hashchange", desdeDireccion);
document.querySelector("#imprimir")!.addEventListener("click", () => window.print());
document.querySelector("#copiar")!.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(carta.textContent ?? "");
    aviso.textContent = "Texto copiado.";
  } catch {
    getSelection()?.selectAllChildren(carta);
    aviso.textContent = "No se pudo copiar. El texto quedó seleccionado para que lo copies tú.";
  }
});

desdeDireccion();
for (const el of document.querySelectorAll<HTMLElement>("[data-con-guion]")) el.hidden = false;
