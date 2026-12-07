/**
 * Textos del sitio público (portada, «Qué resuelve», «Funcionalidades» y la página de cada funcionalidad).
 * Lo que se dice aquí debe coincidir con lo que el sistema hace de verdad (backend/app): si cambia una regla
 * (umbrales, roles, reportes), actualizar también este archivo.
 */

export type IconName =
  | "chart" | "alert" | "health" | "climate" | "users" | "report"
  | "camera" | "scale" | "lab" | "shield" | "book" | "calendar" | "wifi" | "send";

type Item = { titulo: string; texto: string };

export type Funcion = {
  slug: string;
  icono: IconName;
  titulo: string;
  /** Texto corto de la tarjeta (portada y listado). */
  texto: string;
  /** Párrafo grande de la cabecera de su página. */
  lead: string;
  imagen: string;
  /** Franja amarilla bajo la cabecera: [dato, detalle]. */
  destacados: [string, string][];
  incluye: { eyebrow: string; titulo: string; texto: string; items: Item[] };
  pasos: [string, string][];
  roles: { rol: string; texto: string }[];
};

const IMG = {
  broiler: "/images/avismart-hero-broiler.webp",
  galpon: "/images/gallinas-galpon-luz.png",
  pastoreo: "/images/gallinas-pastoreo.png",
};

