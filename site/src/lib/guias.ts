// Qué hacer según el dato expuesto. Los tipos que piden lo mismo comparten guía.
// Un paso con «fuente» describe un trámite oficial y enlaza a su página. Sin «fuente», es un consejo nuestro.

/** Última vez que se leyeron las páginas oficiales enlazadas. */
export const REVISADAS = "2027-01-01";

interface Fuente { nombre: string; url: string }
export interface Paso { titulo: string; texto: string; fuente?: Fuente }
export interface Guia {
  slug: string;
  titulo: string;
  tipos: readonly string[];
  /** Qué podría hacer alguien con estos datos. */
  riesgo: string;
  ahora: readonly Paso[];
  siPaso: readonly Paso[];
}

const gob = (nombre: string, ruta: string): Fuente => ({ nombre, url: `https://www.gob.pe/${ruta}` });

const mensajes: Paso = {
  titulo: "Desconfía de quien te escriba o llame con tus datos",
  texto: "Que sepan tu nombre, tu DNI o tu dirección no prueba que sean tu banco o el Estado. Corta y llama tú al número que figura en la web oficial. No des claves ni códigos que te lleguen por mensaje.",
  fuente: gob("Fiscalía: delitos de ciberdelincuencia", "23409"),
};
const deudas: Paso = {
  titulo: "Revisa si hay créditos a tu nombre",
  texto: "El Reporte de Deudas de la SBS muestra los créditos del último mes. Como un préstamo nuevo tarda en aparecer, vuelve a mirarlo en los meses siguientes.",
  fuente: gob("SBS: reporte de deudas", "576"),
};
const lineas: Paso = {
  titulo: "Revisa qué líneas móviles hay a tu nombre",
  texto: "Checa tus Líneas, de Osiptel, las muestra con tu número de documento.",
  fuente: gob("Osiptel: Checa tus Líneas", "9162"),
};
const contrasenaUnica: Paso = {
  titulo: "Cuida la contraseña única de tu línea",
  texto: "Tu operadora la pide para cambiar el chip o contratar otra línea. El personal de la operadora no debe tener acceso a ella. Si alguien te la pide por teléfono, no la des.",
  fuente: gob("Osiptel: contraseña única", "37734"),
};
const dosPasos: Paso = {
  titulo: "Activa la verificación en dos pasos",
  texto: "Empieza por tu correo, porque desde ahí se recuperan las demás cuentas. Sigue con WhatsApp y el banco. Si puedes elegir, usa una aplicación de códigos en lugar de mensajes de texto.",
};

const credito: Paso = {
  titulo: "Aparece un préstamo o una tarjeta que no pediste",
  texto: "Ve al banco, pide que anulen la operación y presenta un reclamo. Guarda el número.",
  fuente: gob("Fiscalía: suplantación de identidad", "25712"),
};
const consumidor: Paso = {
  titulo: "El banco no lo resuelve",
  texto: "Indecopi atiende reclamos por consumos no reconocidos y problemas con tarjetas, transferencias o retiros.",
  fuente: gob("Indecopi: presentar un reclamo", "532"),
};
const lineaAjena: Paso = {
  titulo: "Hay una línea que no reconoces",
  texto: "Reclama ante la operadora por «contratación no solicitada» y guarda el código. Si es una línea pospago, debe responder en 20 días hábiles. Si no estás de acuerdo con la respuesta, puedes apelar.",
  fuente: gob("Osiptel: líneas que no reconoces", "9819"),
};
const denuncia: Paso = {
  titulo: "Alguien se hizo pasar por ti o te estafó",
  texto: "Denúncialo en una comisaría. Lleva capturas, números, enlaces y comprobantes, y no borres los mensajes originales.",
  fuente: gob("Mininter: ubica tu comisaría", "912"),
};
const extorsion: Paso = {
  titulo: "Te amenazan o te piden dinero",
  texto: "Llama al 105 y guarda los mensajes y las llamadas como prueba. Puedes pedir a tu operadora el registro de llamadas entrantes y que cambie tu número.",
  fuente: gob("Policía: llamadas de extorsión", "573"),
};

