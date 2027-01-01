# Sitio

Astro estático. El único JavaScript en el navegador son los filtros del listado; sin él se ven todos los casos. Necesita Node 22.23.4 o posterior, y Python con las dependencias de `requirements-dev.txt`, porque los puntajes los calcula `scripts/puntajes.py`.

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

`npm run comprobar` revisa las dos construcciones: que no se cuele ningún borrador, enlaces rotos, recursos de terceros y estilos o scripts en línea.

## Dónde está cada cosa

| Ruta | Contenido |
|---|---|
| `src/config.ts` | Dirección, responsable, contacto y lanzamiento |
| `src/lib/registro.ts` | Única lectura de `data/`. Las páginas usan lo que exporta |
| `src/lib/textos.ts` | Textos y trazos que dicen quién sostiene cada cosa |
| `src/lib/filtros.ts` | Lógica de los filtros, sin tocar la página. `src/guiones/filtros.ts` la conecta |
| `src/estilos/base.css` | Colores, tamaños y espacios |
| `src/components/` | Piezas: caso, cita, riesgo, verificación, comunicación |
| `src/generado/` | Puntajes y tipos del contrato. Se crea al construir y no se edita |
| `public/_headers` | Política de seguridad. Solo admite scripts y estilos propios, nunca en línea |

## Páginas

| Ruta | Contenido |
|---|---|
| `/` | Casos más recientes |
| `/brechas/` | Todos los casos, con filtros. Su estado va tras `#` en la dirección: se puede compartir y no llega al servidor |
| `/brecha/<id>/` | Ficha: verificación, riesgo y comunicación, y cada dato con enlace a su cita |
| `/entidad/<slug>/` | Casos de una entidad. Solo existe si tiene alguno visible |
| `/mis-entidades/` | Cruza los casos de las entidades elegidas. La lista vive en `localStorage`; la lógica está en `src/lib/cruce.ts` |
| `/guias/`, `/guia/<slug>/` | Qué hacer según el dato expuesto. Se editan en `src/lib/guias.ts` |
| `/solicitud/` | Prepara una solicitud de acceso en el navegador, sin enviar nada |
| `/criterios/`, `/puntajes/` | Resumen público de `docs/criterios.md` y `docs/puntajes.md`. Los pesos y niveles se leen de los datos; el resto del texto se actualiza a mano |
| `/rectificacion/`, `/correcciones/` | Cómo pedir un cambio, y qué se corrigió o retiró |
| `/legal/` | Responsable, alcance y privacidad |
| `/rss.xml` | Casos y correcciones. Los casos van sin fecha de publicación, porque la que conocemos es la de su divulgación |
| `/sitemap.xml`, `/robots.txt` | Para buscadores |

La confianza de `puntajes.py` no se muestra: junto a «sin confirmación», un número alto se leería como una afirmación del sitio.

## Diseño

La línea lateral dice quién sostiene lo que se lee: continua si lo confirma la entidad o una autoridad, discontinua si lo informa la prensa, punteada si solo lo afirma el atacante y doble si la entidad lo niega. Siempre va con un texto que lo repite. El rocoto se reserva para el riesgo.

## Guías

Cada tipo de dato de la taxonomía pertenece a una sola guía; si agregas un tipo, las pruebas piden asignarlo. Un paso que describe un trámite lleva `fuente` con su página oficial. Al releer esas páginas, actualiza `REVISADAS`. Conviene hacerlo cada seis meses.

El texto de la solicitud sigue el artículo 64 del reglamento de la Ley 29733 (ver `docs/normas.md`).

## Lanzar

1. Completar `url`, `responsable` y `contacto` en `src/config.ts`, y confirmar `plazos`.
2. Poner `lanzado: true`. Si falta un dato, la construcción se detiene y dice cuál.
3. Quitar `X-Robots-Tag` de `public/_headers`. `npm run comprobar` avisa si no coincide con el paso anterior.

Mientras no haya `url`, el RSS y el mapa del sitio usan `brechasperu.invalid`, que no existe. Las vistas con borradores nunca se indexan.

## Despliegue

`.github/workflows/sitio.yml` construye y comprueba en cada push. El despliegue a Cloudflare Pages queda apagado hasta configurar en GitHub (Settings → Secrets and variables → Actions):

| Tipo | Nombre | Valor |
|---|---|---|
| Secret | `CLOUDFLARE_API_TOKEN` | Token con el permiso Cloudflare Pages: Edit |
| Variable | `CLOUDFLARE_ACCOUNT_ID` | ID de la cuenta |
| Variable | `SITIO_BORRADORES` | Opcional. `1` despliega también los borradores |

El proyecto se crea una sola vez:

```bash
npx wrangler@4.177.0 pages project create brechasperu --production-branch produccion
```

Siempre se despliega como vista previa, en `vista-previa.brechasperu.pages.dev` si el nombre está libre. **Esa dirección es pública**: antes de usar `SITIO_BORRADORES=1`, conviene protegerla con Cloudflare Access. Además, para llegar al dominio definitivo hay que cambiar `--branch=vista-previa` en `sitio.yml`.
