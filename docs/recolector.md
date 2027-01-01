# Recolector

Lee las fuentes automáticas de `data/fuentes/` y anota las notas que no conocía. No decide si hablan de una brecha: eso es del [filtro](filtro.md).

```bash
python monitor/recolectar.py
```

Con uno o más slugs lee solo esas fuentes; con `--base` usa otra base. Tarda cerca de un minuto.

## Qué hace

- Cumple las [reglas de las fuentes](fuentes.md). Consulta `robots.txt` en cada corrida; si no lo permite, o no se puede leer, no pide nada más a ese sitio.
- Espera 5 segundos entre pedidos a un mismo sitio, o lo que pida su `Crawl-delay` hasta 60.
- No vuelve a leer una fuente antes de 90 minutos, o de 10 si la corrida se lanza a mano.
- Descarta notas sin título, sin dirección o de otro dominio, y cuenta cuántas.

## Qué guarda

Una base SQLite en `monitor/estado/`, fuera de git.

**`notas`**: una fila por nota.

| Columna | Contenido |
|---|---|
| `clave` | Identidad. Es la URL sin rastreo, protocolo, `www` ni barra final; en gob.pe, hasta el número de la nota. |
| `url`, `titulo`, `fecha` | Lo que dio la fuente, con la fecha en UTC. En fuentes de atacantes `url` queda vacía. |
| `hash` | Del título normalizado. No es del texto: el recolector no abre las notas. |
| `repite_a` | Otra nota con el mismo título publicada con 3 días o menos de diferencia. No se borra ninguna de las dos. |
| `ia` | `rechaza` si lo dice la ficha o el `robots.txt` del momento. El filtro mira esta columna, no la ficha. |
| `vista`, `cambiada` | Cuándo se leyó por primera vez y cuándo apareció su último título nuevo. |

**`titulos_previos`**: los hash de los títulos anteriores de cada nota. El Comercio alterna dos versiones de su feed con títulos distintos; volver a un título ya visto no cuenta como cambio.

**`lecturas`**: una fila por fuente y corrida, con sus cuentas y fallas. Se conserva 90 días.

## Cuándo corre

`.github/workflows/recolector.yml` se programa cada 15 minutos para leer cada fuente cada 90 o poco más. Si no toca leer nada, termina sin guardar.

Hay tanto margen porque GitHub se salta corridas. El 1 de enero de 2027, programado cada 2 horas, corrió una sola vez en casi 12 horas; Andina y El Peruano ya no mostraban ninguna nota conocida, así que pudieron perderse algunas.

- **El cron solo funciona en la rama por defecto.**
- GitHub apaga los cron de un repositorio público tras 60 días sin actividad. Se reactivan desde Actions.
- La corrida sale en rojo si fallan todas las fuentes, o una sola vez cuando una fuente llega a 12 fallas seguidas (cerca de un día). Las demás fallas solo se ven en el registro.
- «Ninguna nota conocida» indica que pudieron perderse notas entre dos lecturas. Si se repite en una fuente, hay que leerla más seguido.

## Dónde queda la base entre corridas

En la caché de GitHub Actions, con una copia descargable de 7 días en cada corrida (artefacto `monitor-estado`, sin los borradores del [extractor](extractor.md)). Así no se llena el repositorio de versiones. Solo el trabajo que abre los [PR](propuestas.md) puede escribir.

La caché puede perderse. Entonces la siguiente corrida empieza de cero y vuelve a dar por nuevo lo que muestren los feeds. Hoy se tolera, pero **B-8 no puede guardar veredictos ahí** sin cambiar esto antes.

## Tamaño

Entran unas 800 notas al día. El filtro borra a los 90 días las que descartó por palabras clave, así que la base debería quedar por debajo de 100 MB.
