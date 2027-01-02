# Criterios editoriales

brechasperu difunde noticias ya publicadas sobre brechas de datos: las revisa, trata de validarlas, las clasifica y cita la fuente de origen. No acusa ni investiga por su cuenta, y no copia las notas completas.

Este documento dice qué publica, cómo lo redacta y cómo se corrige. Es la base de la página pública `/criterios/`. Las afirmaciones legales se apoyan en [normas.md](normas.md).

## Qué se publica

Un caso entra si cumple todo esto:

1. Afecta a una organización que opera en Perú y se divulgó desde 2019.
2. Alguien identificado en la fuente dice que se extrajeron o expusieron datos o documentos. También entran los casos desmentidos, con ese estado.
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

## Puntajes

Son opinión propia con método público, descrito en [puntajes.md](puntajes.md). No los emite ninguna autoridad. No se puntúa la comunicación en casos sin confirmar o desmentidos.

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
| Acusar recibo | 2 días |
| Si el error es evidente, corregir | El mismo día en que se comprueba |
| Publicar la rectificación, o explicar por escrito por qué no | 7 días desde la solicitud |

- El plazo legal para pedirla es de 15 días naturales desde la publicación. **El sitio atiende también las posteriores**, porque las fichas siguen en línea.
- Mientras se revisa una duda seria sobre si el hecho ocurrió o a quién se atribuye, la ficha vuelve a `borrador`.
- La rectificación va en la misma ficha, en `correcciones`: fecha, qué decía y qué dice ahora.
- Solo se rechaza por las causas de los artículos 5 y 6 de la Ley 26775.
- Un cambio de redacción que no altera hechos no se anota.

## Retirar una ficha

Se retira (`estado_editorial: retirado`) si el caso no cumplía los criterios o resultó falso. Un caso desmentido no se retira por eso: se muestra como desmentido.

La ficha lleva entonces `retiro`, con fecha y motivo. Deja de verse, y el motivo sale en `/correcciones/` y en el RSS sin decir de qué entidad se trata. El historial de git es público y conserva la versión anterior; quien pida el retiro debe saberlo.

## Falta para lanzar

Los tres primeros datos van en `site/src/config.ts`. Con `lanzado: true`, el sitio no se construye si falta alguno.

- **Dirección web** definitiva.
- **Responsable y dirección.** La ley exige mostrar en lugar destacado el nombre de quien dirige el medio y su dirección. Sin eso no se publica.
- **Canal de contacto** para descargos y rectificaciones, que no sea público como los issues de GitHub.
- **Revisión de un abogado** de este documento, de `normas.md` y de los casos sin confirmar.
- **Plazos asumibles.** Los 2 y 7 días son una propuesta; hay que poder cumplirlos con una sola persona.
