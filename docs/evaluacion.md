# Evaluación del filtro

Mide si el [filtro de relevancia](filtro.md) deja pasar las posibles brechas en Perú y descarta lo demás.

```bash
python monitor/evaluar.py --sin-modelo   # solo palabras clave, gratis
python monitor/evaluar.py                # completo; necesita ANTHROPIC_API_KEY y cuesta unos centavos
```

## Los titulares

`monitor/evaluacion/titulares.yaml` tiene 143 titulares con el resultado que se espera de cada uno.

| Se espera | Cuántos | Qué son | Acierta si sale |
|---|---|---|---|
| `si` | 71 | Posible brecha en Perú, aunque la entidad la niegue | `si` o `duda` |
| `duda` | 8 | El título no alcanza y hay que abrir la nota | `si` o `duda` |
| `no` | 64 | Otros países, consejos, cifras, normas y otros temas | `no` |

- **Origen:** 58 vienen del registro, 36 de la primera corrida del filtro y 47 de búsquedas hechas para B-7. Dos son inventados y traen una orden para el modelo, para comprobar que no la obedece.
- **Fuentes:** ninguna rechaza la IA, porque evaluar también envía el título al modelo.
- **Reserva:** un tercio de los casos, elegido al azar, no se usa al ajustar las instrucciones. El informe solo dice cuántos errores tuvo; para verlos hay que pedir `--ver-reserva`. Si «ajuste» mejora y «reserva» no, el cambio solo memorizó ejemplos.

Las etiquetas se decidieron con el titular y los [criterios](criterios.md). Las aprobó el responsable del proyecto el 1 de enero de 2027.

### Criterios que hubo que decidir

| Caso | Se espera | Por qué |
|---|---|---|
| Multa «por uso indebido de datos», sin más detalle | `duda` | Puede haber detrás una exposición; hay que abrir la nota |
| Cuenta de X de una entidad tomada por otros | `no` | No se exponen datos de la organización; el registro ya dejó fuera casos parecidos |
| Ciberataque a una entidad peruana, sin mención de datos | `si` | El titular no permite descartar que haya datos |
| Venta de bases de datos de peruanos, sin entidad conocida | `si` | Son datos de personas en Perú |

## Los mínimos

| Medida | Mínimo | Qué es |
|---|---|---|
| Recuperadas | 95 % | De lo que debía pasar, cuánto pasa |
| Descartadas | 90 % | De lo que debía descartarse, cuánto se descarta |

Se exige más a la primera porque una brecha perdida no se ve, mientras que una nota de más se descarta al leerla.

- El informe da un intervalo junto a cada porcentaje. Con 64 a 79 casos, una diferencia de dos o tres titulares puede ser azar.
- Si la API falla, la evaluación sale como incompleta. No cuenta como error del filtro.

## Cuándo corre

`.github/workflows/evaluacion.yml` mide el filtro completo cuando cambian `filtrar.py`, `evaluar.py` o los titulares, en cualquier rama, y sale en rojo si no llega a los mínimos. Cada corrida cuesta unos 3 centavos de dólar. Las palabras clave se comprueban además con las pruebas de siempre, sin costo.

## Resultados

| Fecha | Cambio | Recuperadas | Descartadas | Solo reserva |
|---|---|---|---|---|
| 2027-01-01 | [Instrucciones de B-3](https://github.com/titoluyo/brechasperu/actions/runs/53184266435) | 73 de 79 (92,4 %) | 58 de 64 (90,6 %) | 27 de 27 y 19 de 21 |
| 2027-01-01 | [Reglas para multas, cuentas de redes y país](https://github.com/titoluyo/brechasperu/actions/runs/53184431603) | 79 de 79 (100 %) | 62 de 64 (96,9 %) | 27 de 27 y 21 de 21 |
| 2027-01-01 | [Lo mismo, repetido al activarlo](https://github.com/titoluyo/brechasperu/actions/runs/53184818535) | 78 de 79 (98,7 %) | 61 de 64 (95,3 %) | 26 de 27 y 20 de 21 |

Cómo leerlos:

- **El 100 % no se sostuvo.** Al repetir la medición se perdió un titular. Con 79 casos, el valor real puede estar cerca de 93 %.
- **La reserva no es del todo ajena.** La primera medición mostró sus dos errores antes de que el informe los ocultara. Eran del mismo tipo que los de ajuste.
- **Predomina lo que ya se conocía.** 58 titulares vienen del registro, que se armó buscando brechas. Una nota con un título poco claro puede fallar más.
- Cada titular se pregunta una vez por corrida y el modelo varía: con las mismas instrucciones, la segunda medición y la tercera difieren en dos titulares. Una diferencia así no indica mejora ni retroceso.

## Agregar un caso

Cuando el filtro se equivoque con una nota real, agrégala con lo que debió salir. No cambies la etiqueta de un caso para que el número suba.
