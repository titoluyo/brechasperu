// Lanza el recolector desde Cloudflare cuando el repositorio es privado. Ahí el flujo Reloj no puede
// esperar sin gastar minutos, y GitHub se salta casi todas las citas de su cron.
// Cómo instalarlo: docs/traslado.md. Variable: REPO («dueño/nombre»). Secreto: GITHUB_TOKEN.
export const TODAS = "7 */3 * * *";
export const ANDINA = "37 1-22/3 * * *"; // su feed solo guarda unas dos horas de notas

export default {
  async scheduled(cita, env) {
    // Una cita que no esté aquí lee todo: es mejor gastar de más que dejar de leer.
    const fuentes = cita.cron === ANDINA ? "andina" : "";
    let falla;
    for (const espera of [0, 10, 30]) {
      await new Promise((listo) => setTimeout(listo, espera * (env.SEGUNDO ?? 1000)));
      try {
        const r = await fetch(`https://api.github.com/repos/${env.REPO}/actions/workflows/recolector.yml/dispatches`, {
          method: "POST",
          headers: { Authorization: `Bearer ${env.GITHUB_TOKEN}`, Accept: "application/vnd.github+json", "User-Agent": "reloj" },
          body: JSON.stringify({ ref: "main", inputs: { minutos: "85", fuentes } }),
        });
        if (r.ok) return;
        falla = `GitHub respondió ${r.status}`;
        if (r.status < 500 && r.status !== 429) break; // reintentar no arregla un permiso ni un nombre mal puesto
      } catch (e) {
        falla = String(e);
      }
    }
    throw new Error(falla); // así sale como error en los registros del Worker
  },
};
