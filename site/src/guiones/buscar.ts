// El buscador de la portada lleva al listado. Lo buscado va tras «#»: no llega al servidor.
import { escribirFragmento } from "../lib/filtros.ts";

const formulario = document.querySelector<HTMLFormElement>("#buscar");
if (formulario) {
  formulario.hidden = false;
  formulario.addEventListener("submit", (e) => {
    e.preventDefault();
    location.assign(`/registro/${escribirFragmento({ q: formulario.querySelector("input")!.value.trim() })}`);
  });
}
