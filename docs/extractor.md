# Extractor

Abre las notas que pasaron el [filtro](filtro.md) y saca los datos del caso con la forma del [contrato](contrato.md), cada uno con la cita que lo respalda. Su resultado es un borrador: no crea fichas ni publica nada.

```bash
python monitor/extraer.py              # necesita ANTHROPIC_API_KEY; sin ella, las notas esperan
```

## Qué notas abre

- Las que el filtro dejó en `si` o en `duda`. Primero las `si`.
- Nunca las de fuentes que rechazan la IA ni las de atacantes. Si el `robots.txt` del sitio cambió y ahora rechaza la IA o no permite la página, tampoco.
- Una nota repetida no se abre, salvo que la original sea de una fuente que rechaza la IA.
- Las alertas del CNSD solo enlazan un PDF: se lee el PDF. Cada una reúne varios temas y puede dar un caso por entidad.
- Si el modelo no saca ningún caso de una alerta, el código busca si nombra a Perú o a una entidad del registro y lo anota para la [bandeja](bandeja.md). No cubre una entidad peruana que no esté en el registro y se nombre sin decir que es de Perú. De 32 alertas de abril a diciembre de 2026, solo una nombraba a Perú, en un comentario general.

Abre una página a la vez por sitio, con la misma pausa que el recolector.

## Quién decide qué

El modelo propone los casos, las citas y los datos. El código decide qué queda:

| Comprobación | Si falla |
|---|---|
| La cita está en la nota, palabra por palabra. Solo se toleran diferencias de comillas, guiones, espacios y mayúsculas | Se quita la cita y todo dato que dependía solo de ella |
| La cifra aparece en su cita, también como «18,5 millones» o «un millón y medio» | Se quita la cifra |
| `tarjeta_pago` solo si la cita nombra el CVV o el vencimiento; el número de tarjeta solo no permite pagar | Se quita el tipo |
| La fecha existe y no es posterior a la nota | Se quita la fecha |
| No hay correos, DNI, celulares, cuentas ni enlaces `.onion` | En una cita, se quita. En texto del modelo, se descarta el caso entero |
| El borrador cumple el esquema y las reglas de `scripts/validar.py` | Queda en `revisar` |

El **estado de verificación** tampoco lo elige el modelo. Sale de quién afirma y quién niega en las citas: entidad, autoridad, desmentido, solo el atacante o reportado. Si la entidad reconoce una parte y niega otra, queda en verificación. El código no puede comprobar que el modelo haya elegido bien quién habla; eso lo mira quien revisa.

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
- El artefacto `monitor-estado` lo puede descargar cualquiera con cuenta de GitHub, así que va **sin los borradores**. Estos quedan en la caché y se ven recién en los [PR](propuestas.md).

## Gasto

Abre 15 notas por corrida y 40 por día como máximo, y cada nota una sola vez. Con Haiku cuesta cerca de medio centavo de dólar por nota, la mayor parte en razonamiento: 20 centavos al día si se llegara al tope.

## Cómo se mide

`monitor/evaluar_extraccion.py` vuelve a leer notas que el registro ya cita, una por ficha, y compara. Abre las páginas de verdad y cuesta dinero; se detiene al llegar a `--tope` (0,25 USD si no se indica).

| Medida | Mínimo | Qué es |
|---|---|---|
| Casos | 90 % | Sale un caso de la entidad de la ficha |
| Citas | 90 % | Citas del modelo que están de verdad en la nota |
| Válidos | 80 % | Casos cuyo borrador pasa todas las reglas |

Los aprobó el responsable del proyecto el 1 de enero de 2027. También informa tipos de dato, cifras, posturas y estado, sin mínimo por ahora. El estado se compara con el que dan las citas de la ficha en esa misma nota, porque el de la ficha puede venir de otra fuente. Una diferencia no siempre es un error: la ficha se escribió con varias notas y a veces deja fuera algo que una de ellas sí dice.

El flujo `Evaluación del extractor` se lanza a mano desde Actions. Hay que correrlo antes de aceptar un cambio de instrucciones o de modelo.

### Resultados

Con Haiku. Las dos primeras corridas usan las mismas 24 notas, con las que se ajustaron las instrucciones. La tercera usa las otras 15 del registro, que no se habían mirado: **es la que dice cómo funciona con notas nuevas**. Si un ajuste futuro se hace mirando esas 15, dejan de servir como comprobación.

| Fecha | Cambio | Casos | Citas | Válidos | Tipos | Cifras | Estado | Costo |
|---|---|---|---|---|---|---|---|---|
| 2027-01-01 | [Primera versión](https://github.com/titoluyo/brechasperu/actions/runs/53186665421) | 15 de 24 | 175 de 175 | 30 de 30 | 27 de 46 | 8 de 12 | no comparable | 0,10 USD |
| 2027-01-01 | [De quién es el caso, qué no confirma una autoridad, más espacio para responder](https://github.com/titoluyo/brechasperu/actions/runs/53187439182) | 22 de 24 | 217 de 219 | 49 de 49 | 42 de 46 | 11 de 12 | 16 de 22 | 0,11 USD |
| 2027-01-01 | [Notas reservadas, con las reglas de tarjetas y comillas](https://github.com/titoluyo/brechasperu/actions/runs/53188410778) | 14 de 15 | 132 de 134 | 24 de 24 | 33 de 41 | 5 de 5 | 10 de 14 | 0,07 USD |

- Parte de la mejora es del medidor: en la primera corrida no reconocía «Movistar» ni «Policía Nacional». Con esa corrección habrían sido 17 de 24.
- Las dos citas rechazadas eran la misma y estaba bien copiada: la página cierra las comillas con «″». Ya se reconoce.
- En BCP 2019 tomó «números de tarjetas» por tarjetas que permiten pagar. De ahí la regla del CVV.
- En Minsa 2022 da por confirmado por una autoridad un aviso sobre una venta en un foro. Es el error que más debe vigilar quien revisa.
- En Miraflores 2026 la entidad reconoció una vulneración y negó haber expuesto datos, y salió como confirmado. De ahí la regla de dejarlo en verificación, posterior a la tercera corrida.
- El estado es lo menos fiable: acierta unas 7 de cada 10 veces. Quien revisa debe mirar siempre quién afirma.

## Límites conocidos

- Si un medio corrige o amplía una nota, no se vuelve a leer.
- No reconoce nombres de personas. Las instrucciones los prohíben, pero quien revisa debe mirarlo.
- La entidad sale con el nombre que usa la nota. La une con las de `data/entidades/` la [agrupación](agrupacion.md).
