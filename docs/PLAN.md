# brechasperu — Plan de alto nivel

Registro público de brechas de seguridad y exposición de datos personales en Perú, alimentado por un sistema automatizado de monitoreo de noticias.

Este documento está escrito para repartirse entre agentes: cada paquete de trabajo (sección 8) es autocontenido, con entradas, entregables, dependencias y criterio de terminado. Los contratos que comparten (sección 3) se fijan primero y no se cambian sin actualizar este documento.

- Fecha de la investigación: 31 de diciembre de 2026.
- Los datos legales se contrastaron con el texto oficial en F0-2. La referencia es [normas.md](normas.md); si este plan dice otra cosa, vale esa.

---

## 1. Qué hacen los sitios de referencia

### 1.1 brechas.es (España)

Iniciativa ciudadana de Miguel Ángel Durán (midudev). Código abierto con licencia MIT en `github.com/midudev/brechas.es`. Astro sobre Cloudflare, gestor Bun. 635 brechas, 442 empresas y 125 instituciones al momento de la consulta. El registro se actualiza a mano.

| Área | Qué ofrece |
|---|---|
| Registro | Listado con buscador y filtros por año, riesgo, sector (18), tipo de dato (26) y «con más de una brecha». Orden por fecha, nombre o riesgo. |
| Ficha de brecha | Qué pasó, qué datos pudieron exponerse, qué hizo la empresa, qué hacer si te afecta, cronología de novedades, fuentes. URL `/brecha/<entidad>-<fecha>/`. |
| Ficha de entidad | Historial de brechas por empresa o institución (`/empresa/<slug>/`). |
| Riesgo | Cuatro niveles (muy alto, alto, medio, bajo) según el tipo de dato más grave. Es una estimación editorial, no oficial. |
| Etiquetas | «Alcance por confirmar», IBEX 35, facturación >1.000 M€, organismo público, empresa pública, participación pública. No alteran el riesgo. |
| Vistas derivadas | `/plazos/` (días entre incidente, detección y aviso), `/proveedores/` (un ataque a un proveedor, varias entidades), `/sanciones/` (multas con enlace a la resolución), `/2026/` (informe anual). |
| Estadísticas | Informes mensuales de la AEPD, con descarga CSV y JSON. |
| CVE | Panel de vulnerabilidades publicadas y lista de explotadas de CISA. |
| Para el ciudadano | Guías por tipo de dato filtrado; «Mis empresas» (lista guardada solo en el navegador, cruza qué datos tuyos pudieron juntarse); plantilla de correo para ejercer el derecho de acceso. |
| Distribución | RSS, canal de Telegram, PWA instalable, servidor MCP (`search_breaches`, 100 consultas al día por IP). |
| Colaboración | Formulario `/avisar/` cifrado en el navegador y sin identificar al remitente; correo; PR en GitHub para incidentes ya públicos. |
| Proyecto | Manifiesto ciudadano, página de criterios y privacidad, versión en catalán. |

### 1.2 brechasar.com (Argentina)

Edición argentina basada en el código de brechas.es. Sitio estático en S3, sin formularios ni cookies. 42 casos. No mantiene datos propios: lee las fichas revisadas de `filtraciones.ar`.

Diferencias que conviene adoptar:

- **Estado de verificación como eje separado del riesgo**: confirmado por la organización, verificado (fuente primaria propia), en verificación, reportado sin confirmar, no se pudo confirmar, desmentido. Un caso muy grave puede estar sin confirmar y se dice.
- **«Riesgo potencial»** cuando el caso no está confirmado.
- Regla de riesgo explícita: cada tipo de dato «dispara» un nivel y se toma el máximo.
- Separación entre el registro de datos y el sitio que lo presenta.
- Declaración clara de lo que no se publica: datos filtrados, muestras, enlaces al material, identificadores de personas. No hay buscador por DNI.

### 1.3 Lo que ninguno tiene

- Puntaje por cantidad de personas afectadas (ambos lo excluyen del riesgo a propósito).
- Puntaje de cómo comunicó la entidad (brechas.es solo mide días hasta el aviso).
- Detección automática de casos: ambos dependen de carga manual.
- Reputación de fuentes.
- Alertas personalizadas, vista geográfica, API pública de datos completos.

