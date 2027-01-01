// Genera lo que el sitio toma de otras partes del repositorio: los puntajes y los tipos del contrato.
import { execFileSync } from "node:child_process";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { compile } from "json-schema-to-typescript";

const raiz = new URL("../../", import.meta.url);
const destino = new URL("../src/generado/", import.meta.url);
await mkdir(destino, { recursive: true });

// puntajes.py valida el registro antes de calcular: si hay errores, la construcción se detiene aquí.
const puntajes = execFileSync(process.env.PYTHON ?? "python3", ["scripts/puntajes.py"], {
  cwd: raiz,
  encoding: "utf8",
  stdio: ["ignore", "pipe", "inherit"],
});
await writeFile(new URL("puntajes.json", destino), puntajes);

const tipos = await Promise.all(
  [["brecha", "Brecha"], ["entidad", "Entidad"], ["fuente", "Fuente"]].map(async ([archivo, nombre]) => {
    const esquema = JSON.parse(await readFile(new URL(`schemas/${archivo}.schema.json`, raiz), "utf8"));
    delete esquema.$id;
    return compile({ ...esquema, title: nombre }, nombre, { bannerComment: "", declareExternallyReferenced: true, maxItems: -1 });
  }),
);
await writeFile(new URL("contrato.ts", destino), `// Generado desde schemas/. No editar.\n${tipos.join("\n")}`);
