import { defineConfig } from "astro/config";
import { base, config, faltantes } from "./src/config.ts";

const borradores = process.env.SITIO_BORRADORES === "1";

const faltan = faltantes(config, process.env.SITIO_REPOSITORIO_PRIVADO === "true");
if (config.lanzado && faltan.length) {
  const aviso = `Falta ${faltan.join(", ")}: ver «Lanzar» en site/README.md`;
  // En un equipo propio o en el PR de una bifurcación no están las variables: ahí solo se avisa.
  if (process.env.SITIO_DESPLIEGUE === "1") throw new Error(`No se puede lanzar. ${aviso}`);
  console.warn(aviso);
}

export default defineConfig({
  site: base,
  output: "static",
  trailingSlash: "always",
  // La política de seguridad (public/_headers) no permite estilos ni scripts en línea.
  build: { inlineStylesheets: "never" },
  devToolbar: { enabled: false },
  vite: {
    build: { assetsInlineLimit: 0 },
    define: { __BORRADORES__: JSON.stringify(borradores) },
    server: { fs: { allow: [".."] } }, // data/ está fuera de site/
  },
  integrations: [
    {
      name: "muestrario",
      hooks: {
        "astro:config:setup": ({ injectRoute }) => {
          // Usa fichas reales como ejemplo: solo existe cuando se ven los borradores.
          if (borradores) injectRoute({ pattern: "/sistema/", entrypoint: "./src/vistas/sistema.astro" });
        },
      },
    },
  ],
});