Ese es el espacio de brechasperu.

---

## 2. Contexto peruano que condiciona el diseño

- **Ley 29733** de Protección de Datos Personales y su reglamento, **DS 016-2024-JUS**, vigente desde el 31 de marzo de 2025. Obliga a notificar en 48 horas a la ANPD los incidentes de cierta magnitud o con datos sensibles, y a las personas cuando las afecta en otros derechos (art. 34). No alcanza a todo incidente.
- **ANPD** (Autoridad Nacional de Protección de Datos Personales, MINJUSDH): fiscaliza y sanciona. Multas en UIT, tope de 100 UIT y del 10 % de los ingresos anuales (Ley, art. 39). Publica notas de sanciones en gob.pe.
- **CNSD** (Centro Nacional de Seguridad Digital, PCM): recibe reportes de incidentes digitales y publica «alertas integradas de seguridad digital». No se encontró un dataset abierto del Registro Nacional de Incidentes.
- Otros actores: SBS (banca y seguros), Indecopi (consumidor), Osiptel (telecomunicaciones), DIVINDAT (PNP), Ministerio Público.
- Tipos de dato propios: DNI, carné de extranjería, RUC, clave SOL, CCI y número de cuenta, tarjeta, número de celular vinculado a billeteras (Yape, Plin), historia clínica (SIS, EsSalud), AFP/ONP, placa vehicular, datos biométricos (RENIEC).
- La obligación de 48 horas **no** permite decir quién cumplió: la norma no exige un aviso público, tiene un umbral y las noticias rara vez dan la fecha de la notificación. Sí se pueden medir días entre hechos con fuente.

---

## 3. Arquitectura y contratos compartidos

Dos partes y un contrato de datos entre ellas.

```
                 ┌──────────────── PARTE B: MONITOR ────────────────┐
 fuentes ──► recolectar ──► filtrar ──► extraer ──► agrupar ──► puntuar
 (RSS, webs,                (¿es brecha   (LLM a      (mismo      (riesgo, escala,
  gob.pe, redes)             en Perú?)    esquema)    incidente)   comunicación)
                 └───────────────────────────┬──────────────────────┘
                                             ▼
                                   candidato (PR en GitHub)
                                             ▼
                                   revisión humana ──► veredicto
                                             │              │
                       ┌─────────────────────┘              └──► reputación de fuentes
                       ▼
              REGISTRO (data/ en git)  ◄── fuente única de verdad
                       ▼
                 ┌──── PARTE A: SITIO ────┐
                 │ fichas, filtros, guías,│
                 │ estadísticas, RSS, API │
                 └───────────┬────────────┘
                             ▼
        avisos de lectores, correcciones, descargos, búsquedas sin resultado
                             │
                             └──► vuelven al monitor como pistas y lista de vigilancia
```

### 3.1 Principios

1. **El registro vive en git** como archivos de texto. El sitio se genera desde ahí. El monitor nunca publica directo: abre un PR con el candidato.
2. **Nada se publica sin revisión humana** hasta que la precisión del monitor esté medida. Riesgo legal: atribuir una brecha a quien no la tuvo.
3. **Tres ejes independientes por caso**: riesgo, verificación, comunicación. Ninguno se deduce de otro.
4. **No se guarda ni enlaza material filtrado**, ni muestras, ni identificadores de personas. No hay buscador por DNI.
5. **Toda afirmación lleva fuente** con medio, título, fecha y URL.
6. **Derecho a descargo**: la entidad puede enviar su versión y se publica en la ficha.
7. **Toda afirmación se atribuye** a quien la hizo, siguiendo las reglas de la sección 11. Una etiqueta como «por confirmar» nunca sustituye a la atribución.

### 3.2 Contrato de datos

Cerrado en la versión 1 por el paquete F0-1. La referencia es [contrato.md](contrato.md), con los esquemas en `schemas/` y el validador en `scripts/validar.py`. Un archivo por entidad, por brecha, por fuente y por taxonomía.

Diferencias con el primer borrador de este plan:

