# Filtro de relevancia

Decide qué notas recolectadas pueden hablar de una brecha de datos en Perú. Corre después del [recolector](recolector.md), sobre la misma base.

```bash
python monitor/filtrar.py
```

**No publica ni afirma nada.** Solo ve el título, la dirección y el medio; la nota la abre B-4.

## Cómo decide

1. **Palabras clave**, sin costo. Pasa un título con una palabra fuerte («hackeo», «datos personales») o con una acción y un objeto («filtran» y «registros»). También se mira la dirección, que suele decir más.
2. **Modelo** (`claude-haiku-5-5`). Clasifica lo que pasó y da un motivo. El mismo título se pregunta una sola vez.

| Resultado | Qué es | Sigue |
|---|---|---|
| `si` | Posible brecha en Perú, aunque la entidad la niegue | B-4 |
| `duda` | El título no alcanza. Incluye las alertas del CNSD, cuyo contenido está en un PDF | B-4 |
| `persona` | Tiene palabras clave, pero la fuente rechaza la IA | Una persona la decide en la [bandeja](bandeja.md) |
| `pista` | Anuncio de un atacante sobre Perú | Espera otra fuente |
| `candidata` | Pasó las palabras clave y espera al modelo | Próxima corrida |
| `no` | Descartada, con motivo | Se borra a los 90 días si la descartaron las palabras |

Reglas por fuente:

- **RPP, El Búho, DataBreaches y BleepingComputer** rechazan la IA. Nunca llegan al modelo. De las dos últimas solo pasa lo que nombra a Perú o a una entidad del registro.
- **ANPD:** pasan todas sus notas al modelo. Son unas 20 al año y sus títulos no siempre dicen el asunto.
- **Atacantes:** tampoco llegan al modelo. De RansomLook, que es mundial, solo queda lo que nombra a Perú, a una entidad del registro o a un dominio `.pe`.

Lo descartado se vuelve a mirar si la nota cambia de título o si cambian las palabras clave. Lo que ya es relevante no se descarta por un cambio de título. Lo que descartó el modelo no se vuelve a preguntar si solo cambian las instrucciones.

## La clave del modelo

Usa el secreto `ANTHROPIC_API_KEY` de GitHub: Settings → Secrets and variables → Actions. Si falta, todo lo demás funciona y las candidatas esperan. Necesita saldo de API, que es distinto del de claude.ai.

- **Costo:** se pagan solo los títulos que pasan las palabras clave, con un tope de 200 por corrida. A los precios de diciembre de 2026 son menos de 0,001 USD por título.
- **Fallas:** si la API está caída o limita, las candidatas esperan y la corrida sigue en verde. Si rechaza la clave, el saldo o el pedido, sale en rojo.

## Dónde se ve

El registro de la corrida lista todo lo que el modelo clasificó en las últimas 24 horas, también lo descartado, con su motivo.

Además, cada corrida deja un resumen en su página de Actions, con enlaces. Es público: dice que la clasificación es automática y sin revisar, y de los atacantes muestra solo la cantidad.

## Qué tan bien funciona

Se mide con titulares etiquetados, ver [evaluacion.md](evaluacion.md).

- **Palabras clave.** Dejan pasar los 79 titulares relevantes del conjunto. La cifra es optimista: la lista se ajustó con esos mismos titulares; antes del último ajuste perdía 3. El 1 de enero de 2027 pasó cerca del 4 % de las notas recogidas.
- **Filtro completo.** El 1 de enero de 2027 dejó pasar 78 o 79 de 79 relevantes, según la corrida, y descartó 61 o 62 de 64 del resto.

Límite conocido: una nota cuyo título y dirección no mencionan el incidente se pierde.
