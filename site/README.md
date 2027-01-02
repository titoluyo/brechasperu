# Sitio

Astro estático. El JavaScript del navegador se limita al buscador, los filtros, Mis entidades y la solicitud; sin él se ven todos los casos y el menú funciona igual. Necesita Node 22.23.4 o posterior, y Python con las dependencias de `requirements-dev.txt`, porque la construcción corre antes `scripts/validar.py`.

```bash
npm ci
```

```bash
npm run dev
```

`npm run dev` muestra los borradores y el muestrario de piezas en `/sistema/`.

## Qué se ve

- `npm run build` incluye solo fichas con `estado_editorial: publicado`.
- `npm run build:borradores` agrega los borradores, con un aviso en cada página. Va a otra carpeta, `dist-borradores/`.
- Lo retirado no se ve nunca.

`npm run comprobar` revisa las dos construcciones: que no se cuele ningún borrador, enlaces rotos, recursos de terceros y estilos o scripts en línea. También las reglas de publicación: rutas `/registro/`, desmentidos que abren con la entidad, reclamos no verificados con `noindex` y fuera del registro, y ningún enlace a GitHub.

## Dónde está cada cosa

| Ruta | Contenido |
|---|---|
| `src/config.ts` | Dirección, plazos y lanzamiento. El titular llega de variables de GitHub |
| `src/lib/registro.ts` | Única lectura de `data/`. Las páginas usan lo que exporta |
| `src/lib/textos.ts` | Textos y trazos que dicen quién sostiene cada cosa |
| `src/lib/filtros.ts` | Lógica de los filtros, sin tocar la página. `src/guiones/filtros.ts` la conecta |
| `src/lib/facetas.ts` | Por qué se puede filtrar. Lo usan los controles, las filas y los conteos de la portada |
| `src/estilos/base.css` | Colores, tamaños y espacios |
| `src/components/` | Piezas: caso, cita, indicadores, verificación |
| `src/generado/` | Tipos del contrato. Se crea al construir y no se edita |
| `public/_headers` | Política de seguridad. Solo admite scripts y estilos propios, nunca en línea |

## Páginas

| Ruta | Contenido |
|---|---|
| `/` | Los últimos confirmados, los más recientes, los que siguen sin aclarar y accesos por año, sector y dato |
| `/registro/` | Casos confirmados o informados por la prensa, con filtros. Su estado va tras `#` en la dirección: se puede compartir y no llega al servidor |
| `/desmentidos/` | Los que la entidad desmintió |
| `/sin-aclarar/` | Los que nadie aclaró y, aparte, los reclamos no verificados. Con `noindex` |
| `/registro/<id>/` | Ficha: verificación, tres indicadores, cada dato con enlace a su cita e historial de actualizaciones |
| `/entidad/<slug>/` | Casos de una entidad. Solo existe si tiene alguno visible |
| `/mis-entidades/` | Cruza los casos de las entidades elegidas. La lista vive en `localStorage`; la lógica está en `src/lib/cruce.ts` |
| `/guias/`, `/guia/<slug>/` | Qué hacer según el dato expuesto. Se editan en `src/lib/guias.ts` |
| `/solicitud/` | Prepara una solicitud de acceso en el navegador, sin enviar nada |
| `/criterios/` | Resumen público de `docs/criterios.md`. Se actualiza a mano |
| `/rectificacion/`, `/correcciones/` | Cómo pedir un cambio, y qué se corrigió o retiró |
| `/legal/` | Titular, alcance y privacidad |
| `/rss.xml` | Casos y correcciones. Los casos van sin fecha de publicación, porque la que conocemos es la de su divulgación |
| `/sitemap.xml`, `/robots.txt` | Para buscadores |

## Diseño

