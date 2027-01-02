# Bandeja de revisión manual

Un issue de GitHub, «Notas para revisión manual», con las notas que el monitor no supo resolver. Así una duda la decide una persona y no se descarta sola. No usa un modelo ni cuesta dinero.

```bash
python monitor/bandeja.py --ensayo   # muestra el issue sin tocar GitHub
```

## Qué entra

| Grupo | Notas |
|---|---|
| Nadie las ha leído | El medio no permite usar IA con sus notas, o la página no abrió en 5 intentos |
| El monitor no pudo terminarlas | No se sabe de qué entidad hablan, o la ficha quedó incompleta |
| Alertas del CNSD que nombran a Perú | El modelo no sacó un caso, pero el texto nombra a Perú o a una entidad del registro |
| El modelo las leyó y no encontró un caso | Por el título podían serlo. Van plegadas, porque casi nunca hay algo |

Las demás alertas del CNSD van en una línea plegada, con sus enlaces y sin casillas: no hay nada que decidir.

Los borradores con entidad conocida van a un [PR](propuestas.md), también si hay dudas. Los anuncios de atacantes no se muestran, porque no se enlazan. Las notas que el filtro descartó por el título tampoco: son cientos al día.

## Cómo se usa

Se marca **una** casilla en cada nota: es un caso; no se expusieron datos; no es de Perú o es anterior a 2019; es una noticia general o de recomendaciones («ola de ciberataques»); o no trata de una brecha. La corrida siguiente guarda la decisión en un comentario y saca la nota de la lista.

- Lo marcado como caso pasa a «Casos por convertir en ficha» hasta que una ficha cite esa nota. El monitor no la escribe solo.
- Con dos casillas marcadas no decide nada y lo avisa.
- Las últimas 20 decididas quedan plegadas al final. Para cambiar una, se marca la casilla correcta; no hace falta quitar la anterior.
- Lo que nadie decide sale a los 30 días. Se ven 40 notas a la vez como máximo.
- Cerrar el issue apaga la bandeja y reabrirlo la enciende.

GitHub avisa cuando se abre el issue y cuando se guarda una decisión, no cuando entran notas nuevas.

## Dónde quedan las decisiones

En los comentarios del issue, con la fecha, el grupo y el motivo de la duda. La base del monitor vive en una caché que puede perderse; los comentarios no. Solo cuentan los del robot, porque en un repositorio público comenta cualquiera, y solo quien puede escribir en el repositorio puede marcar casillas.

Con esas decisiones, B-8 podrá proponer reglas: cuando varias se repitan, se prueba la regla con las anteriores y una persona la aprueba. Ninguna se activa sola, porque una regla mala escondería brechas sin que nadie lo note.

## Límites conocidos

- **El issue es público.** Solo muestra titulares ya publicados y su enlace, pero un titular puede nombrar a una persona.
- Si se marca una casilla en el segundo en que el monitor reescribe la lista, la marca se pierde y hay que ponerla de nuevo.