- **Atribución por dato.** Cada tipo de dato, cifra, vector y hecho apunta a las citas que lo respaldan, y cada cita dice quién habla. En un mismo caso la entidad puede confirmar la filtración y solo el atacante afirmar qué datos y cuántas personas.
- **Varias cifras de afectados**, aunque se contradigan.
- **Puntajes y reputación no se guardan en las fichas.** Se calculan al construir el sitio (F0-3) y desde los veredictos (B-8).
- **`estado_editorial`** (borrador, publicado, retirado): el sitio solo muestra lo publicado.

### 3.3 Estructura del repositorio

```
data/         registro: brechas, entidades, fuentes, taxonomías
schemas/      JSON Schema del contrato
scripts/      validador del registro
tests/        pruebas del validador y los puntajes
site/         sitio (Parte A)
monitor/      pipeline (Parte B)
docs/         este plan, criterios, decisiones
.github/      CI: validar datos, construir sitio, cron del monitor
```

### 3.4 Tecnología recomendada

| Pieza | Recomendación | Motivo |
|---|---|---|
| Sitio | Astro estático, TypeScript, desplegado en Cloudflare Pages | Mismo enfoque que las referencias; barato, rápido, buen SEO; filtros en el navegador. |
| Monitor | Python 3.12 | Mejor ecosistema para scraping, feeds y LLM. Alternativa: escribir el recolector en Go como ejercicio; el contrato de datos lo permite sin tocar lo demás. |
| Extracción | API de Claude: modelo pequeño para filtrar, modelo mayor para extraer con salida estructurada | El filtrado es alto volumen y barato; la extracción exige precisión. |
| Estado del monitor | SQLite fuera de `data/` (notas vistas, candidatos, veredictos). Guarda URL, título, fecha y hash, nunca el texto de la nota: el repositorio es público | Sin infraestructura; migrable a Postgres si crece. |
| Orquestación | GitHub Actions con cron | Sin servidores; el PR es la interfaz de revisión. |
| Avisos de lectores | Cloudflare Worker con cifrado en el navegador | Única pieza dinámica del sitio. |

El código de brechas.es es MIT y puede servir de referencia de implementación. La decisión de partir de un fork o de cero está en la sección 9.

---

## 4. Sistema de puntajes

Cerrado en la versión 1 por el paquete F0-3. La metodología completa, con ejemplos calculados a mano, está en [puntajes.md](puntajes.md) y el código en `scripts/puntajes.py`. Todos se calculan desde la ficha con funciones puras.

| Puntaje | Qué mide | Resultado |
|---|---|---|
| 4.1 Riesgo | Daño posible para la persona, según el dato más grave | Nivel confirmado y nivel potencial, por separado |
| 4.2 Verificación | Qué tan establecido está el caso. Es un estado de la ficha, no un cálculo | Ver [contrato.md](contrato.md) |
| 4.3 Escala | Personas afectadas | 0 a 7, con quién respalda la cifra |
| 4.4 Comunicación | Cómo respondió la entidad | 0 a 100, con cobertura, mínimo y máximo |
| 4.5 Confianza | Cuántas fuentes independientes y qué tan fiables | 0 a 0,99 |

Cambios frente al borrador:

- Lo que afirma solo el atacante o la prensa no cuenta como riesgo confirmado.
- La comunicación no se evalúa en casos sin confirmar o desmentidos, y no se publica con menos de 50 % de cobertura.
- Una demora medida desde el incidente, sin fecha de detección, no penaliza a la entidad.
- Se descartó el índice compuesto: «las más graves» se ordena por riesgo y luego escala.

---

## 5. Parte B: monitor de noticias

### 5.1 Etapas

| Etapa | Qué hace | Salida |
|---|---|---|
| 1. Recolectar | Lee cada fuente según su método (RSS, sitemap, HTML, API). Deduplica por URL canónica y hash de contenido. | `articulos` |
| 2. Filtrar | Palabras clave para descartar barato; luego un clasificador LLM: ¿describe una brecha o exposición de datos con entidad peruana o personas en Perú? | `relevante` sí/no con motivo |
| 3. Extraer | LLM con salida estructurada al contrato 3.2. Cada campo lleva la cita textual que lo respalda y quién la dijo; campo sin cita queda en null. El resumen atribuye y no agrega valoraciones (sección 11). | borrador de ficha |
| 4. Resolver entidad | Empareja con `data/entidades/` por nombre, alias y RUC; propone una entidad nueva si no existe. | `entidad` |
| 5. Agrupar | ¿Es un incidente nuevo, una novedad de uno existente o un duplicado? Compara entidad, ventana de fechas y similitud del resumen. | candidato nuevo o actualización |
| 6. Puntuar | Aplica la sección 4 y calcula la confianza desde las fuentes. | `puntajes` |
| 7. Proponer | Abre o actualiza un PR con el YAML, las citas y un resumen para quien revisa. | PR |
| 8. Aprender | Al fusionar o cerrar el PR registra el veredicto y actualiza la reputación de las fuentes. | `reputacion` |