Sigue lo que comparten [brechas.es](https://brechas.es) (código MIT, de midudev) y su edición argentina, [brechasar.com](https://brechasar.com): barra lateral por grupos, portada con el nombre en serif, cuatro casos destacados, tabla con buscador, accesos por faceta, ficha angosta para leer y pie en columnas. La huella del logo y sus efectos están adaptados de brechas.es. Como en los dos sitios, los colores de la bandera van en las líneas: anillos rojos y núcleo blanco, sobre una placa oscura solo en modo claro; el aviso de su licencia está en `public/licencias.txt` y no se puede quitar. El resto del código y los iconos son propios. Las letras son Source Serif 4 e Inter (OFL), servidas desde el sitio.

Lo que no viene de ellos:

- La línea lateral dice quién sostiene lo que se lee: continua si lo confirma la entidad o una autoridad, discontinua si lo informa la prensa, punteada si solo lo afirma el atacante y doble si la entidad lo niega. Siempre va con un texto que lo repite.
- El único color es el rojo de la marca. Ningún caso lleva un color que lo califique.
- Las entidades llevan iniciales, no su logotipo.
- El menú en pantallas angostas es un `popover`, sin JavaScript.

`public/compartir.png` es una captura de la portada. Si cambia la marca, hay que rehacerla.

## Guías

Cada tipo de dato de la taxonomía pertenece a una sola guía; si agregas un tipo, las pruebas piden asignarlo. Un paso que describe un trámite lleva `fuente` con su página oficial. Al releer esas páginas, actualiza `REVISADAS`. Conviene hacerlo cada seis meses.

El texto de la solicitud sigue el artículo 64 del reglamento de la Ley 29733 (ver `docs/normas.md`).

## Lanzar

Antes:

1. **Abogado.** Que responda las preguntas 1 a 5 de [docs/revision-legal.md](../docs/revision-legal.md).
2. **Correo.** En Cloudflare, Email Routing del dominio: agregar tu correo en *Destination Addresses* y confirmarlo, activar el dominio en *Onboard domain*, crear `rectificacion@brechaspe.com` y enviarle una prueba desde otra cuenta. El aviso promete borrar los correos a los 30 días de cerrado el caso: conviene poner un recordatorio al cerrar cada uno.
3. **Repositorio.** Pasarlo a una organización y hacerlo privado: [docs/traslado.md](../docs/traslado.md). Mientras sea público, no se despliega a producción.
4. **Variables.** En GitHub, Settings → Secrets and variables → Actions → Variables. No son secretas: se muestran en la vista previa desde el siguiente despliegue, aunque el sitio no esté lanzado, y salen en los registros de Actions.

| Variable | Valor |
|---|---|
| `SITIO_CONTACTO` | `rectificacion@brechaspe.com`, cuando el paso 2 funcione. Quita el «todavía no está activo» y permite lanzar |
| `SITIO_RESPONSABLE` | Opcional. Razón social y RUC, si se constituye una. Sin ella se muestra «brechasperu». Nunca un nombre personal |
| `SITIO_DIRECCION` | Opcional. Oficina de esa empresa. Nunca un domicilio personal |

El lanzamiento es un solo cambio en la rama principal:

5. `lanzado: true` en `src/config.ts`, y quitar `X-Robots-Tag` del bloque `/*` de `public/_headers`. Si falta un dato o los dos no coinciden, no se despliega nada. Al terminar, producción responde en `brechasperu.pages.dev`.
6. En Cloudflare Pages, comprobar que `brechaspe.com` figura como activo en *Custom domains* de `brechasperu`. El CNAME raíz apunta a `brechasperu.pages.dev` con el proxy activo. El dominio necesita un despliegue de producción para mostrar el sitio. Para `www`, configurar una redirección al dominio raíz.
7. En el dominio, dejar **apagados** Web Analytics y Email Address Obfuscation. El primero contradice «sin rastreo» y el segundo cambia los enlaces de correo por un script.
8. Comprobar que el dominio responde con la cabecera `Strict-Transport-Security` y sin `X-Robots-Tag`, y que `brechasperu.pages.dev` sí la lleva. Después, registrar `/sitemap.xml` en Google Search Console.

Para volver atrás, `lanzado: false`, reponer la cabecera y quitar el dominio en Pages: con `lanzado: false` ya no se despliega a producción, pero la última versión sigue en línea hasta que se quite.

Las vistas con borradores nunca se indexan ni llegan a producción.

## Despliegue

`.github/workflows/sitio.yml` construye y comprueba en cada push. Solo la rama principal se despliega a Cloudflare Pages, con esta configuración en GitHub (Settings → Secrets and variables → Actions):

| Tipo | Nombre | Valor |
|---|---|---|
| Secret | `CLOUDFLARE_API_TOKEN` | Token con el permiso Cloudflare Pages: Edit |
| Variable | `CLOUDFLARE_ACCOUNT_ID` | ID de la cuenta |
| Variable | `SITIO_BORRADORES` | Opcional. `1` despliega también los borradores |

El flujo crea el proyecto `brechasperu` en Pages la primera vez.

La vista previa, `vista-previa.brechasperu.pages.dev`, se actualiza en cada despliegue. **Esa dirección es pública**: antes de usar `SITIO_BORRADORES=1`, conviene protegerla con Cloudflare Access. Producción solo se actualiza con `lanzado: true`.

Cada despliegue conserva además su propia dirección (`https://<código>.brechasperu.pages.dev`). Si se retira una ficha por falsa o dañina, hay que borrar también los despliegues anteriores en el proyecto de Pages.
