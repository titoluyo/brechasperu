# Fuentes del monitor

El catálogo está en `data/fuentes/`: 31 fuentes que se leen solas y 7 que revisa una persona. Cada ficha trae el endpoint, la fecha en que se comprobó y qué dicen sus términos de uso.

| Nivel | Automáticas |
|---|---|
| A, oficial | ANPD, Centro Nacional de Seguridad Digital, PCM, Indecopi, Osiptel, Reniec, Mininter, SMV, Defensoría, El Peruano |
| B, prensa e investigación | Andina, El Comercio, Gestión, Correo, RPP, La República, Infobae Perú, Canal N, Salud con lupa |
| B, especializada | DataBreaches.net, BleepingComputer, The Record |
| C | Trome, Wayka, Cutivalú, El Búho, Segu-Info, DPL News |
| D | Hiperderecho |
| E, dicho por atacantes | Ransomware.live, RansomLook |

**Manuales:** OjoPúblico, IDL-Reporteros, Convoca, Expreso, Perú21, Exitosa y LP Derecho. El motivo está en cada ficha. La SBS quedó fuera: su web no entrega contenido a lectores automáticos y su página en gob.pe no lista noticias.

El nivel es un punto de partida puesto a mano. B-8 lo ajustará con los aciertos y errores de cada fuente.

## Comprobar

`python scripts/comprobar_fuentes.py` lee cada endpoint y verifica que:

- `robots.txt` lo permite;
- responde, sin redirigir a otro dominio;
- trae notas con título y fecha, de su propio dominio, y alguna de los últimos 45 días;
- el campo `ia` coincide con lo que dice `robots.txt`.

Tarda cerca de un minuto porque espera 5 segundos entre pedidos a un mismo sitio. No corre en cada push, para no depender de sitios ajenos. En GitHub se lanza a mano desde Actions, «Comprobar fuentes».

## Reglas para el recolector (B-2)

Cómo las cumple: [recolector.md](recolector.md).

1. **Solo lo permitido.** Si `robots.txt` cierra un endpoint o el sitio pide una comprobación de navegador, la fuente pasa a manual. No se elude.
2. **No se guarda el texto de las notas** en el repositorio, que es público. Casi todos los medios prohíben reproducir sus contenidos. Se guardan URL, título, fecha y hash; en la ficha van solo citas breves con su fuente.
3. **`ia: rechaza`** (RPP, El Búho, DataBreaches, BleepingComputer): su `robots.txt` excluye a rastreadores de IA. El título se filtra con palabras clave y la nota la lee una persona.
4. **Atacantes:** se toman solo nombre y fecha. Se descartan el enlace, las capturas y la descripción. Sirve de pista; sin otra fuente no se publica.
5. **Frecuencia: cada 3 horas o menos.** Andina y DPL News solo muestran las últimas 4 horas. Ransomware.live admite un pedido por minuto.
6. **Un fallo aislado no detiene la corrida.** Se registra y se reintenta en la siguiente. El 1 de enero de 2027 las 31 respondieron desde GitHub, pero Wayka falló en la primera de dos pruebas.

## Límites conocidos

- **Mismo dueño.** El Comercio, Gestión, Correo y Trome son del mismo grupo y pueden republicarse entre sí. El puntaje de confianza los cuenta hoy como fuentes independientes. Lo debe resolver B-8 o una revisión de `puntajes.md`.
- **Términos sin leer.** Cada ficha dice cuándo no los encontramos o no pudimos abrirlos.
- **Poca prensa regional.** Solo Piura (Cutivalú) y Arequipa (El Búho).