### 5.2 Fuentes iniciales (semilla, se amplía sola)

| Nivel base | Tipo | Ejemplos |
|---|---|---|
| A (0,95) | Oficial | ANPD y MINJUSDH en gob.pe (noticias y resoluciones), alertas integradas del CNSD, El Peruano, comunicados de SBS, Indecopi y Osiptel, comunicados de la propia entidad |
| B (0,80) | Prensa nacional e investigación | El Comercio, Gestión, RPP, La República, Infobae Perú, Ojo Público, IDL-Reporteros, Convoca |
| B (0,80) | Especializada | DataBreaches.net, BleepingComputer, The Record, medios regionales de ciberseguridad, boletines de estudios de abogados sobre datos personales |
| C (0,60) | Prensa regional y agregadores | Diarios regionales, portales tecnológicos |
| D (0,40) | Investigadores y sociedad civil en redes | Cuentas de investigadores de seguridad, Hiperderecho |
| E (0,25) | Afirmaciones de atacantes | Rastreadores públicos de anuncios de ransomware. Solo se registra que la afirmación existe; nunca se accede ni se enlaza al material |

La lista real, con endpoints comprobados y términos de uso, está en `data/fuentes/` y se explica en [fuentes.md](fuentes.md).

### 5.3 Reputación de fuentes

Cada fuente tiene un puntaje entre 0 y 1 que parte de su nivel base y se ajusta con evidencia.

- **Precisión**: media de una distribución Beta. `puntaje = (a0 + aciertos) / (a0 + b0 + aciertos + rechazos)`, con `a0` y `b0` fijados por el nivel base y equivalentes a unas 10 observaciones. Un acierto es un candidato aceptado en revisión; un rechazo, uno descartado por falso o no relacionado.
- **Primicia**: suma cuando la fuente fue la primera en reportar un caso luego confirmado.
- **Originalidad**: una nota que solo reproduce a otra no cuenta como fuente independiente (se detecta por similitud de texto y por la cita).
- **Correcciones**: resta cuando un caso aceptado tuvo que corregirse por un error originado en esa fuente.
- **Decaimiento**: las observaciones antiguas pesan menos, para que la reputación refleje el comportamiento reciente.

**Confianza de un caso** con fuentes independientes de puntajes `p1…pn`: `1 − ∏(1 − pi)`. Un medio que solo recoge al atacante aporta 0,25 como máximo (ver [puntajes.md](puntajes.md)). Una fuente oficial o el comunicado de la entidad basta para llevarlo a revisión como «confirmado»; una sola fuente de nivel D o E lo deja en «reportado» o «afirmado por atacante».

**Descubrimiento de fuentes**: cuando una ficha aceptada cita un dominio que no está en `data/fuentes/`, el monitor propone agregarlo en nivel C. Las fuentes cuyo puntaje cae bajo un umbral pasan a revisión manual y dejan de generar candidatos por sí solas.

### 5.4 Medición de calidad

Conjunto de evaluación fijo: unas 100 notas etiquetadas a mano (brecha en Perú, brecha fuera de Perú, nota de seguridad sin brecha, ruido). Se miden precisión y exhaustividad del filtro, exactitud por campo de la extracción y acierto del agrupamiento. Ningún cambio de prompt o de modelo se fusiona si empeora estas cifras.

---

## 6. Parte A: sitio

### 6.1 Etapas