export const FUNCIONES: Funcion[] = [
  {
    slug: "control-diario",
    icono: "chart",
    titulo: "Control diario",
    texto: "Registra peso, mortalidad, alimento y agua sin perder el historial de la campaña.",
    lead: "Cada día el galpón deja datos: aves muertas, peso, alimento y agua. AviSmart los guarda en un solo registro por campaña y calcula los indicadores sin hojas de cálculo.",
    imagen: IMG.broiler,
    destacados: [
      ["Cuatro datos al día", "peso, mortalidad, alimento y agua"],
      ["Indicadores automáticos", "conversión, viabilidad y eficiencia"],
      ["Cuatro curvas de peso", "Ross 308, Cobb 500, Hubbard y Arbor Acres"],
      ["Funciona sin señal", "se envía al volver la conexión"],
    ],
    incluye: {
      eyebrow: "Qué registras",
      titulo: "Un registro diario que no se pierde ni se duplica.",
      texto: "El personal del galpón anota lo que pasó en el día y AviSmart lo ordena dentro de la campaña, listo para consultarlo cuando haga falta.",
      items: [
        { titulo: "Mortalidad y bajas", texto: "Las aves muertas del día con su causa. El veterinario revisa las bajas y deja su dictamen." },
        { titulo: "Peso de muestra", texto: "Pesaje a mano o con balanza conectada. AviSmart calcula el promedio, la uniformidad y el coeficiente de variación." },
        { titulo: "Alimento y fase", texto: "Los kilos consumidos y la fase de alimento: preinicio, inicio, crecimiento, acabado o retiro." },
        { titulo: "Agua consumida", texto: "Los litros del día, para seguir el consumo y notar a tiempo cuando baja." },
        { titulo: "Indicadores del lote", texto: "Aves vivas, mortalidad acumulada, conversión alimenticia y eficiencia productiva, al día." },
        { titulo: "Registro sin señal", texto: "Si en el galpón no hay internet, el registro queda guardado en el equipo y se envía solo cuando vuelve la conexión." },
      ],
    },
    pasos: [
      ["Abre el registro del día", "El operario o el productor entra desde el celular o la computadora y elige el galpón."],
      ["Anota los datos", "Mortalidad, peso de muestra, alimento y agua, en un solo formulario."],
      ["Revisa los indicadores", "AviSmart compara el peso con la curva de la línea genética y actualiza el panel del lote."],
    ],
    roles: [
      { rol: "Operario", texto: "Registra el trabajo diario del galpón." },
      { rol: "Productor", texto: "Sigue el avance de la campaña y corrige a tiempo." },
      { rol: "Médico veterinario", texto: "Consulta el historial y dictamina las bajas." },
    ],
  },
  {
    slug: "alertas-oportunas",
    icono: "alert",
    titulo: "Alertas oportunas",
    texto: "Detecta desviaciones en tus galpones y deja cada aviso disponible para su atención.",
    lead: "AviSmart revisa cada registro y cada lectura del galpón. Si algo se sale de lo esperado, crea un aviso y lo deja a la vista de quien debe atenderlo.",
    imagen: IMG.galpon,
    destacados: [
      ["Mortalidad", "sobre el umbral de la granja"],
      ["Consumo", "caída de alimento o agua"],
      ["Crecimiento", "peso fuera de la curva"],
      ["Ambiente", "temperatura, humedad y gases"],
    ],
    incluye: {
      eyebrow: "Qué vigila",
      titulo: "Avisos con motivo, fecha y responsable.",
      texto: "Cada alerta explica qué pasó y con qué valor se comparó, para que la decisión no dependa de la memoria de nadie.",
      items: [
        { titulo: "Mortalidad sobre el umbral", texto: "Avisa cuando las aves muertas del día superan el porcentaje que el veterinario definió para la granja." },
        { titulo: "Caída del consumo", texto: "Compara el alimento y el agua del día con el promedio de los tres días anteriores y avisa si bajan más de 15 %." },
        { titulo: "Peso fuera de la curva", texto: "Si el peso de muestra se aleja más de 10 % de la curva de la línea genética, queda una alerta de crecimiento." },
        { titulo: "Ambiente del galpón", texto: "Temperatura fuera del rango para la edad de las aves, humedad fuera de 50–70 % y, con los módulos del sensor, CO₂ o amoníaco altos." },
        { titulo: "Seguimiento hasta cerrarla", texto: "Cada alerta queda pendiente hasta que alguien la atiende y anota lo que hizo." },
        { titulo: "Avisos fuera del sistema", texto: "Las alertas también pueden llegar por Telegram al grupo de la granja y por correo a cada persona." },
      ],
    },
    pasos: [
      ["Llega un dato", "Un registro diario o una lectura del sensor del galpón."],
      ["AviSmart lo compara", "Con el umbral de mortalidad, la curva de peso, el consumo reciente o el rango de clima."],
      ["Alguien lo atiende", "Las alertas de salud piden la revisión del veterinario. Cada una guarda quién la atendió y qué se hizo."],
    ],
    roles: [
      { rol: "Médico veterinario", texto: "Define el umbral de mortalidad y revisa las alertas de salud." },
      { rol: "Productor", texto: "Atiende las alertas de crecimiento y ambiente y sigue cada caso." },
      { rol: "Operario", texto: "Ve los avisos del galpón y actúa en el momento." },
    ],
  },
  {
    slug: "sanidad-validada",
    icono: "health",
    titulo: "Sanidad validada",
    texto: "Ordena vacunas, tratamientos y periodos de carencia con intervención veterinaria.",
    lead: "Vacunas, tratamientos y medicamentos quedan registrados con quién los indicó, quién los aplicó y quién los validó. Así la sanidad del lote se puede demostrar, no solo recordar.",
    imagen: IMG.pastoreo,
    destacados: [
      ["Plan de vacunación", "aplicado a cada lote"],
      ["Tratamientos", "indicados por el veterinario"],
      ["Carencia controlada", "fecha libre antes de la saca"],
      ["Informe sanitario", "en PDF para cada lote"],
    ],
    incluye: {
      eyebrow: "Qué ordena",
      titulo: "Toda la sanidad del lote en un mismo lugar.",
      texto: "Desde la vacuna del primer día hasta el último tratamiento, cada paso queda con su fecha, su responsable y su validación.",
      items: [
        { titulo: "Vacunas por protocolo", texto: "El plan de vacunación se aplica al lote. Cada vacuna se registra al aplicarla y el veterinario la valida." },
        { titulo: "Tratamientos indicados", texto: "El veterinario indica el tratamiento y su duración; el equipo lo inicia en el galpón y el veterinario lo valida." },
        { titulo: "Periodos de carencia", texto: "AviSmart calcula la fecha en que el lote queda libre del medicamento, para que la saca sea segura." },
        { titulo: "Uso de antibióticos", texto: "Resume los antimicrobianos usados en cada lote para cuidar un uso responsable." },
        { titulo: "Laboratorio y visitas", texto: "Muestras de serología, cultivos o agua con sus resultados, y visitas técnicas con su informe en PDF." },
        { titulo: "Bioseguridad y medicamentos", texto: "Inspecciones, limpiezas y el libro de medicamentos con sus ingresos y salidas." },
      ],
    },
    pasos: [
      ["El veterinario indica", "Define el plan de vacunas o el tratamiento del lote."],
      ["El equipo aplica", "El productor o el operario registra cada vacuna o el inicio del tratamiento."],
      ["El veterinario valida", "Confirma lo aplicado y AviSmart controla la carencia hasta la saca."],
    ],
    roles: [
      { rol: "Médico veterinario", texto: "Indica, revisa y valida la sanidad del lote." },
      { rol: "Productor", texto: "Aplica el plan y conoce la fecha libre de carencia." },
      { rol: "Operario", texto: "Registra en el galpón lo que se aplicó." },
    ],
  },
  {
    slug: "clima-del-galpon",
    icono: "climate",
    titulo: "Clima del galpón",
    texto: "Relaciona temperatura y humedad con el comportamiento productivo del galpón.",
    lead: "Un sensor en el galpón mide la temperatura y la humedad. AviSmart compara esas lecturas con lo que las aves necesitan según su edad y con el clima de afuera.",
    imagen: IMG.broiler,
    destacados: [
      ["Sensor IoT", "lecturas automáticas del galpón"],
      ["Rango por edad", "la temperatura ideal cambia cada día"],
      ["Clima exterior", "de la zona de tu granja"],
      ["Calidad del aire", "CO₂ y amoníaco, opcionales"],
    ],
    incluye: {
      eyebrow: "Qué mide",
      titulo: "El ambiente explica muchos resultados del lote.",
      texto: "El calor, el frío o una mala ventilación se notan después en el peso y en la mortalidad. AviSmart pone el clima al lado de la producción.",
      items: [
        { titulo: "Sensor en el galpón", texto: "Un equipo ESP32 envía la temperatura y la humedad, y el panel muestra si el sensor está en línea." },
        { titulo: "Temperatura según la edad", texto: "El rango ideal se ajusta al día de vida de las aves y AviSmart avisa cuando la lectura sale de él." },
        { titulo: "Humedad recomendada", texto: "Avisa cuando la humedad sale del rango de 50 a 70 %, que afecta la cama y la respiración de las aves." },
        { titulo: "Clima de la zona", texto: "Compara el interior del galpón con el clima exterior de la ubicación de la granja." },
        { titulo: "Calidad del aire", texto: "Con los módulos opcionales del sensor, avisa si el CO₂ pasa de 3000 ppm o el amoníaco de 25 ppm." },
        { titulo: "Cámara y registro manual", texto: "Una cámara toma fotos del galpón para ver a las aves sin entrar. Sin sensor, el clima se puede anotar a mano." },
      ],
    },
    pasos: [
      ["El sensor mide", "Temperatura y humedad del galpón, de forma continua."],
      ["AviSmart compara", "Con el rango ideal para la edad de las aves y con el clima exterior."],
      ["Corriges a tiempo", "Si algo sale de rango, llega una alerta de ambiente para ventilar, calentar o revisar la cama."],
    ],
    roles: [
      { rol: "Productor", texto: "Vigila el ambiente de todos sus galpones." },
      { rol: "Operario", texto: "Ajusta la ventilación o la calefacción cuando llega un aviso." },
      { rol: "Médico veterinario", texto: "Relaciona el clima con la sanidad y el crecimiento del lote." },
    ],
  },
  {
    slug: "trabajo-por-roles",
    icono: "users",
    titulo: "Trabajo por roles",
    texto: "Productor, operario y veterinario ven lo que les corresponde.",
    lead: "En una granja trabajan varias personas con tareas distintas. AviSmart le muestra a cada una lo que necesita para su trabajo y protege lo demás.",
    imagen: IMG.galpon,
    destacados: [
      ["Sin registro público", "las cuentas las entrega la granja"],
      ["Tres roles", "productor, operario y veterinario"],
      ["Clave propia", "se cambia en el primer ingreso"],
      ["Un mismo flujo", "todos trabajan sobre el mismo lote"],
    ],
    incluye: {
      eyebrow: "Quién hace qué",
      titulo: "Cada persona entra a su propio espacio de trabajo.",
      texto: "El menú, los permisos y la primera pantalla cambian según el rol de la cuenta.",
      items: [
        { titulo: "Productor", texto: "Administra granjas, galpones y lotes, crea las cuentas de su equipo y revisa resultados y comparativos." },
        { titulo: "Operario", texto: "Registra el día del galpón, la alimentación y lo que se aplica, desde el celular." },
        { titulo: "Médico veterinario", texto: "Tiene su bandeja de pendientes: valida vacunas y tratamientos, revisa bajas, visitas y laboratorio." },
        { titulo: "Cuentas controladas", texto: "No hay registro público: las cuentas las entrega AviSmart o el productor de la granja." },
        { titulo: "Clave segura", texto: "Cada persona cambia la clave temporal en su primer ingreso y puede recuperarla por correo." },
        { titulo: "Solo su granja", texto: "Cada organización ve únicamente sus propios galpones y datos." },
      ],
    },
    pasos: [
      ["El productor crea la cuenta", "Elige el rol de cada integrante del equipo."],
      ["La persona entra", "Cambia su clave temporal y ve el menú de su rol."],
      ["Todos trabajan juntos", "Lo que registra uno lo ve el otro, sin pasar datos por mensajes."],
    ],
    roles: [
      { rol: "Productor", texto: "Supervisa los galpones y toma decisiones." },
      { rol: "Operario", texto: "Registra el trabajo diario del galpón." },
      { rol: "Médico veterinario", texto: "Valida sanidad, tratamientos y alertas." },
    ],
  },
  {
    slug: "cierre-con-reportes",
    icono: "report",
    titulo: "Cierre con reportes",
    texto: "Consolida resultados técnicos y económicos en documentos PDF y Excel.",
    lead: "Cuando termina la campaña, AviSmart junta lo productivo y lo económico: cuánto se vendió, cuánto costó y cómo rindió el lote.",
    imagen: IMG.pastoreo,
    destacados: [
      ["Resultado económico", "ingresos, costos y margen"],
      ["Reporte en PDF", "listo para compartir"],
      ["Excel con gráfico", "registros y evolución del peso"],
      ["Comparativo", "entre lotes y campañas"],
    ],
    incluye: {
      eyebrow: "Qué consolida",
      titulo: "La campaña termina con números claros.",
      texto: "Lo que se registró cada día se convierte en un resumen que sirve para decidir la siguiente campaña.",
      items: [
        { titulo: "Cierre del lote", texto: "Aves vendidas, peso total y precio por kilo para calcular el ingreso de la campaña." },
        { titulo: "Costos y margen", texto: "Costos de pollitos, alimento, sanidad y otros gastos, con el margen final." },
        { titulo: "Calidad en planta", texto: "Peso de canal, decomisos y pododermatitis, para medir más que solo kilos." },
        { titulo: "Reporte PDF", texto: "Un documento con el resumen del lote, sus registros, la sanidad y las alertas." },
        { titulo: "Libro Excel", texto: "Hojas de cierre, recepción, registros diarios con gráfico de peso, sanidad y alertas." },
        { titulo: "Comparativo", texto: "Pone lado a lado los resultados de distintos lotes para ver qué funcionó mejor." },
      ],
    },
    pasos: [
      ["Cierra el lote", "El productor registra la venta y los costos de la campaña."],
      ["AviSmart calcula", "Ingreso, costos, margen e indicadores finales."],
      ["Descarga y compara", "El reporte en PDF o Excel, y el comparativo con otras campañas."],
    ],
    roles: [
      { rol: "Productor", texto: "Cierra el lote y revisa el resultado económico." },
      { rol: "Médico veterinario", texto: "Usa el informe sanitario y compara mortalidad y antibióticos." },
      { rol: "Operario", texto: "Sus registros diarios son la base del reporte." },
    ],
  },
];

