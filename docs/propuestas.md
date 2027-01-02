# Propuestas en pull requests

Lleva los casos de la [agrupación](agrupacion.md) a un pull request (PR) por caso, para que una persona los acepte o los rechace. No usa un modelo ni cuesta dinero.

```bash
python monitor/proponer.py --ensayo carpeta   # escribe los PR en una carpeta, sin tocar GitHub
```

## Qué hay en un PR

- **Archivos**: la ficha en `data/brechas/` y, si hace falta, la entidad nueva en `data/entidades/`.
- **Qué decidir**: dudas de la agrupación, cambios de estado, qué le falta a la entidad y lo que no pasa la validación.
- **Citas**: cada una una vez, bajo el enlace a su fuente, con quién habla y qué sostiene en la ficha.
- **Puntajes**, calculados como en [puntajes.md](puntajes.md). Si es una novedad, los de hoy y los que quedarían.
- **Lista de verificación**, que se copia de [criterios.md](criterios.md).

Si es una **novedad**, el PR solo agrega líneas a la ficha: la fuente, sus citas y los datos que faltaban. El título, el resumen y lo demás que escribió una persona no cambian. El estado cambia solo cuando el caso seguía abierto y la nota lo confirma o lo desmiente, y el PR lo advierte.

## Qué hacer con él

| Acción | Efecto |
|---|---|
| Fusionar | La ficha entra como `borrador`. Publicarla es cambiar `estado_editorial` a `publicado`, en el mismo PR o después |
| Cerrar sin fusionar | Esas notas no se vuelven a proponer. Si llegan otras del mismo caso, el PR nuevo enlaza al rechazado |
| Editar los archivos | El monitor ya no los toca. Si llegan más notas, las deja en un comentario |
| No hacer nada | Si llegan más notas, el monitor actualiza los archivos y el texto. Las casillas marcadas se pierden |

Un PR que no pasa la validación se abre como borrador de GitHub, que no se puede fusionar. Casi siempre es porque falta el tipo o el sector de una entidad nueva. Al completarlos hay que marcarlo como listo para revisión.

## Topes

5 PR nuevos por corrida y 10 abiertos a la vez, porque revisa una sola persona. Los demás esperan. Al cerrar o fusionar un PR, la corrida siguiente borra su rama; desde el PR se puede restaurar. Los borradores que no dicen de qué entidad hablan no generan un PR: van a la [bandeja](bandeja.md).

## Permisos

Es un trabajo aparte del flujo `recolector.yml`, el único que puede escribir en el repositorio. Así el permiso no convive con la lectura de páginas ajenas ni con la clave del modelo.

Hay que activar **Settings → Actions → General → Workflow permissions → Allow GitHub Actions to create and approve pull requests**. Sin eso la corrida avisa, no falla, y lo intenta de nuevo en la siguiente.

## Límites conocidos

- **El repositorio es público, así que los PR también**, con borradores que nadie ha revisado. Cada uno lo advierte arriba. Cerrarlo no lo borra, y las copias que otros hagan tampoco.
- GitHub deja los flujos de un PR abierto por Actions en espera, hasta que una persona los apruebe desde el PR. No hace falta para decidir: el monitor valida antes de abrirlo y dice el resultado.
- Lo aceptado y lo rechazado se lee de los propios PR, por una marca oculta en el texto. No depende de la caché. Si se borra la marca, el caso se propone otra vez.
- Cuando se agrega una nota a un caso nuevo, el título y el resumen siguen siendo los de la primera.
