# brechasperu

Registro público de brechas de seguridad y exposición de datos personales en Perú, alimentado por un monitor automatizado de noticias.

El proyecto está en construcción (la Fase 0 está casi completa y la base del sitio, construida). El plan de alto nivel, con los paquetes de trabajo, está en [docs/PLAN.md](docs/PLAN.md).

## Ramas

| Rama | Para qué |
|---|---|
| `main` | Lo que está activo: el monitor corre aquí y el sitio se despliega desde aquí |
| `feature/<tema>` | Algo nuevo |
| `bug/<tema>` | Un arreglo |
| `monitor/<caso>` | Las crea y las borra el monitor, una por [PR](docs/propuestas.md) |

Cada `feature/` o `bug/` sale de `main`, dura lo que dura su tarea y se borra al integrarla. Las sesiones de Claude en la nube crean además ramas `claude/…`, con la misma regla.

No hay que renombrar ni reemplazar `main` sin más: la memoria del monitor está en la caché de GitHub Actions, que es propia de cada rama. Una rama nueva solo ve la suya y la de la rama principal.

## Validar el registro

Las primeras fichas son la [semilla histórica](docs/semilla.md). Las fichas de `data/` siguen el [contrato de datos](docs/contrato.md). Para comprobarlas:

```bash
pip install -r requirements-dev.txt
```

```bash
python scripts/validar.py && pytest -q
```

## Criterios

Qué se publica, cómo se redacta y cómo se corrige: [docs/criterios.md](docs/criterios.md). Base legal: [docs/normas.md](docs/normas.md).

## Fuentes del monitor

Qué medios se leen y cómo: [docs/fuentes.md](docs/fuentes.md). Para comprobar que siguen respondiendo:

```bash
python scripts/comprobar_fuentes.py
```

## Recolector

Lee las fuentes y anota las notas nuevas en una base local. Cómo funciona y cada cuánto corre: [docs/recolector.md](docs/recolector.md).

```bash
python monitor/recolectar.py
```

Después, el [filtro de relevancia](docs/filtro.md) separa las que pueden hablar de una brecha en Perú:

```bash
python monitor/filtrar.py
```

Y el [extractor](docs/extractor.md) abre esas notas y prepara un borrador con una cita por dato:

```bash
python monitor/extraer.py
```

Luego, la [agrupación](docs/agrupacion.md) decide si cada borrador es un caso nuevo o uno del registro:

```bash
python monitor/agrupar.py
```

Cada caso llega a revisión en un [pull request](docs/propuestas.md) con sus citas. Nada se publica sin que una persona lo acepte. Las notas dudosas van a una [bandeja de revisión manual](docs/bandeja.md). Para ver las propuestas sin abrir ninguna:

```bash
python monitor/proponer.py --ensayo carpeta
```

## Sitio

Está en `site/`, hecho con Astro. Cómo ejecutarlo y desplegarlo: [site/README.md](site/README.md). Antes de lanzar, el repositorio debe salir de la cuenta personal y ser privado: [docs/traslado.md](docs/traslado.md).
