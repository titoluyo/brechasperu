# Traslado a una organización y repositorio privado

Lo hace quien administra el proyecto, antes de lanzar. Hoy las fichas, sus versiones anteriores y la cuenta personal están a la vista en GitHub.

**El código ya no depende de la cuenta** y los flujos detectan solos si el repositorio es privado.

## 1. Mover el repositorio

1. Crear la organización `brechasperu` en GitHub, con un correo del dominio. En People, dejar la membresía propia como **Private**.
2. En el repositorio: Settings → General → Danger Zone → **Transfer ownership**.
3. En el mismo lugar, **Change visibility → Private**.
4. Comprobar que siguen los secretos `ANTHROPIC_API_KEY` y `CLOUDFLARE_API_TOKEN`, las variables y el permiso de Actions para crear pull requests. En la organización ese permiso también se activa aparte.
5. Instalar la aplicación de Claude en la organización, si se va a seguir trabajando con ella.
6. Lanzar a mano `Validar registro`, `Sitio` y `Recolector`, y ver que terminen bien.

Lo que fue público pudo copiarse antes. Hacerlo privado evita accesos nuevos, no borra copias ajenas.

## 2. Instalar el reloj del monitor

Hacerlo **el mismo día**, después de cambiar la visibilidad. En un repositorio privado gratuito el flujo `Reloj` no funciona, y el cron de GitHub corre solo unas pocas veces al día. Lo reemplaza un Worker de Cloudflare, sin costo. Qué cambia y cuánto gasta está en [recolector.md](recolector.md#si-el-repositorio-es-privado).

1. **Token de GitHub.** Settings de tu cuenta → Developer settings → Fine-grained tokens → Generate. *Resource owner*: la organización. *Repository access*: solo este repositorio. *Permissions*: **Actions, Read and write**, y nada más. Anotar cuándo vence: ese día el monitor pasa a depender del cron.
2. **Worker.** En Cloudflare, Workers & Pages → Create → Worker, nombre `reloj`. Reemplazar su código por el de [`monitor/reloj-privado.mjs`](../monitor/reloj-privado.mjs) y desplegar.
3. **Ajustes del Worker**, en Settings:
   - Variable de texto `REPO`: la organización y el nombre, por ejemplo `brechasperu/brechasperu`.
   - Secreto `GITHUB_TOKEN`: el token del paso 1. No pegarlo en ningún otro lado.
   - Dos *Cron Triggers*: `7 */3 * * *` y `37 1-22/3 * * *`. Tienen que ser exactamente esos.
   - Desactivar la dirección `workers.dev`: no hace falta.
4. **Comprobar** que tras la siguiente cita aparece en Actions una corrida de `Recolector`. Si no, los registros del Worker dicen qué respondió GitHub.

## 3. Autoría de los commits

Todo el historial hasta aquí está a nombre de una cuenta genérica. Para trabajar desde un equipo propio:

```bash
git config user.name "brechasperu"
```

```bash
git config user.email "rectificacion@brechaspe.com"
```

Al fusionar desde la web de GitHub, el commit lleva la cuenta que fusiona. En Settings → Emails de esa cuenta, activar **Keep my email addresses private**.

## 4. Dominio

**Hecho.** El WHOIS de `brechaspe.com`, revisado el 2 de enero de 2027, no muestra nombre, correo ni dirección: solo «Lima, PE» y el contacto de Cloudflare. Vence el 2 de enero de 2028; conviene dejar activa la renovación automática.

Falta revisar el de `brechas.org.pe`, el dominio anterior. Ya no se usa, pero figura en el historial del repositorio y su registro podría mostrar datos personales.

## 5. Vistas previas antiguas

`vista-previa.brechasperu.pages.dev` y cada despliegue anterior siguen en línea con las rutas y puntajes de antes. En Cloudflare, borrar los despliegues antiguos del proyecto de Pages.