export const guias: readonly Guia[] = [
  {
    slug: "documento-de-identidad",
    titulo: "Mi DNI, otro documento o mi firma",
    tipos: ["dni", "imagen_documento", "carne_extranjeria", "firma"],
    riesgo: "Con el número solo es difícil hacer un trámite. Con la foto del documento, la firma u otros datos, alguien podría intentar pedir un crédito o una línea a tu nombre.",
    ahora: [
      deudas, lineas, contrasenaUnica,
      {
        titulo: "No saques un duplicado solo por la filtración",
        texto: "El duplicado del DNI lleva los mismos datos que el anterior, así que tu número no cambia. Pídelo si perdiste el documento o te lo robaron.",
        fuente: gob("Reniec: duplicado de DNI", "224"),
      },
      {
        titulo: "Marca las copias que entregues",
        texto: "Escribe sobre la copia para quién es, para qué trámite y la fecha, sin tapar los datos.",
      },
      mensajes,
    ],
    siPaso: [
      credito, lineaAjena, denuncia,
      {
        titulo: "También te robaron el DNI",
        texto: "Puedes denunciarlo por internet, gratis y a cualquier hora.",
        fuente: gob("Policía: denuncia digital", "11155"),
      },
      {
        titulo: "También te robaron el pasaporte",
        texto: "Puedes bloquearlo gratis por internet. El bloqueo lo anula y no se puede deshacer.",
        fuente: gob("Migraciones: bloquear el pasaporte", "150"),
      },
    ],
  },
  {
    slug: "tarjeta",
    titulo: "Mi tarjeta de crédito o débito",
    tipos: ["tarjeta_pago"],
    riesgo: "Con el número, la fecha de vencimiento y el código de seguridad, alguien podría comprar por internet.",
    ahora: [
      {
        titulo: "Llama al banco, bloquea la tarjeta y pide otra",
        texto: "Usa el número que figura al reverso de la tarjeta o en la web del banco.",
        fuente: gob("Fiscalía: cuida tus tarjetas", "25714"),
      },
      { titulo: "Revisa tus movimientos", texto: "Mira también los montos pequeños: a veces se usan para probar si la tarjeta funciona. Activa los avisos de consumo en la aplicación del banco." },
      {
        titulo: "Apaga las compras por internet cuando no las uses",
        texto: "Si tu banco lo permite, actívalas solo para comprar.",
        fuente: gob("Fiscalía: cuida tus tarjetas", "25714"),
      },
      mensajes,
    ],
    siPaso: [
      { titulo: "Hay un consumo que no reconoces", texto: "Avisa al banco de inmediato, bloquea la tarjeta y presenta un reclamo. Anota la hora de la llamada y el número del reclamo." },
      consumidor, denuncia,
    ],
  },
  {
    slug: "cuenta-bancaria",
    titulo: "Mi cuenta bancaria, CCI o movimientos",
    tipos: ["cuenta_bancaria", "movimientos_financieros"],
    riesgo: "El número de cuenta o el CCI sirve para depositarte, no para sacar dinero. El riesgo es que alguien use tu saldo o tus movimientos para hacerse pasar por tu banco.",
    ahora: [
      mensajes,
      { titulo: "Cambia la clave del banco si la usas en otro sitio", texto: "Entra escribiendo la dirección del banco o desde su aplicación, nunca desde un enlace que te enviaron." },
      { titulo: "Activa los avisos y revisa los límites", texto: "Pide que te avisen de cada operación. Si tu banco lo permite, baja el monto máximo de transferencia." },
      deudas,
    ],
    siPaso: [
      { titulo: "Hay una operación que no hiciste", texto: "Llama al banco de inmediato, pide que bloqueen la cuenta y presenta un reclamo. Anota la hora y el número." },
      consumidor, denuncia, extorsion,
    ],
  },
  {
    slug: "contrasena",
    titulo: "Mi contraseña",
    tipos: ["contrasena"],
    riesgo: "Alguien podría probar la misma contraseña en tu correo, tus redes y tu banco.",
    ahora: [
      { titulo: "Cámbiala en todos los sitios donde la uses", texto: "Primero el correo, luego el banco y después lo demás. Cambiar solo un número al final no sirve." },
      {
        titulo: "Usa una distinta en cada sitio",
        texto: "Un gestor de contraseñas las crea y las recuerda por ti.",
        fuente: gob("Fiscalía: no repitas tus contraseñas", "25712"),
      },
      dosPasos,
      { titulo: "Cierra las sesiones abiertas", texto: "En la configuración de seguridad de cada cuenta, cierra las sesiones que no reconozcas. Comprueba que el correo y el teléfono de recuperación sigan siendo tuyos." },
    ],
    siPaso: [
      { titulo: "Ya no puedes entrar a tu cuenta", texto: "Usa la recuperación de cuenta del propio servicio. Avisa a tus contactos por otra vía, porque podrían pedirles dinero en tu nombre." },
      denuncia,
    ],
  },
  {
    slug: "clave-sol",
    titulo: "Mi Clave SOL",
    tipos: ["clave_sol"],
    riesgo: "Sunat considera tuyo y válido todo lo que se haga con tu Clave SOL.",
    ahora: [
      {
        titulo: "Cambia la clave",
        texto: "Entra a Sunat Operaciones en Línea, abre el menú junto a tu nombre y elige «Cambiar clave».",
        fuente: gob("Sunat: cambiar la clave", "1183"),
      },
      {
        titulo: "O pide una nueva",
        texto: "Sunat anula la anterior y los usuarios secundarios. Tendrás que volver a crear los que use tu contador.",
        fuente: gob("Sunat: qué es la Clave SOL", "11075"),
      },
      { titulo: "Revisa qué se hizo con ella", texto: "Mira los comprobantes emitidos, las declaraciones presentadas y los datos de tu ficha RUC." },
      mensajes,
    ],
    siPaso: [
      { titulo: "Hay comprobantes o declaraciones que no hiciste", texto: "Guarda las constancias, denúncialo en una comisaría y repórtalo a Sunat con una copia de la denuncia.", fuente: gob("Mininter: ubica tu comisaría", "912") },
    ],
  },
  {
    slug: "telefono-y-correo",
    titulo: "Mi teléfono o mi correo",
    tipos: ["telefono", "correo"],
    riesgo: "Lo más probable es que recibas más llamadas y mensajes falsos. También podrían intentar quedarse con tu línea para recibir tus códigos.",
    ahora: [mensajes, contrasenaUnica, dosPasos, lineas],
    siPaso: [
      { titulo: "Tu celular se queda sin señal de pronto", texto: "Si otros celulares de tu operadora funcionan, alguien pudo cambiar tu chip. Llama a la operadora desde otro teléfono, pide que bloqueen la línea y avisa a tu banco." },
      lineaAjena, denuncia, extorsion,
    ],
  },
  {
    slug: "salud",
    titulo: "Mis datos de salud",
    tipos: ["salud"],
    riesgo: "Revelan algo íntimo que no puedes cambiar. Alguien podría usarlos para presionarte o para ofrecerte tratamientos falsos.",
    ahora: [
      { titulo: "Pregunta qué se expuso", texto: "Pide al hospital, clínica o seguro que te diga qué datos tuyos tiene y si resultaron afectados. La ley los considera datos sensibles." },
      { ...mensajes, texto: "Que conozcan tu diagnóstico no prueba que llamen de tu clínica o seguro. Corta y llama tú al número oficial. No pagues por adelantado." },
    ],
    siPaso: [
      {
        titulo: "El establecimiento no te atiende",
        texto: "Susalud recibe reclamos sobre establecimientos públicos y privados en su aplicación Susalud Contigo.",
        fuente: gob("Susalud: consultas y reclamos", "66363"),
      },
      extorsion,
    ],
  },
  {
    slug: "biometria-y-fotos",
    titulo: "Mi huella, mi rostro o mis fotos",
    tipos: ["biometrico", "fotografia"],
    riesgo: "No puedes cambiar tu huella ni tu rostro. Alguien podría usar tus fotos en perfiles falsos o combinarlas con otros datos para suplantarte.",
    ahora: [
      deudas, lineas,
      { titulo: "No dependas solo de la huella o el rostro", texto: "Usa también una clave en el banco y en las cuentas importantes. La huella que desbloquea tu celular suele guardarse en el propio equipo, así que una filtración de otra entidad no la incluye." },
      { titulo: "Busca perfiles con tu foto", texto: "Busca tu nombre y tu foto en redes y buscadores. Si encuentras un perfil falso, repórtalo en la propia plataforma." },
    ],
    siPaso: [
      credito, lineaAjena, denuncia,
      {
        titulo: "Difundieron imágenes íntimas",
        texto: "Puedes pedir ayuda y denunciarlo en el Chat 100 o llamando gratis a la Línea 100, a cualquier hora.",
        fuente: gob("MIMP: vulneración de intimidad", "52760"),
      },
    ],
  },
  {
    slug: "menores-de-edad",
    titulo: "Los datos de mi hija o hijo",
    tipos: ["datos_menores"],
    riesgo: "Alguien podría usar su nombre, su colegio o su foto para acercarse o para asustar a la familia con una emergencia falsa.",
    ahora: [
      { titulo: "Conversa sin alarmar", texto: "Explícale que alguien podría saber su nombre o su colegio sin conocerle, y que te avise si le escriben." },
      { titulo: "Acuerden una palabra secreta", texto: "Sirve para comprobar si una llamada de emergencia es real, o si de verdad enviaste a alguien a recogerle." },
      {
        titulo: "Revisen juntos sus cuentas",
        texto: "Pongan el perfil en privado, quiten a los desconocidos y no publiquen el colegio, la dirección ni los lugares que frecuenta.",
        fuente: gob("PCM: cómo actuar ante el grooming", "12801"),
      },
      { titulo: "Pregunta al colegio o a la entidad", texto: "Puedes pedir en su representación que te digan qué datos tienen y si resultaron afectados." },
    ],
    siPaso: [
      {
        titulo: "Un adulto le escribe, le pide fotos o una cita",
        texto: "No borres nada. Guarda las conversaciones y denúncialo ante la Divindat, la división de la Policía para delitos de alta tecnología.",
        fuente: gob("PCM: cómo actuar ante el grooming", "12801"),
      },
      extorsion,
    ],
  },
  {
    slug: "antecedentes-y-procesos",
    titulo: "Mis datos judiciales o policiales",
    tipos: ["judicial_policial"],
    riesgo: "Una denuncia, un proceso o una dirección pueden servir para presionarte o ubicarte. Si eres denunciante, testigo o policía, el riesgo puede ser mayor.",
    ahora: [
      { titulo: "Avisa a quien lleva tu caso", texto: "Si temes por tu seguridad, dilo por escrito al fiscal, al juzgado o a tu abogado, y pregunta qué medidas de protección puedes pedir." },
      { ...mensajes, texto: "Que alguien conozca tu expediente no prueba que trabaje en la Policía, la Fiscalía o un juzgado. Si te pide dinero para «arreglarlo», corta." },
      { titulo: "Cuida tu dirección y tus rutinas", texto: "Quita de tus redes la dirección, los horarios y las fotos que permitan ubicarte." },
    ],
    siPaso: [extorsion, denuncia],
  },
  {
    slug: "datos-personales",
    titulo: "Mi nombre, dirección, trabajo, compras u otros datos",
    tipos: ["nombre", "direccion", "fecha_nacimiento", "laboral_educativo", "placa_vehicular", "compras", "perfil"],
    riesgo: "Por separado sirven de poco. Juntos hacen más creíble una estafa: quien te llama ya sabe dónde vives, dónde trabajas o qué compraste.",
    ahora: [
      mensajes,
      { titulo: "No uses esos datos como clave", texto: "Cambia las contraseñas y preguntas de seguridad que usen tu fecha de nacimiento, tu placa o el nombre de un familiar." },
      { titulo: "Avisa en casa", texto: "Cuenta a tu familia que podrían llamar fingiendo una emergencia, un paquete o una multa. Acuerden llamarte antes de pagar." },
      deudas, lineas,
    ],
    siPaso: [credito, lineaAjena, denuncia, extorsion],
  },
];

const porTipo = new Map(guias.flatMap((g) => g.tipos.map((t) => [t, g] as const)));

/** Guías que corresponden a los datos de un caso, sin repetir y en el orden de la lista. */
export function guiasPara(tipos: readonly string[]): Guia[] {
  const elegidas = new Set(tipos.map((t) => porTipo.get(t)));
  return guias.filter((g) => elegidas.has(g));
}
