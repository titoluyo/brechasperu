// Genera lo que el sitio toma de otras partes del repositorio: los tipos del contrato.
import { execFileSync } from "node:child_process";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { compile } from "json-schema-to-typescript";

const raiz = new URL("../../", import.meta.url);
const destino = new URL("../src/generado/", import.meta.url);
await mkdir(destino, { recursive: true });

// Si el registro tiene errores, la construcción se detiene aquí.
execFileSync(process.env.PYTHON ?? "python3", ["scripts/validar.py"], { cwd: raiz, stdio: "inherit" });

const tipos = await Promise.all(
  [["brecha", "Brecha"], ["entidad", "Entidad"], ["fuente", "Fuente"]].map(async ([archivo, nombre]) => {
    const esquema = JSON.parse(await readFile(new URL(`schemas/${archivo}.schema.json`, raiz), "utf8"));
    delete esquema.$id;
    return compile({ ...esquema, title: nombre }, nombre, { bannerComment: "", declareExternallyReferenced: true, maxItems: -1 });
  }),
);
await writeFile(new URL("contrato.ts", destino), `// Generado desde schemas/. No editar.\n${tipos.join("\n")}`);