| Fase | Contenido |
|---|---|
| A1. MVP | Portada, listado con filtros (año, riesgo, verificación, sector, tipo de dato, público o privado), ficha de brecha, ficha de entidad, `/criterios/`, aviso legal, RSS, sitemap, SEO |
| A2. Ciudadano | Guías por tipo de dato peruano; plantilla de solicitud de derecho de acceso (Ley 29733; 20 días hábiles) y ruta de reclamo ante ANPD, Indecopi o SBS; «Mis entidades» guardado solo en el navegador |
| A3. Análisis | Estadísticas del registro, `/plazos/` con los días entre hechos, `/sanciones/` en UIT y soles, `/proveedores/`, informe anual |
| A4. Participación | Formulario de aviso cifrado, canal de descargo para entidades, canal de Telegram y de WhatsApp |
| A5. Datos abiertos | Descarga CSV y JSON, API de solo lectura, servidor MCP |

### 6.2 Requisitos transversales

- Sin cookies ni rastreo; analítica agregada sin datos personales o ninguna.
- Accesible (WCAG AA), usable en móvil con conexión lenta, modo claro y oscuro.
- Cada cifra del sitio se calcula desde `data/`; nada se escribe a mano.
- Textos de las fichas en lenguaje llano, sin jerga de seguridad.

---

## 7. Funcionalidades nuevas propuestas

Ordenadas por relación entre valor y esfuerzo.

1. **Índice de transparencia por entidad.** Ranking público del puntaje de comunicación (4.4), con mejores y peores respuestas. Solo entran casos con cobertura de 70 o más. Es noticia por sí mismo y genera un incentivo para las entidades.
2. **Reloj de avisos.** Por caso: días entre la detección y cada aviso con fecha y fuente (autoridad, personas, público), con el plazo de 48 horas como referencia desde el 31 de marzo de 2025. No se publica un porcentaje de cumplimiento (ver [normas.md](normas.md)).
3. **Alertas por entidad.** El lector elige sus entidades y recibe aviso por Telegram, correo o notificación web cuando aparece una ficha. La lista para el cruce local sigue sin salir del navegador; la suscripción es explícita y mínima.
4. **Solicitudes de acceso a la información pública.** Para entidades estatales, envío sistemático de pedidos por la Ley 27806 preguntando por incidentes notificados, con publicación de las respuestas. Produce fuente primaria propia, que ninguna referencia tiene.
5. **Mapa por departamento.** Gobiernos regionales, municipalidades, hospitales y universidades geolocalizados; da cobertura a prensa regional.
6. **Estado bajo la lupa.** Panel de brechas del sector público por nivel de gobierno, con proveedores tecnológicos del Estado repetidos entre casos.
7. **Boletín semanal y resumen mensual** generados desde el registro, y **widget embebible** para que los medios inserten la ficha o un contador.
8. **«¿Qué pasó después?»** Seguimiento a 30, 90 y 365 días: sanción, denuncia, cambios anunciados, promesas cumplidas. El monitor reabre los casos en esas fechas.
9. **Observatorio de afirmaciones de atacantes.** Casos anunciados por grupos de ransomware contra entidades peruanas, claramente rotulados como no confirmados y sin enlaces.
10. **Guía para organizaciones.** Qué hacer en las primeras 48 horas, con plantilla de comunicado. Atrae a responsables de datos y pymes, y sube el estándar que mide el índice.
11. **Comparativa regional.** Esquema compatible con brechas.es y filtraciones.ar para comparar sectores y tiempos de aviso entre países.
12. **Versión en quechua** de las guías ciudadanas.

---

## 8. Paquetes de trabajo para agentes

Formato: **ID — nombre** · depende de · entregable · terminado cuando.

### Fase 0 — Fundamentos (F0-1 bloquea todo lo demás)

