# Criterios editoriales

brechasperu difunde noticias ya publicadas sobre brechas de datos: comprueba que la fuente diga lo que se cita, las clasifica y enlaza el original. No acusa, no investiga por su cuenta ni verifica técnicamente lo que otros afirman, y no copia las notas completas.

Este documento dice qué publica, cómo lo redacta y cómo se corrige. Es la base de la página pública `/criterios/`. Las afirmaciones legales se apoyan en [normas.md](normas.md).

## Qué se publica

Un caso entra si cumple todo esto:

1. Afecta a una organización que opera en Perú y se divulgó desde 2019.
2. Alguien citado por la fuente dice que se extrajeron o expusieron datos o documentos. También entran los casos desmentidos, con ese estado.
3. Hay al menos una fuente que se puede leer completa. Un caso sin confirmar que solo tiene fuentes de nivel D o E no se publica.
4. Una persona revisó la ficha con las fuentes a la vista.

## Qué no se publica

- Datos filtrados, muestras, capturas con datos o enlaces a ese material.
- Nombres de personas afectadas, sindicadas o que atacaron, aunque la prensa los dé. Tampoco fuentes cuyo título los lleve, si hay otra.
- Alias de atacantes en textos propios. Pueden aparecer en el título literal de una nota.
- Avisos de lectores sin otra fuente. Sirven de pista.
- Instrucciones para repetir un ataque.
- Casos sobre la información de una sola persona identificable. *Propuesta: hay dos en espera, ver [semilla.md](semilla.md).*

## Cómo se redacta

- **Cada hecho dice quién lo afirma.** El estado del caso no reemplaza la fuente.
- Las citas son copia literal y breve. Si el medio parafrasea a la entidad, se dice.
- Sin valoraciones: nada de «grave», «negligente» o «escándalo» en texto propio. Nada de «habría».
- Nunca «incumplió la ley» ni «no notificó a tiempo». Se cuentan días entre hechos con fecha y fuente.
- Desconocido no es negativo. «No encontramos un comunicado al 5 de marzo», no «guardó silencio».
- Un caso sin confirmar dice quién falta que confirme y a qué fecha, también en el listado. Se revisa cada 30 días.
- Su ficha abre con una aclaración: si las fuentes recogen que la entidad confirmó, negó o no se definió, por qué se difunde y cómo puede responder. El sitio la redacta a partir de las citas. Estos casos tienen además su propia sección, `/sin-aclarar/`.
- El resumen va precedido por «Según reportaron [medio], el [fecha]», con enlace. El sitio lo arma desde las fuentes.

## Indicadores

No hay puntajes, niveles ni semáforos, tampoco en los datos. Cada ficha muestra tres hechos que el sitio deduce de sus citas:

| Indicador | «Sí» cuando |
|---|---|
| Comunicado oficial encontrado | `comunicado_publico` es `hecho` o `parcial`. «No» significa que no lo encontramos en las fuentes |
| Confirmación por autoridad | El caso está confirmado y una autoridad afirma hechos sobre él |
| Fuente primaria | No es sí o no: Autoridad, Comunicado oficial o Prensa formal |

## Dónde aparece cada caso

| Estado | Lista | ¿Cuenta en el registro? | Buscadores |
|---|---|---|---|
| Confirmado | `/registro/` | Sí | Sí |
| Reportado o en verificación | `/registro/` y `/sin-aclarar/` | Sí | Sí |
| Desmentido | `/desmentidos/` | No | Sí |
| Afirmado solo por el atacante | `/sin-aclarar/`, aparte | No, ni sale en el RSS | `noindex` |

- **Desmentido:** el título abre con quién desmiente: «[Entidad] desmiente presunto incidente reportado en prensa (mes de año)». La ficha empieza con su declaración.
- **Afirmado solo por el atacante:** se rotula «Reporte en prensa sobre presunto reclamo no verificado». El título no dice «brecha».

## Antes de publicar una ficha

Quien revisa confirma que:

- [ ] Abrió cada fuente y cada cita está en la página.
- [ ] La `postura` de cada cita es correcta.
- [ ] El título no da por hecho lo que nadie confirmó.
- [ ] No hay nombres de personas ni datos filtrados.
- [ ] Buscó un comunicado de la entidad y anotó la búsqueda en `contraste`.
- [ ] Buscó novedades posteriores a la última fuente.

## Descargo

Cualquier entidad nombrada puede enviar su versión en cualquier momento, sin demostrar un error.

- Se comprueba que escribe la entidad, por un canal suyo.
- Se publica en `descargos`, con fecha y sin editar. Si es largo, un extracto acordado y el enlace al original.
- No se publican datos personales de terceros ni insultos.
- Si el descargo desmiente o confirma el hecho, también se revisa el estado del caso.

## Rectificación

La puede pedir cualquier persona o entidad afectada por algo inexacto o agraviante.

| Paso | Plazo |
|---|---|
| Acusar recibo | 48 horas |
| Si el error es evidente, corregir | El mismo día en que se comprueba |
| Publicar la rectificación, o explicar por escrito por qué no | 72 horas, o como máximo 7 días desde la solicitud |
| Borrar los correos del pedido | 30 días después de cerrarlo |

- **Se puede pedir en cualquier momento.** El plazo legal es de 15 días naturales desde la publicación, pero las fichas siguen en línea.
- A las entidades se les pide escribir desde un correo institucional. Las personas pueden usar el suyo.
- Si hay evidencia razonable de un error, la ficha vuelve a `borrador` mientras se verifica la fuente: deja de verse.
- La rectificación va en la misma ficha, en `correcciones`: fecha y qué se actualizó. **No se repite el texto anterior.** Sale en «Historial de actualizaciones».
- Antes de borrar los correos se anota una línea en [constancias.md](constancias.md), sin nombres ni correos.
- Si una persona pide suprimir sus datos, sus correos se borran de inmediato, sin esperar los 30 días.
- Solo se rechaza por las causas de los artículos 5 y 6 de la Ley 26775.
- Un cambio de redacción que no altera hechos no se anota.

## Retirar una ficha

Se retira (`estado_editorial: retirado`) si el caso no cumplía los criterios o resultó falso. Un caso desmentido no se retira por eso: se muestra como desmentido.

La ficha lleva entonces `retiro`, con fecha y motivo. Deja de verse, y el motivo sale en `/correcciones/` y en el RSS sin decir de qué entidad se trata. El historial de git conserva la versión anterior; por eso el repositorio debe ser privado.

## Falta para lanzar

Los pasos están en «Lanzar» de [site/README.md](../site/README.md). Con `lanzado: true`, el sitio no se construye si falta uno de los dos primeros.

- **Correo del dominio** para descargos y rectificaciones.
- **Repositorio privado**, fuera de una cuenta personal: ver [traslado.md](traslado.md).
- **Revisión de un abogado** de este documento, de `normas.md` y de [revision-legal.md](revision-legal.md). En especial, si se puede publicar sin mostrar nombre y dirección de quien dirige.
