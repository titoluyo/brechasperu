# Contrato de datos, versión 3

Lo que comparten el monitor y el sitio. Si cambia la forma de los archivos, cambia `version_esquema` y se actualizan el esquema, el validador, las fichas y este documento en el mismo commit.

| Carpeta | Contenido | Esquema |
|---|---|---|
| `data/brechas/` | Un incidente por archivo, `<entidad>-<AAAA-MM-DD>.yaml` | `schemas/brecha.schema.json` |
| `data/entidades/` | Organizaciones públicas y privadas | `schemas/entidad.schema.json` |
| `data/fuentes/` | Medios y organismos, con su nivel inicial de confianza | `schemas/fuente.schema.json` |
| `data/taxonomias/` | Listas cerradas: tipo de dato, sector, vector, verificación y otras | `schemas/taxonomia.schema.json` |

Agregar un término a una taxonomía no cambia la versión. Renombrarlo o quitarlo, sí.

## Cómo se atribuye un dato

Cada fuente lleva citas breves y literales, y cada cita dice quién habla (`emisor.rol`). Los datos apuntan a ellas con `respaldo`:

```yaml
datos_expuestos:
  - {tipo: tarjeta_pago, respaldo: [f1.c3]}   # fuente f1, cita c3
fuentes:
  - id: f1
    citas:
      - id: c3
        texto: Este usuario afirma tener...
        tipo: parafrasis
        postura: afirma
        emisor: {rol: atacante, nombre: "Usuario de un foro, citado por Gestión"}
```

Así el sitio puede mostrar «según el atacante» junto a ese dato, aunque la entidad haya confirmado el caso. **Quien consuma estos datos debe mostrar esa atribución.**

- `tipo: textual` son palabras del emisor. `parafrasis` es el medio contando lo que dijo. El texto se copia literal del medio en ambos casos.
- `postura` dice qué sostiene la cita sobre si el incidente ocurrió: `afirma`, `niega` o `contexto` (avisos, medidas, fechas, «nadie lo ha verificado»). Describe lo que dice el emisor, no si tiene razón. Un «posible» o una investigación abierta es `contexto`.
- Se cita a instituciones y medios. Nunca se escribe el nombre de una persona afectada o sindicada, aunque la prensa la nombre.

## Desconocido no es lo mismo que negativo

- Una fecha desconocida va en `null` o se omite. Si la fuente solo da el mes, se escribe `2025-03`.
- `afectados: []` significa que nadie publicó una cifra. Si hay varias, van todas.
- Un componente omitido en `respuesta_entidad` significa «sin datos». `ausente` afirma que la entidad no lo hizo y necesita una cita.

## Verificación

El estado se sostiene en citas: `confirmado_entidad` y `desmentido` exigen una de la entidad, `confirmado_autoridad` una de la autoridad. Esa cita debe tener la postura que corresponde: `niega` en los desmentidos, `afirma` en los confirmados. En `afirmado_por_atacante`, nadie más puede tener `postura: afirma`. Un caso sin resolver debe decir quién no ha confirmado (`falta_confirmar`) y cuándo se revisa (`proxima_revision`, 30 días como máximo).

## Qué comprueba el validador

`python scripts/validar.py` corre en cada push. Los **errores** bloquean:

- archivos que no cumplen el esquema, claves repetidas, nombres que no coinciden;
- entidades, fuentes, términos o citas que no existen, y URL que no son del medio declarado;
- fechas imposibles, futuras, desordenadas o sin un hecho que las respalde;
- verificación sin respaldo o con una postura que la contradice, y publicar un caso sin confirmar que solo tiene fuentes de nivel D o E;
- en lo publicado, un desmentido cuyo título no abre con «[Entidad] desmiente», o un caso que solo afirma el atacante con la palabra «brecha» en el título;
- correos, celulares, números de 8 dígitos, tarjetas o cuentas, y enlaces `.onion`.

Los **avisos** piden una lectura humana: «habría», «por confirmar», «incumplió» o valoraciones en texto propio.

No comprueba que una cita sea literal, que su postura esté bien elegida ni que una URL siga viva, ni reconoce nombres de personas. Eso le toca a quien revisa.

## Historial de una ficha

`correcciones` dice qué se actualizó y cuándo, sin repetir lo que decía antes. El sitio lo muestra con los descargos y la última revisión en «Historial de actualizaciones».

## Fuentes

El esquema de fuentes lleva su propia versión, hoy la 2. Cada fuente puede tener `recoleccion`, con el método, el endpoint, la fecha en que se comprobó y una nota sobre sus términos de uso. Con `ia: rechaza`, su texto no se envía a un modelo. Una fuente `manual` no tiene endpoint y explica por qué. El catálogo está descrito en [fuentes.md](fuentes.md).

## Cambios

- **Sin cambio de versión (2 de enero de 2027):** se quitaron `riesgo` y `puntaje_base` de las taxonomías. Las fichas nunca llevaron puntajes y el esquema los rechaza.
- **3:** una ficha retirada lleva `retiro`, con fecha y motivo. El motivo se publica, así que no nombra a la entidad.
- **2:** cada cita lleva `postura`. Antes, la advertencia de un medio contaba como respaldo del hecho.
- **1:** versión inicial.