- **F0-1 — Contrato de datos.** Depende de: nada. Entrega: `schemas/*.json`, `data/taxonomias/*.yaml`, validador en CI, tres fichas de ejemplo. Terminado cuando el validador rechaza fichas mal formadas y acepta los ejemplos.
- **F0-2 — Criterios editoriales y datos legales de referencia.** *(Hecho; falta la [revisión de un abogado](revision-legal.md).)* Depende de: nada. No bloquea la Fase 0 ni el monitor; hace falta antes de publicar el sitio y de construir el reloj de avisos, las guías y las sanciones. Entrega: `docs/criterios.md` (qué se publica y qué no, reglas de la sección 11, procedimiento de descargo y rectificación) y una tabla corta de normas (`docs/normas.md`) contrastada con el texto oficial. Terminado cuando cada afirmación legal cita la norma y el artículo.
- **F0-3 — Especificación de puntajes.** Depende de: F0-1. Entrega: `docs/puntajes.md` y funciones puras con pruebas para riesgo, escala, comunicación y confianza. Terminado cuando hay casos de prueba para cada regla y los puntajes de los ejemplos coinciden a mano.
- **F0-4 — Semilla histórica.** Depende de: F0-1 y las reglas de la sección 11. Entrega: 30 a 50 brechas peruanas documentadas desde 2019, cargadas a mano con fuentes. Terminado cuando todas pasan el validador y cada una tiene al menos una fuente de nivel A o B. Sirve también de base para el conjunto de evaluación de B-7.

### Parte A — Sitio

- **A-1 — Esqueleto y diseño.** *(Construido; falta activar el despliegue, ver [site/README.md](../site/README.md).)* Depende de: F0-1. Entrega: proyecto en `site/`, sistema de diseño, carga de `data/`, despliegue de vista previa. Terminado cuando construye en CI y despliega.
- **A-2 — Registro y fichas.** *(Hecho.)* Depende de: A-1, F0-3. Entrega: portada, listado con filtros, ficha de brecha, ficha de entidad. Terminado cuando los filtros funcionan sin servidor y las fichas muestran los tres ejes.
- **A-3 — Criterios, legal, RSS, SEO.** *(Hecho; faltan el responsable y el contacto: ver «Lanzar» en [site/README.md](../site/README.md).)* Depende de: A-1, F0-2. Entrega: páginas estáticas, `rss.xml`, sitemap, metadatos y datos estructurados. Incluye una página de correcciones y retiros, y el responsable con su dirección.
- **A-4 — Guías ciudadanas y plantillas.** *(Hecho: 11 guías para los 23 tipos de dato.)* Depende de: F0-2. Entrega: una guía por tipo de dato y el generador de solicitud de acceso.
- **A-5 — Mis entidades.** *(Hecho.)* Depende de: A-2. Entrega: lista local y cruce de datos expuestos, sin enviar nada al servidor.
- **A-6 — Estadísticas y vistas derivadas.** Depende de: A-2. Entrega: estadísticas, plazos entre hechos, sanciones, proveedores.
- **A-7 — Avisos y descargos.** Depende de: A-1, F0-2. Entrega: formulario cifrado, Worker receptor, cola de entrada hacia el monitor (B-8).
- **A-8 — Datos abiertos, API y MCP.** Depende de: A-2. Entrega: exportaciones, API de lectura con límite por IP, servidor MCP.

### Parte B — Monitor

- **B-1 — Inventario de fuentes.** *(Hecho: 31 automáticas y 7 manuales.)* Depende de: F0-1. Entrega: `data/fuentes/*.yaml` con al menos 25 fuentes, método de recolección comprobado y nota sobre términos de uso.
- **B-2 — Recolector.** *(Hecho: lee las 31 fuentes cada 2 horas o menos, si GitHub no se salta corridas; ver [recolector.md](recolector.md).)* Depende de: B-1. Entrega: adaptadores RSS, sitemap y HTML; deduplicación; almacenamiento en SQLite; respeto de `robots.txt` y límites de frecuencia. Terminado cuando corre programado y es idempotente. Debe cumplir las reglas de [fuentes.md](fuentes.md): corre al menos cada 3 horas y no guarda el texto de las notas en el repositorio.
- **B-3 — Filtro de relevancia.** *(Hecho, ver [filtro.md](filtro.md); su calidad la mide B-7.)* Depende de: B-2. Entrega: prefiltro por palabras clave y clasificador LLM con motivo. Las fuentes con `ia: rechaza` usan solo palabras clave y pasan a una persona.
- **B-4 — Extractor.** *(Hecho: usa Haiku, que cumple los mínimos sin recurrir a un modelo mayor; ver [extractor.md](extractor.md).)* Depende de: B-3, F0-1. Entrega: extracción al esquema con cita por campo y validación.
- **B-5 — Resolución de entidades y agrupamiento.** *(Hecho con reglas, sin modelo; ver [agrupacion.md](agrupacion.md).)* Depende de: B-4. Entrega: emparejamiento con entidades existentes y decisión nuevo, novedad o duplicado.
- **B-6 — Puntuación y generación de PR.** *(Hecho; ver [propuestas.md](propuestas.md). Las dudas sin ficha van a una [bandeja](bandeja.md).)* Depende de: B-5, F0-3. Entrega: PR automático con YAML, citas, puntajes y lista de verificación para quien revisa.
- **B-7 — Evaluación.** *(Hecho, ver [evaluacion.md](evaluacion.md).)* Depende de: F0-4, B-3. Entrega: conjunto etiquetado, script de métricas, umbral en CI.
- **B-8 — Reputación y retroalimentación.** Depende de: B-6. Entrega: registro de veredictos, reglas propuestas a partir de las decisiones de la [bandeja](bandeja.md), cálculo de reputación (5.3), descubrimiento de fuentes, ingreso de avisos de lectores como pistas.
- **B-9 — Seguimiento de casos.** Depende de: B-5. Entrega: búsqueda dirigida de novedades de casos abiertos y revisiones a 30, 90 y 365 días.

