// Texto de la solicitud de acceso. Cumple los requisitos del artículo 64 del reglamento de la Ley 29733.
import { fechaLarga } from "./formato.ts";

export interface Solicitud {
  entidad: string;
  nombre: string;
  documento: string;
  numero: string;
  respuesta: string;
  referencia: string;
  incidente: boolean;
  /** AAAA-MM-DD */
  fecha: string;
}

export const VACIA: Solicitud = { entidad: "", nombre: "", documento: "DNI", numero: "", respuesta: "", referencia: "", incidente: true, fecha: "" };

const LIMPIO = /\s+/g;
const dato = (valor: string, falta: string): string => valor.replace(LIMPIO, " ").trim() || `[${falta}]`;

export function redactar(s: Solicitud): string {
  const nombre = dato(s.nombre, "tu nombre completo");
  const documento = `${s.documento} ${dato(s.numero, "número")}`;
  const referencia = s.referencia.replace(LIMPIO, " ").trim();
  return [
    s.fecha ? fechaLarga(s.fecha) : "[fecha]",
    `Señores\n${dato(s.entidad, "nombre de la entidad")}`,
    "Asunto: solicitud de acceso a mis datos personales",
    `Mi nombre es ${nombre} y mi documento es ${documento}. Ejerzo el derecho de acceso que reconocen el artículo 19 de la Ley 29733, Ley de Protección de Datos Personales, y el artículo 75 de su reglamento, aprobado por el Decreto Supremo 016-2024-JUS.`,
    [
      "Les pido que me comuniquen:",
      "1. Qué datos personales míos tratan.",
      "2. De qué forma los recopilaron.",
      "3. Por qué razones los recopilaron.",
      "4. A solicitud de quién los recopilaron.",
      "5. Qué transferencias de esos datos han hecho o prevén hacer.",
    ].join("\n"),
    s.incidente && "Además, les pido que me digan si mis datos resultaron afectados por algún incidente de seguridad, cuáles fueron y qué medidas tomaron. El artículo 34 del reglamento regula la comunicación de estos incidentes a las personas afectadas.",
    referencia && `Para ubicar mis datos: ${referencia}`,
    `Pido recibir la respuesta en: ${dato(s.respuesta, "tu correo o dirección")}`,
    "El plazo máximo para responder es de 20 días hábiles desde el día siguiente de presentada esta solicitud, según el artículo 69.2 del reglamento.",
    "Adjunto una copia de mi documento de identidad.",
    `Firma: ____________________\n${nombre}\n${documento}`,
  ].filter(Boolean).join("\n\n");
}

// El nombre viaja en el fragmento, que el navegador no envía al servidor.
export const enlaceSolicitud = (entidad: string): string => `/solicitud/#${new URLSearchParams({ entidad })}`;
export const entidadDe = (fragmento: string): string => (new URLSearchParams(fragmento.replace(/^#/, "")).get("entidad") ?? "").slice(0, 150);
