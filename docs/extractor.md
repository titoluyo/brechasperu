# Extractor

Abre las notas que pasaron el [filtro](filtro.md) y saca los datos del caso con la forma del [contrato](contrato.md), cada uno con la cita que lo respalda. Su resultado es un borrador: no crea fichas ni publica nada.

```bash
python monitor/extraer.py              # necesita ANTHROPIC_API_KEY; sin ella, las notas esperan
```

## Qué notas abre

- Las que el filtro dejó en `si` o en `duda`. Primero las `si`.
- Nunca las de fuentes que rechazan la IA ni las de atacantes. Si el `robots.txt` del sitio cambió y ahora rechaza la IA o no permite la página, tampoco.
- Una nota repetida no se abre, salvo que la original sea de una fuente que rechaza la IA.
- Las alertas del CNSD solo enlazan un PDF: se lee el PDF.

Abre una página a la vez por sitio, con la misma pausa que el recolector.

## Quién decide qué

El modelo propone los casos, las citas y los datos. El código decide qué queda:

| Comprobación | Si falla |
|---|---|
| La cita está en la nota, palabra por palabra. Solo se toleran diferencias de comillas, guiones, espacios y mayúsculas | Se quita la cita y todo dato que dependía solo de ella |
| La cifra aparece en su cita, también como «18,5 millones» o «un millón y medio» | Se quita la cifra |
| La fecha existe y no es posterior a la nota | Se quita la fecha |
| No hay correos, DNI, celulares, cuentas ni enlaces `.onion` | En una cita, se quita. En texto del modelo, se descarta el caso entero |
| El borrador cumple el esquema y las reglas de `scripts/validar.py` | Queda en `revisar` |

El **estado de verificación** tampoco lo elige el modelo. Sale de quién afirma y quién niega en las citas: entidad, autoridad, desmentido, solo el atacante o reportado. El código no puede comprobar que el modelo haya elegido bien quién habla; eso lo mira quien revisa.

## Resultados

Quedan en la tabla `extracciones`:

| Estado | Significado |
|---|---|
| `lista` | Todos los casos dan un borrador válido |
| `revisar` | Algún caso no valida o se quedó sin citas |
| `sin_caso` | La nota no describe una brecha en Perú |
| `pendiente` | La página no abrió o el modelo no terminó; se reintenta una hora después |
| `fallida` | Falló 5 veces |

## Qué se guarda y qué se ve

- El texto de la nota no se guarda. Solo quedan las citas, de 500 letras como máximo.
- El registro de la corrida dice qué nota se leyó y cuántos datos se quitaron, no qué se sacó.
- El artefacto `monitor-estado` lo puede descargar cualquiera con cuenta de GitHub, así que va **sin los borradores**. Estos quedan en la caché, para B-5 y B-6.

## Gasto

Abre 15 notas por corrida y 40 por día como máximo, y cada nota una sola vez.

## Cómo se mide

`monitor/evaluar_extraccion.py` vuelve a leer notas que el registro ya cita, una por ficha, y compara. Abre las páginas de verdad y cuesta dinero; se detiene al llegar a `--tope` (0,25 USD si no se indica).

| Medida | Mínimo | Qué es |
|---|---|---|
| Casos | 90 % | Sale un caso de la entidad de la ficha |
| Citas | 90 % | Citas del modelo que están de verdad en la nota |
| Válidos | 80 % | Casos cuyo borrador pasa todas las reglas |

También informa tipos de dato, cifras, posturas y estado, sin mínimo por ahora. Una diferencia no siempre es un error: la ficha se escribió con varias notas y a veces deja fuera algo que una de ellas sí dice.

## Límites conocidos

- Si un medio corrige o amplía una nota, no se vuelve a leer.
- No reconoce nombres de personas. Las instrucciones los prohíben, pero quien revisa debe mirarlo.
- La entidad sale con el nombre que usa la nota. Unirla con las de `data/entidades/` es trabajo de B-5.