### Fase final — Diferenciadores

- **D-1** Índice de transparencia y reloj de avisos (depende de A-6, F0-3).
- **D-2** Alertas por entidad (depende de A-5).
- **D-3** Solicitudes de acceso a la información pública (depende de F0-2).
- **D-4** Mapa por departamento (depende de A-6).
- **D-5** Boletín y widget (depende de A-8).

### Orden y paralelismo

```
F0-1 ─┬─► F0-3 ─┬─► A-2 ─► A-5, A-6, A-8 ─► D-*
      │         └─► B-6
      ├─► F0-4 ─► B-7
      ├─► A-1 ─► A-3, A-7
      └─► B-1 ─► B-2 ─► B-3 ─► B-4 ─► B-5 ─► B-6 ─► B-8, B-9

F0-2 ─► A-3, A-4, A-7, D-3 y todo lanzamiento público
```

Tras F0-1, las ramas A y B avanzan en paralelo; F0-2 corre aparte. Primer hito visible: A-1 a A-3 con la semilla de F0-4 (sitio público con registro manual). Segundo hito: B-1 a B-6 (el monitor propone candidatos). Tercer hito: B-8 (el ciclo se cierra y las fuentes empiezan a puntuarse).

---

## 9. Decisiones abiertas

| Decisión | Recomendación | Alternativa |
|---|---|---|
| Base del sitio | Empezar de cero en Astro, usando brechas.es (MIT) como referencia de implementación | Fork directo, como hizo brechasar.com: más rápido, menos identidad propia |
| Lenguaje del monitor | Python | Go para el recolector |
| Publicación | Siempre con revisión humana | Autopublicar casos con fuente oficial cuando la precisión medida supere un umbral |
| Casos sin confirmar | Publicarlos con su estado visible | Publicar solo confirmados: menos riesgo legal, menos cobertura |
| Afirmaciones de atacantes | Sección separada y rotulada | No incluirlas |
| Licencias | Código MIT, datos CC BY 4.0 | Datos con restricción de uso comercial |
| Responsable legal | Definir quién firma el sitio y atiende descargos. **Obligatorio:** la Ley 26775, art. 2, exige mostrar su nombre y dirección | Consultar si puede ser una persona jurídica |
| Dominio y nombre | **Decidido:** `brechas.org.pe`, con DNS en Cloudflare. El nombre sigue siendo brechasperu | — |

---

## 10. Riesgos

- **Legal**: atribuir una brecha no ocurrida. Se mitiga con estados de verificación, fuentes citadas, revisión humana, descargo y un procedimiento de corrección con registro público de cambios.
- **Cobertura desigual**: lo que no sale en prensa no entra. Se dice en cada página de cifras; las solicitudes de acceso a la información (D-3) y los avisos de lectores lo compensan en parte.
- **Fragilidad del scraping**: los sitios cambian. Se prefieren RSS y sitemaps, con alerta cuando una fuente deja de entregar.
- **Costo de LLM**: prefiltro barato antes del modelo, caché por hash de contenido, tope de gasto diario.
- **Carga de revisión**: una sola persona revisando. El PR debe poder aprobarse en menos de dos minutos, con las citas a la vista.
- **Seguridad del propio sitio**: un registro de brechas es un blanco. Sitio estático, sin base de datos expuesta, sin datos personales que robar.

