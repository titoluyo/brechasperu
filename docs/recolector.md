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

Lo lanza `.github/workflows/reloj.yml`, que espera 45 minutos, lanza el recolector y se vuelve a lanzar a sí mismo. Cada fuente se lee cada 90 minutos o poco más; si no toca leer ninguna, el recolector termina sin guardar.

No se usa el cron de GitHub porque se salta casi todas las corridas. El 1 de enero de 2027, programado cada 2 horas, corrió una vez en casi 12 horas; programado cada 15 minutos, ninguna en 2 horas. Andina y El Peruano ya no mostraban ninguna nota conocida, así que pudieron perderse algunas. El cron queda de respaldo en los dos flujos.

**Para que funcione** hay que crear el entorno una vez: Settings → Environments → New environment, nombre `reloj`, **Wait timer** en 45 minutos, y guardar. La espera no ocupa una máquina ni gasta minutos. En el plan gratuito solo existe en repositorios públicos.

### Si el repositorio es privado

Los flujos lo detectan solos, no hay que cambiar nada en ellos. Cómo activarlo: [traslado.md](traslado.md).

| | Público | Privado |
|---|---|---|
| Quién lo lanza | El flujo `Reloj` | Un Worker de Cloudflare, [`reloj-privado.mjs`](../monitor/reloj-privado.mjs) |
| Cada cuánto | 90 minutos | 3 horas; Andina, 90 minutos |
| Respaldo | El cron, unas 4 veces al día | El cron, 8 citas al día como máximo |
| Copia de la base | 7 días | 1 día, porque hay un tope de 500 MB |
| Bandeja y PR | Cada 45 minutos | En cada lectura completa |

**Por qué Andina va aparte:** el 2 de enero de 2027, un sábado, su feed guardaba 2,3 horas de notas. Los demás que se midieron abarcaban 22 horas o más. No se pudieron medir RPP ni otras 14 fuentes; si alguna da «ninguna nota conocida», se agrega junto a `andina` en el Worker.

**Cuánto gasta:** cada lectura completa cuesta unos 3 minutos y la de Andina, 1. Son 32 al día, cerca de 1000 al mes de los 2000 gratuitos. Si GitHub corriera además todas las citas de respaldo, serían unos 1200. El resto queda para el sitio y las pruebas, que gastan unos 4 minutos por push.

### Si algo falla

- **Si falta la espera**, el reloj sale en rojo y no se vuelve a lanzar. Así no entra en un bucle.
- **Si la cadena se corta**, la revive el cron cuando GitHub lo corra, o Actions → Reloj → Run workflow.
- **Para detenerlo**, desactivar el flujo Reloj en Actions y cancelar la corrida que espera.
- **El cron solo funciona en la rama por defecto.**
- GitHub apaga los cron de un repositorio público tras 60 días sin actividad. Se reactivan desde Actions.
- La corrida sale en rojo si fallan todas las fuentes, o una sola vez cuando una fuente llega a 12 fallas seguidas (cerca de un día). Las demás fallas solo se ven en el registro. En privado, la lectura de Andina sola sale en rojo cada vez que ese sitio no responde: la siguiente lectura lo compensa.
- «Ninguna nota conocida» indica que pudieron perderse notas entre dos lecturas. Si se repite en una fuente, hay que leerla más seguido.

## Dónde queda la base entre corridas

En la caché de GitHub Actions, con una copia descargable de 7 días en cada corrida (artefacto `monitor-estado`, sin los borradores del [extractor](extractor.md)). Así no se llena el repositorio de versiones. Solo el trabajo que abre los [PR](propuestas.md) puede escribir.

La caché puede perderse. Entonces la siguiente corrida empieza de cero y vuelve a dar por nuevo lo que muestren los feeds. Hoy se tolera, pero **B-8 no puede guardar veredictos ahí** sin cambiar esto antes.

## Tamaño

Entran unas 800 notas al día. El filtro borra a los 90 días las que descartó por palabras clave, así que la base debería quedar por debajo de 100 MB.
