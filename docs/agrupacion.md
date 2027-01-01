# Entidades y agrupación

Toma los borradores del [extractor](extractor.md), busca a qué entidad del registro corresponden y decide si cada uno es un caso nuevo o uno que ya se conoce. Son reglas: no usa un modelo ni cuesta dinero.

```bash
python monitor/agrupar.py
python monitor/evaluar_agrupacion.py   # mide las reglas con el registro
```

Recalcula todo en cada corrida, así que si se agrega o corrige una ficha, las decisiones cambian con ella.

## De qué entidad se habla

Compara el nombre que usa la nota con el nombre y los alias de `data/entidades/`, sin tildes ni «del Perú» ni «S.A.C.». «Municipalidad Distrital de Comas» y «Municipalidad de Comas» son la misma.

| Nombre en la nota | Resultado |
|---|---|
| «Ministerio del Interior (Mininter)», «la aseguradora Interseguro» | La entidad del registro |
| «Hospital Dos de Mayo del Minsa», «BBVA España» | Se parece a una, pero puede ser otra: `revisar` |
| «Reniec y Sunarp» | Dos entidades: `revisar` |
| «Diversas entidades públicas» | No dice cuál: `revisar` |
| Cualquier otro | Entidad nueva. Propone nombre y slug; tipo, sector y nivel de gobierno solo si el nombre los dice |

No usa el RUC que pedía el plan, porque las notas casi nunca lo dan y el extractor no lo saca.

## Qué se decide

| Decisión | Cuándo |
|---|---|
| `nuevo` | Ningún caso de la entidad coincide |
| `novedad` | Es un caso conocido y la nota agrega un tipo de dato, una cifra, una fecha, una respuesta de la entidad o una confirmación |
| `duplicado` | Es un caso conocido y la nota no agrega nada, o el caso ya la cita |
| `revisar` | No está claro; el motivo dice qué se encontró |

Dos notas son del mismo caso si su fecha está a 10 días o menos. Hasta 45 días hace falta además otra coincidencia: un día, una cifra de mil o más, la fecha del incidente o palabras poco comunes. Más lejos, solo si el texto se parece mucho; si se parece algo, pregunta.

Ante la duda se pregunta, porque unir dos incidentes distintos esconde uno. También se pregunta cuando:

- la nota habla de una **sanción** y la entidad tiene casos previos, porque las multas llegan meses después;
- la entidad figura como relacionada en el caso de otra, como Reniec en el del Mininter;
- la nota pertenece a un caso retirado.

Las notas de un caso que aún no está en el registro se agrupan entre sí, con un identificador provisional.

## Resultados

Se saca cada nota del registro de su ficha y se mira adónde va. Corre con las pruebas de siempre.

| Notas | Bien | Pregunta | Mal |
|---|---|---|---|
| Del mismo caso (56) | 48 | 7 | 1 |
| De un caso nuevo (67) | 63 | 4 | 0 |

- **Mínimos:** ningún caso nuevo unido a otro, y 75 % de las notas de vuelta en su ficha sin preguntar.
- El error es una nota de Migraciones, 121 días anterior a la otra que la ficha cita. Saldría como caso nuevo.
- Mover los umbrales casi no cambia el resultado, así que no dependen de un ajuste fino. Pero se eligieron mirando este mismo registro.
- Usa las citas y los nombres de las fichas, escritos por una persona. Con borradores del extractor puede ir peor.

## Límites conocidos

- Dos incidentes de una entidad en menos de 10 días se unen.
- El extractor saca un caso por entidad. Si una nota cuenta dos incidentes de la misma, como varias de Miraflores, solo sale uno. Esas notas no entran en la medición.
- Hay entidades con el mismo nombre, como las municipalidades de Miraflores en Lima y en Arequipa. No las distingue.
- No sabe que dos medios son del mismo dueño ni que uno copia a otro. Queda para B-8.

## Qué se ve

Las decisiones van en la tabla `casos`. El registro de la corrida solo nombra fichas que ya están en el repositorio, y la copia descargable de la base no lleva esta tabla.
