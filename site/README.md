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

La confianza de `puntajes.py` no se muestra: junto a «sin confirmación», un número alto se leería como una afirmación del sitio.

## Diseño

La línea lateral dice quién sostiene lo que se lee: continua si lo confirma la entidad o una autoridad, discontinua si lo informa la prensa, punteada si solo lo afirma el atacante y doble si la entidad lo niega. Siempre va con un texto que lo repite. El rocoto se reserva para el riesgo.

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

Siempre se despliega como vista previa, en `vista-previa.brechasperu.pages.dev` si el nombre está libre. **Esa dirección es pública**: antes de usar `SITIO_BORRADORES=1`, conviene protegerla con Cloudflare Access. Todo el sitio lleva `noindex` hasta el lanzamiento.
