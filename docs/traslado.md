# Traslado a una organización y repositorio privado

Lo hace quien administra el proyecto, antes de lanzar. Hoy las fichas, sus versiones anteriores y la cuenta personal están a la vista en GitHub.

**El código ya no depende de la cuenta.** Lo único que cambia al hacerlo privado es la frecuencia del monitor, por los límites de GitHub.

## 1. Bajar la frecuencia del monitor

Hacerlo **antes** de cambiar la visibilidad:

- El flujo `Reloj` necesita una espera que, en el plan gratuito, solo existe en repositorios públicos. Sin ella sale en rojo y se detiene. Hay que desactivarlo en Actions.
- Un repositorio privado gratuito tiene 2000 minutos de Actions al mes. Al ritmo actual, solo el recolector gasta entre 1600 y 3000, según la actividad. Con `cron: "7 */3 * * *"` en `recolector.yml` (ocho veces al día) serían unos 500 a 750, y quedaría margen para el sitio y las pruebas.

## 2. Mover el repositorio

1. Crear la organización `brechasperu` en GitHub, con un correo del dominio. En People, dejar la membresía propia como **Private**.
2. En el repositorio: Settings → General → Danger Zone → **Transfer ownership**.
3. En el mismo lugar, **Change visibility → Private**.
4. Comprobar que siguen los secretos `ANTHROPIC_API_KEY` y `CLOUDFLARE_API_TOKEN`, las variables y el permiso de Actions para crear pull requests. En la organización ese permiso también se activa aparte.
5. Instalar la aplicación de Claude en la organización, si se va a seguir trabajando con ella.
6. Lanzar a mano `Validar registro`, `Sitio` y `Recolector`, y ver que terminen bien.

Lo que fue público pudo copiarse antes. Hacerlo privado evita accesos nuevos, no borra copias ajenas.

## 3. Autoría de los commits

Todo el historial hasta aquí está a nombre de una cuenta genérica. Para trabajar desde un equipo propio:

```bash
git config user.name "brechasperu"
```

```bash
git config user.email "legal@brechas.org.pe"
```

Al fusionar desde la web de GitHub, el commit lleva la cuenta que fusiona. En Settings → Emails de esa cuenta, activar **Keep my email addresses private**.

## 4. Dominio

Consultar el WHOIS de `brechas.org.pe` y ver qué nombre y correo muestra. Si son personales, pedir a punto.pe la opción de privacidad o cambiar el titular. No hemos comprobado qué ofrece.

## 5. Vistas previas antiguas

`vista-previa.brechasperu.pages.dev` y cada despliegue anterior siguen en línea con las rutas y puntajes de antes. En Cloudflare, borrar los despliegues antiguos del proyecto de Pages.
