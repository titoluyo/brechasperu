const ENTIDAD: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" };
/** Escapa texto para XML y quita los caracteres de control que XML no admite. */
export const escaparXml = (t: string): string =>
  t.replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, "").replace(/[&<>"]/g, (c) => ENTIDAD[c]!);

/** JSON que se puede poner dentro de <script> sin que un texto lo cierre. */
export const jsonSeguro = (dato: unknown): string => JSON.stringify(dato).replace(/</g, "\\u003c");

/** Mediodía en Lima, para que la fecha no cambie de día según la zona horaria del lector. */
export const fechaRss = (fecha: string): string => new Date(`${fecha}T12:00:00-05:00`).toUTCString();