export function buscarFuncion(slug: string | undefined) {
  return FUNCIONES.find((f) => f.slug === slug);
}

export const PASOS = [
  ["01", "Configura tu galpón", "Registra el galpón, la línea genética, la población y la fecha de ingreso."],
  ["02", "Actualiza cada día", "El personal carga los datos del galpón y AviSmart calcula los indicadores."],
  ["03", "Actúa a tiempo", "Las alertas y validaciones ayudan a priorizar decisiones productivas y sanitarias."],
];

/** «Qué resuelve»: el problema de siempre y cómo lo resuelve AviSmart. */
export const PROBLEMAS: { icono: IconName; problema: string; solucion: string; slug: string }[] = [
  { icono: "book", problema: "Los datos quedan en cuadernos, hojas y mensajes.", solucion: "Un solo registro diario por galpón, con el historial completo de la campaña.", slug: "control-diario" },
  { icono: "chart", problema: "La conversión y la mortalidad se calculan a mano.", solucion: "Los indicadores se actualizan solos con cada registro.", slug: "control-diario" },
  { icono: "alert", problema: "Los problemas se notan cuando ya es tarde.", solucion: "Alertas por mortalidad, consumo, peso y clima el mismo día.", slug: "alertas-oportunas" },
  { icono: "health", problema: "No queda claro qué se vacunó, quién lo aplicó y cuándo se puede vender.", solucion: "Sanidad validada por el veterinario y carencia controlada hasta la saca.", slug: "sanidad-validada" },
  { icono: "wifi", problema: "En el galpón no hay señal y el dato se anota después… o se olvida.", solucion: "El registro se guarda en el equipo y se envía solo al volver la conexión.", slug: "control-diario" },
  { icono: "report", problema: "El cierre de la campaña toma días y no se compara con las anteriores.", solucion: "Reporte PDF y Excel al cerrar el lote, y comparativo entre campañas.", slug: "cierre-con-reportes" },
];

/** «Funcionalidades»: lo que además trae el sistema. */
export const TAMBIEN_INCLUYE: { icono: IconName; titulo: string; texto: string }[] = [
  { icono: "camera", titulo: "Cámara del galpón", texto: "Fotos del galpón para revisar a las aves sin entrar." },
  { icono: "scale", titulo: "Balanza conectada", texto: "Pesos de muestra enviados directo desde la balanza." },
  { icono: "lab", titulo: "Laboratorio", texto: "Muestras, resultados y su seguimiento por lote." },
  { icono: "shield", titulo: "Bioseguridad", texto: "Inspecciones y limpiezas registradas." },
  { icono: "book", titulo: "Libro de medicamentos", texto: "Ingresos y salidas de cada producto." },
  { icono: "calendar", titulo: "Visitas técnicas", texto: "Programadas, realizadas y con informe en PDF." },
  { icono: "wifi", titulo: "Registro sin señal", texto: "Se guarda en el equipo y se envía después." },
  { icono: "send", titulo: "Telegram y correo", texto: "Las alertas llegan a quien debe atenderlas." },
];
