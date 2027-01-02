# Puntajes, versión 2

Cómo se calculan los puntajes de cada ficha. El código está en `scripts/puntajes.py` y este documento es la base de la página pública `/puntajes/`. Cambiar un peso o un tramo cambia `VERSION`.

Son una valoración editorial propia, no una calificación oficial. Tres reglas los sostienen:

1. **Se distingue quién afirma.** Confirman la entidad del caso, otra entidad vinculada o una autoridad. La prensa y los investigadores reportan. El atacante solo afirma.
2. **Lo que no se sabe no cuenta contra la entidad**, y se muestra cuánto falta.
3. **Un caso desmentido no recibe riesgo, escala ni puntaje de comunicación.**

## Riesgo

El nivel más alto entre los datos expuestos, según `data/taxonomias/tipo_dato.yaml`. Se informan dos valores:

- `confirmado`: solo con datos que una cita de la entidad o de una autoridad respalda, en un caso confirmado.
- `potencial`: con todos los datos, los afirme quien los afirme. Se omite si no supera al confirmado.

En estado `verificado`, la prensa y los investigadores también confirman. El atacante, nunca.

## Escala

| Nivel | Personas | | Nivel | Personas |
|---|---|---|---|---|
| 0 | Sin datos | | 4 | 10.000 a 99.999 |
| 1 | Menos de 100 | | 5 | 100.000 a 999.999 |
| 2 | 100 a 999 | | 6 | 1 a 9,9 millones |
| 3 | 1.000 a 9.999 | | 7 | 10 millones o más |

Si hay varias cifras se usa la mejor respaldada (confirmada, reportada, afirmada por el atacante), luego la más reciente y luego la mayor. El resultado siempre lleva su respaldo. Las cifras en «registros» no cuentan, porque una persona puede tener varios.

## Comunicación de la entidad

De 0 a 100, solo en casos confirmados. Cada componente vale 1 (hecho), 0,5 (parcial) o 0 (ausente).

| Componente | Peso |
|---|---|
| Rapidez | 30 |
| Reconocimiento: comunicado público. Si antes lo negó, vale la cuarta parte; si lo negó en parte, la mitad | 20 |
| Aviso directo a los afectados | 15 |
| Detalle: qué datos, cuántas personas y cómo | 15 |
| Medidas | 10 |
| Seguimiento | 10 |

**Rapidez**, en días entre la detección y el aviso público:

| Hasta 2 | 3 a 7 | 8 a 30 | 31 a 90 | Más de 90 |
|---|---|---|---|---|
| 1 | 0,7 | 0,4 | 0,2 | 0 |

- Dos días equivalen a 48 horas solo de forma aproximada, porque las fuentes dan fechas sin hora. Este tramo **no dice si la entidad cumplió la ley**: el plazo legal se refiere a la autoridad y a los titulares, no al aviso público.
- Si solo se conoce el mes, se calcula la demora mínima y la máxima. Si caen en tramos distintos, queda sin datos.
- Si no se conoce la detección, la fecha del incidente solo sirve a favor: un aviso a los dos días acredita rapidez, pero uno tardío no prueba demora, porque la entidad pudo enterarse después.

**Resultado:** `puntaje = puntos obtenidos / peso conocido × 100`, junto con:

- `cobertura`: peso conocido. Con menos de 50 no se publica puntaje.
- `minimo` y `maximo`: el puntaje si todo lo desconocido fuera malo o bueno.
- `comparable`: cobertura de 70 o más. **Un ranking solo puede incluir casos comparables.**

## Confianza

Qué tan establecido está que el incidente ocurrió, de 0 a 0,99: `1 − ∏(1 − p)`, donde `p` es el puntaje de cada fuente independiente.

- Varias notas del mismo medio cuentan una vez.
- Un medio que solo recoge al atacante aporta 0,25 como máximo, y todos los que lo recojan cuentan como uno.
- Solo suman las citas con `postura: afirma`. Las que niegan el hecho o dan contexto, como «nadie lo ha verificado», no cambian el resultado.
- Si ninguna cita afirma el hecho, no hay confianza (`null`), que no es lo mismo que cero.
- `p` es el nivel inicial de la fuente hasta que el paquete B-8 lo ajuste con su reputación.

Límite conocido: dos medios que copian la misma nota cuentan como independientes. B-8 debe detectarlo.

## Ejemplos calculados a mano

**Interbank, octubre de 2024**
- Riesgo: la autoridad constató números de DNI entre los datos difundidos; el atacante habla de tarjetas. Confirmado: alto. Potencial: muy alto.
- Escala: 3 millones, según el atacante. Nivel 6.
- Comunicación: reconocimiento 20 + detalle 7,5 + medidas 10 + seguimiento 5 = 42,5 de 55 conocidos. Puntaje 77, entre 43 y 88. No comparable.
- Confianza: Gestión e Infobae dejan 0,2 × 0,2 = 0,04 de duda; con la autoridad de datos personales el resultado llega al tope de 0,99.

**Mininter, abril de 2025**
- Riesgo: los tipos de dato los reporta la prensa. Confirmado: ninguno. Potencial: alto, por las firmas.
- Escala: más de 15 millones, según la prensa. Nivel 7.
- Comunicación: 20 + 7,5 + 10 = 37,5 de 45 conocidos. Sin puntaje por cobertura insuficiente.
- Confianza: tres notas de un solo medio, 0,80.

**BBVA Perú, noviembre de 2024**
- Desmentido: sin riesgo, escala ni comunicación.
- Confianza: solo queda la afirmación del atacante, 0,25.

## Uso

```bash
python scripts/puntajes.py > puntajes.json
```

El sitio consume ese JSON y no recalcula nada. Incluye todas las fichas con su `estado_editorial`; el sitio debe filtrar las publicadas. Para «las más graves» se ordena por riesgo confirmado, luego potencial y luego escala, sin inventar un índice combinado.