---

## 11. Reglas de redacción y su base legal

No es asesoría legal. Un abogado debe revisar estas reglas, el índice de transparencia y los casos sin confirmar antes del lanzamiento.

### 11.1 Qué dice la jurisprudencia

Leído en el texto de las sentencias, salvo el Acuerdo Plenario, consultado a través de las resoluciones que lo transcriben.

- **Acuerdo Plenario 3-2006/CJ-116, f. 12.** En el reportaje neutral la diligencia se cumple constatando que la declaración existió, no que sea verdadera. Exige persona «debidamente identificada», que no sea una fuente genérica, y ninguna opinión propia. Si el medio asume la información como suya, el deber de contrastar se exige «en todo su rigor». No se protege a quien transmite «como hechos verdaderos simples rumores carentes de toda constatación» ni las «insinuaciones insidiosas».
- **TC, Exp. 00098-2022-PA/TC (Sentencia 268/2023), ff. 8 a 12.** Aplica la doctrina y exonera al medio, incluso de rectificar. Requisitos: declaraciones atribuidas a personas determinadas y medio como mero transmisor. Citando al TC español: si se reelabora la noticia, o si el medio la provoca (periodismo de investigación), no hay reportaje neutral. Un cumplimiento imperfecto reduce la protección de forma gradual.
- **TC, Exp. 01708-2019-PA/TC (Sentencia 87/2022).** La demanda se declaró improcedente por la suma de votos individuales. El desarrollo más citado de la doctrina está en el voto de un magistrado. Conviene citar como apoyo principal la 00098-2022.

### 11.2 Qué cubre y qué no cubre a este proyecto

| Contenido | ¿Reportaje neutral? |
|---|---|
| «Según Gestión (fecha), la entidad X confirmó…», con enlace | Sí, si es fiel y sin valoración |
| Resumen propio o de LLM que funde varias notas | Dudoso: es reelaboración. Cada hecho debe ir atribuido |
| Afirmación de un atacante anónimo | Probablemente no: falta una persona identificada. Apoyarse en el medio o investigador identificado que la reportó |
| Aviso de un lector | No: no publicar sin otra fuente |
| Puntajes e índice de transparencia | No: es contenido propio. Debe sostenerse en hechos verificados y metodología pública. «Incumplió las 48 horas» no se publica |
| Investigación propia (pedidos de acceso a la información) | No: se exige contraste completo |

### 11.3 «Presunto», «no confirmado», «por confirmar»

No se encontró norma que los prohíba ni fallo peruano que los reconozca como eximente. Ayudan a no presentar un rumor como hecho, pero no reemplazan la fuente ni la diligencia.

| Evitar | Usar |
|---|---|
| «Presunta filtración en X» sin más | «Gestión reportó el 3 de marzo una presunta filtración en X. La entidad no se ha pronunciado» |
| «Por confirmar» como única advertencia | «Sin confirmación de la entidad ni de la ANPD al 5 de marzo» |
| «X habría ocultado la brecha» | «No encontramos un comunicado de X al 5 de marzo» |
| «X incumplió la ley» | «Pasaron 9 días entre la detección y el aviso, según las fechas citadas» |

- La etiqueta de estado lleva **fecha** y **quién falta que confirme**, y se revisa a los 30 días. Un caso no queda «por confirmar» indefinidamente.
- La advertencia va en el título y en la tarjeta del listado, no solo dentro de la ficha.
- Un caso con una única fuente de nivel D o E no se publica en el registro principal.
- Se registra qué se hizo para contrastar: fuentes consultadas, consulta a la entidad y fecha.

### 11.4 Rectificación

La Ley 26775 (texto de la Ley 26847) da 15 días naturales para pedirla y 7 a un medio diario para publicarla. El Tribunal Constitucional la extiende a las páginas web como precedente vinculante (03362-2004-PA/TC, f. 10). El procedimiento está en [criterios.md](criterios.md) y el detalle, en [normas.md](normas.md).
