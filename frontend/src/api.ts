export type Rol = "PLATAFORMA" | "PRODUCTOR" | "OPERARIO" | "VETERINARIO";

export const ROLES_CLIENTE: Rol[] = ["PRODUCTOR", "OPERARIO", "VETERINARIO"];
export const ROLES_PERSONAL: Rol[] = ["PRODUCTOR", "OPERARIO", "VETERINARIO"];

/** Avisa a la barra lateral que vuelva a contar alertas o solicitudes. */
export function avisarCambios() {
  window.dispatchEvent(new Event("avismart:cambios"));
}

export type Usuario = {
  id: number;
  nombre: string;
  email: string;
  rol: Rol;
  activo: boolean;
  debe_cambiar_clave: boolean;
  organizacion: { id: number; nombre: string } | null;
  /** Cuenta de plataforma trabajando dentro de un cliente (modo soporte). */
  soporte?: boolean;
  telefono?: string | null;
  correo_alterno?: string | null;
};

/** Sensor IoT del galpón: «en línea» si envió una lectura en los últimos 10 minutos. */
export type SensorEstado = { activo: boolean; en_linea: boolean; ultimo_envio: string | null };

export type Galpon = { id: number; nombre: string; capacidad: number; granja_id: number; granja: string; sensor: SensorEstado };

/** Proyección del lote a la edad de saca: curva de la línea más la tendencia reciente. */
export type EstadisticaPeso = {
  aves: number; promedio: number; de: number; cv: number; minimo: number; maximo: number;
  p10: number; p50: number; p90: number; uniformidad: number;
  histograma: { desde_g: number; hasta_g: number; aves: number; en_rango: boolean }[];
};

export type MuestraPeso =
  | ({ tipo: "INDIVIDUAL"; fecha: string; origen: "MANUAL" | "BALANZA"; por_sexo: { machos?: EstadisticaPeso; hembras?: EstadisticaPeso } | null } & EstadisticaPeso)
  | { tipo: "GRUPO"; fecha: string; aves: number; promedio: number; grupos: { aves: number; kg: number }[] };

/** Alimento por tipo en una bodega: ingresado + ajustes de conteo − consumido por los galpones. */
export type FaseBodega = { fase: string; ingresado_kg: number; consumido_kg: number; ajuste_kg: number; existencias_kg: number; sacos: number | null };

/** Bodega de la que saca el galpón del lote (para el panel y el registro del día). */
export type InventarioResumen = {
  bodega: { id: number; nombre: string; kg_por_saco: number };
  existencias_kg: number;
  sacos: number | null;
  consumo_diario_kg: number | null;
  alcanza_dias: number | null;
  dias_aviso: number;
  por_fase: FaseBodega[];
  desde: string | null;
  con_movimientos: boolean;
};

export type MovimientoBodega = {
  id: number; tipo: "INGRESO" | "AJUSTE"; fecha: string; fase: string; kg: number; sacos: number | null;
  costo_total: number | null; proveedor: string; guia: string; detalle: string; usuario: string;
};

export type Bodega = {
  id: number; nombre: string; tipo: "SACOS" | "SILO"; kg_por_saco: number; capacidad_kg: number | null; activa: boolean;
  galpones: { id: number; nombre: string }[];
  existencias_kg: number; sacos: number | null; consumo_diario_kg: number | null; alcanza_dias: number | null; dias_aviso: number;
  por_fase: FaseBodega[]; sin_tipo_kg: number; merma_kg: number; valor: number | null; desde: string | null; con_movimientos: boolean;
  movimientos: MovimientoBodega[];
};

export type Bodegas = {
  fases: string[];
  granjas: { id: number; nombre: string; galpones: { id: number; nombre: string }[]; bodegas: Bodega[] }[];
};

export type GastoLote = { id: number; fecha: string; categoria: string; categoria_nombre: string; monto: number; detalle: string };

/** Costos del lote durante la campaña (solo el productor). */
export type CostosLote = {
  categorias: { codigo: string; nombre: string }[];
  gastos: GastoLote[];
  pollitos: number | null;
  alimento: { costo: number | null; kg: number; kg_sin_precio: number; precio_kg: number | null };
  por_categoria: { codigo: string; nombre: string; monto: number }[];
  total: number;
  dia_vida: number;
  aves_vivas: number;
  peso_actual_g: number;
  kg_vivos: number;
  costo_kg_vivo: number | null;
  motivo: string | null;
  faltan: string[];
  proyeccion: {
    edad_saca: number; dias_restantes: number; kg_saca: number; alimento_extra_kg: number;
    costo_total: number; costo_kg: number | null; fcr_usado: number;
  } | null;
  precio_referencia: number | null;
  para_cierre: { pollitos: number | null; alimento: number | null; sanidad: number; otros: number };
};

export type Balanza = {
  fecha: string;
  en_linea?: boolean;
  ultimo_envio?: string;
  pesadas: number;
  validas: number;
  descartadas?: { LIVIANA: number; DOBLE: number };
  suficiente: boolean;
  estadisticas?: EstadisticaPeso | null;
};

export type Prediccion =
  | { disponible: false; motivo: string }
  | {
      disponible: true;
      edad_saca: number;
      dias_restantes: number;
      peso_g: number;
      peso_min_g: number;
      peso_max_g: number;
      peso_objetivo_g: number | null;
      diferencia_objetivo_g: number | null;
      mortalidad_final_pct: number | null;
      aves_finales: number;
      dias_usados: number;
      confianza: "baja" | "media";
      /** FCR proyectado a la saca; null si la línea no tiene tabla o aún no hay consumo para proyectar. */
      conversion: {
        fcr_ajustado: number;
        fcr: number;
        alimento_total_kg: number;
        alimento_restante_kg: number;
        /** Cuánto come el lote frente al manual en los últimos días (+ = más). */
        consumo_vs_manual_pct: number;
        /** En la base del manual (consumo acumulado por ave ÷ peso vivo); null si faltan días de registro. */
        manual: { fcr_lote: number; fcr_manual: number; diferencia_pct: number } | null;
      } | null;
    };

/** «hace 3 min», «hace 2 h», «hace 4 días». */
export function haceCuanto(iso: string) {
  const minutos = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
  if (minutos < 1) return "hace un momento";
  if (minutos < 60) return `hace ${minutos} min`;
  if (minutos < 48 * 60) return `hace ${Math.round(minutos / 60)} h`;
  return `hace ${Math.round(minutos / 1440)} días`;
}

export type Granja = {
  id: number;
  nombre: string;
  ubicacion: string;
  departamento: string | null;
  provincia: string | null;
  distrito: string | null;
  latitud: number | null;
  longitud: number | null;
  /** Registro o autorización sanitaria de la granja ante SENASA. */
  registro_senasa?: string | null;
  galpones: Galpon[];
};

export type Organizacion = {
  id: number;
  nombre: string;
  estado: "ACTIVA" | "SUSPENDIDA";
  creada_en: string | null;
  solicitud_id: number | null;
  /** Quién escribió la solicitud, cuando no es el productor del cliente. */
  origen: { nombre: string; email: string; fecha: string } | null;
  usuarios_activos: number;
  granjas: number;
  lotes_activos: number;
  responsables: Usuario[];
  personal: Record<"PRODUCTOR" | "OPERARIO" | "VETERINARIO", number>;
  telegram_vinculado: boolean;
};

export type Lote = {
  id: number;
  linea: string;
  fecha_ingreso: string;
  poblacion_inicial: number;
  peso_objetivo_g: number;
  proveedor: string | null;
  guia: string | null;
  sexo: string | null;
  cantidad_recibida: number | null;
  descarte_llegada: number | null;
  peso_llegada_g: number | null;
  precio_pollito: number | null;
  costo_pollitos: number | null;
  edad_saca_dias: number | null;
  observaciones: string | null;
  estado: string;
  fecha_cierre: string | null;
  dia_vida: number;
  galpon_id: number;
  galpon: string;
  granja_id: number;
  granja: string;
  ubicacion: string;
};

export type CierreLote = {
  id: number;
  lote_id: number;
  fecha_cierre: string;
  aves_vendidas: number;
  peso_total_kg: number;
  precio_venta_kg: number;
  ingreso_total: number;
  costo_pollitos: number;
  costo_alimento: number;
  costo_sanidad: number;
  otros_costos: number;
  total_costos: number;
  margen: number;
  observaciones: string;
};

export type Resumen = {
  organizacion: { id: number; nombre: string; ruc?: string | null };
  granja: { id: number; nombre: string; ubicacion: string } | null;
  granjas: Granja[];
  galpones: Galpon[];
  lotes: Lote[];
  /** % de las aves vivas que, muertas en un día, disparan la alerta de salud. */
  umbral_mortalidad_pct: number;
  /** % de mortalidad a la saca que se espera mientras la granja no tenga lotes cerrados para comparar. */
  meta_mortalidad_pct: number;
};

export type Alerta = {
  id: number;
  lote_id: number;
  lote: string;
  tipo: string;
  mensaje: string;
  estado: string;
  requiere_veterinario: boolean;
  observacion: string;
  creada_en: string;
  notificacion_estado: string;
  notificacion_error: string;
  correo_estado: string;
  /** Día al que corresponde (el del registro); puede ser anterior a creada_en si el registro llegó tarde. */
  fecha_ref?: string;
  notificada_en: string | null;
};

export type TelegramEstado = {
  canal: string;
  configurado: boolean;
  chat_configurado: boolean;
  bot_usuario?: string | null;
  chat_nombre?: string | null;
};

export type SolicitudContacto = {
  id: number;
  nombre: string;
  email: string;
  empresa: string;
  pais: string;
  aves: string;
  motivo: "DEMO" | "COMERCIAL" | "SOPORTE" | "ALIANZA";
  plan: string;
  mensaje: string;
  estado: "NUEVA" | "CONTACTADA" | "DESCARTADA" | "CLIENTE" | "SOSPECHOSA" | "BAJA";
  telefono: string | null;
  /** El correo ya tiene cuenta en AviSmart: no se debe crear otro cliente con él. */
  cuenta_existente: {
    rol: string;
    activo: boolean;
    organizacion: { id: number; nombre: string; estado: string } | null;
  } | null;
  creada_en: string;
  atendida_en: string | null;
  verificada_en: string | null;
  motivo_sospecha: string | null;
};

/** Un día del registro, tal como lo muestra la tabla «Últimos días». */
export type RegistroDia = {
  id: number;
  fecha: string;
  mortalidad: number;
  descartadas: number;
  alimento_kg: number;
  /** Si se anotó en sacos. */
  alimento_sacos?: number | null;
  agua_l: number;
  /** null = ese día no se pesó. */
  peso_muestra_g: number | null;
  /** El peso sale de una muestra ave por ave: no se corrige a mano. */
  con_muestra: boolean;
  /** FCR ajustado acumulado a ese día (solo los días pesados). */
  fcr: number | null;
  // Dictamen del veterinario sobre las bajas del día: NORMAL, VISITA o BROTE.
  revision: string | null;
  /** Hasta cuándo se corrige sin trámite (24 h desde que se guardó). */
  plazo_correccion: string;
  /** Cuántas veces se corrigió. */
  correcciones: number;
};

export type CorreccionRegistro = {
  id: number;
  creada_en: string;
  usuario: string;
  rol: string | null;
  motivo: string;
  fuera_de_plazo: boolean;
  cambios: { campo: string; nombre: string; antes: number | null; despues: number | null }[];
};

/** Indicadores del lote frente al manual de su línea genética (misma base de cálculo que el manual). */
export type EstandarLinea =
  | { disponible: false; linea: string; motivo: string }
  | {
      disponible: true;
      linea: string;
      fuente: string;
      avisos: string[];
      filas: {
        clave: "peso" | "ganancia" | "consumo_diario" | "consumo_acumulado" | "fcr";
        nombre: string;
        detalle: string;
        unidad: string;
        /** Qué dirección es buena: más alto, más bajo o ninguna (el consumo se lee junto con el peso). */
        mejor: "alto" | "bajo" | null;
        real: number;
        estandar: number;
        diferencia_pct: number;
      }[];
    };

/** Mortalidad real frente a la esperada por edad: historial de la granja o, sin él, la meta del veterinario. */
export type MortalidadEdad =
  | { disponible: false; meta_pct: number; motivo: string }
  | {
      disponible: true;
      fuente: "HISTORIAL" | "META";
      texto_fuente: string;
      /** Lotes cerrados que respaldan el valor del último día (0 = meta). */
      lotes: number;
      meta_pct: number;
      dia: number;
      real_pct: number;
      esperada_pct: number;
      /** Real − esperada, en puntos porcentuales. */
      diferencia_pp: number;
      semanas: {
        semana: number; desde: number; hasta: number;
        real_pct: number; esperada_pct: number; real_acum_pct: number; esperada_acum_pct: number; lotes: number;
      }[];
    };

/** Aves muertas del lote por causa (la confirmada o, mientras espera las pruebas, la probable). */
export type PorCausa = {
  total: number;
  sin_dictamen: number;
  causas: { causa: string; aves: number; dias: number; pct: number; confirmadas: number; probables: number }[];
};

export type Panel = {
  lote: Lote;
  dia_vida: number;
  aves_vivas: number;
  muertes: number;
  mortalidad_acumulada: number;
  alimento_kg: number;
  peso_actual_g: number;
  peso_esperado_g: number;
  ganancia_diaria_g: number;
  /** Común: el alimento de las aves que murieron cuenta como perdido. Es el que usa el EPEF. */
  fcr: number | null;
  /** Ajustado por mortalidad: suma lo que habían ganado las aves que murieron. Es el principal. */
  fcr_ajustado: number | null;
  kg_aves_muertas: number;
  /** FCR ajustado de los últimos 7 días (alimento y ganancia de la semana). */
  fcr_semana: number | null;
  epef: number | null;
  temp_min: number;
  temp_max: number;
  alertas_abiertas: number;
  /** Equivalente en aves del umbral para las aves vivas de hoy. */
  umbral_mortalidad: number;
  umbral_mortalidad_pct: number;
  alimento_hoy: FaseAlimento | null;
  tratamientos_indicados: number;
  sensor: SensorEstado;
  altitud_m: number | null;
  agua_medidor_hoy_l: number | null;
  uniformidad: { pct: number; cv: number; aves: number; fecha: string } | null;
  pesaje: {
    ultima_muestra: MuestraPeso | null;
    ganancia: { real_g: number; meta_g: number; pct: number; dias: number; desde_dia: number; hasta_dia: number } | null;
    cv_alto: number;
    metodo_sugerido: "GRUPO" | "INDIVIDUAL";
  };
  balanza: Balanza | null;
  inventario: InventarioResumen | null;
  prediccion: Prediccion | null;
  estandar: EstandarLinea;
  mortalidad: MortalidadEdad;
  bajas_por_causa: PorCausa;
  lectura: {
    co2_ppm: number | null;
    nh3_ppm: number | null;
    temperatura: number;
    humedad: number;
    origen: string;
    fecha_hora: string;
    temp_exterior: number | null;
    humedad_exterior: number | null;
  } | null;
  serie:{ dia: number; esperado: number; peso: number | null; mortalidad: number | null }[];
  registros: RegistroDia[];
  carencias: {
    id: number;
    medicamento: string;
    libre_faena: string;
    dias_restantes: number;
    estado: string;
  }[];
  vacunas_vencidas: {
    id: number;
    nombre: string;
    fecha_programada: string;
    dias_atraso: number;
    estado: string;
  }[];
};

export type Camara = {
  galpon_id: number;
  galpon: string;
  nombre: string;
  modo: string;
  activa: boolean;
  lote_id: number | null;
  lote: string | null;
  granja: string | null;
  ubicacion: string | null;
  sensor: SensorEstado;
  foto: { fecha_hora: string } | null;
  lectura: { temperatura: number; humedad: number; origen: string; fecha_hora: string } | null;
};

/** Clima de la zona de la granja (Open-Meteo) para comparar con el galpón. */
export type ClimaExterior =
  | { disponible: false; motivo: string }
  | {
      disponible: true;
      ubicacion: string | null;
      latitud: number;
      longitud: number;
      temperatura: number;
      humedad: number;
      viento_kmh: number;
      viento_direccion: number;
      minima: number;
      hora_minima: string;
      maxima: number;
      hora_maxima: string;
    };

export type Tratamiento = {
  id: number;
  lote_id: number;
  medicamento: string;
  dosis: string;
  via: string;
  fecha_inicio: string;
  dias_tratamiento: number;
  dias_carencia: number;
  aves_tratadas: number | null;
  ultima_dosis: string;
  libre_faena: string;
  en_carencia: boolean;
  dias_restantes: number;
  estado: string;
  diagnostico: string;
  /** Lo que escribió el veterinario al validarlo u observarlo. */
  observacion_vet: string;
  /** Lo indicó el veterinario (receta); en estado INDICADO espera que el personal lo inicie. */
  indicado: boolean;
};

export type Vacuna = {
  id: number;
  lote_id: number;
  nombre: string;
  fecha_programada: string;
  estado: string;
  observacion: string;
  fecha_aplicacion: string | null;
  nota_aplicacion: string;
};

const TOKEN = "avismart_token";

export function guardarSesion(token: string) {
  localStorage.setItem(TOKEN, token);
}

export function leerToken() {
  return localStorage.getItem(TOKEN);
}

// Durante el modo soporte se guarda aparte la sesión de plataforma, para volver a ella al salir.
const TOKEN_PLATAFORMA = "avismart_token_plataforma";

export function iniciarSoporte(tokenSoporte: string) {
  const actual = leerToken();
  if (actual && !localStorage.getItem(TOKEN_PLATAFORMA)) localStorage.setItem(TOKEN_PLATAFORMA, actual);
  localStorage.setItem(TOKEN, tokenSoporte);
}

/** Vuelve a la sesión de plataforma. Devuelve false si ya no existe. */
export function terminarSoporte() {
  const plataforma = localStorage.getItem(TOKEN_PLATAFORMA);
  localStorage.removeItem(TOKEN_PLATAFORMA);
  if (!plataforma) {
    localStorage.removeItem(TOKEN);
    return false;
  }
  localStorage.setItem(TOKEN, plataforma);
  return true;
}

export function cerrarSesionLocal() {
  localStorage.removeItem(TOKEN);
  localStorage.removeItem(TOKEN_PLATAFORMA);
  // Copias para trabajar sin señal (offline.ts): los datos de la granja no quedan en el equipo.
  for (let i = localStorage.length - 1; i >= 0; i--) {
    const clave = localStorage.key(i);
    if (clave?.startsWith("avismart_copia_")) localStorage.removeItem(clave);
  }
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  const token = leerToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let res: Response;
  try {
    res = await fetch(`/api${path}`, { ...options, headers });
  } catch {
    throw new ApiError(0, "No se pudo conectar con el servidor. Revisa tu conexión e intenta de nuevo.");
  }
  if (res.status === 401 && !path.startsWith("/auth/")) {
    cerrarSesionLocal();
    if (!window.location.pathname.startsWith("/login")) {
      window.location.href = "/login";
    }
  }
  const text = await res.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    // Respuesta que no es JSON (por ejemplo, un error del servidor o del proxy).
    data = null;
  }
  if (!res.ok) {
    throw new ApiError(res.status, mensajeDeError(res.status, (data as { detail?: unknown } | null)?.detail));
  }
  return data as T;
}

/** Convierte cualquier respuesta de error en un mensaje claro para la persona. */
function mensajeDeError(status: number, detail: unknown) {
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail) && detail.length) return "Revisa los datos del formulario: hay un valor fuera de rango o incompleto.";
  if (status === 429) return "Hiciste varios intentos seguidos. Espera unos minutos e intenta de nuevo.";
  if (status >= 500) return "Ocurrió un error inesperado en el servidor. Intenta de nuevo; si continúa, avisa al soporte.";
  return "No se pudo completar la acción.";
}

export async function descargar(path: string, nombre: string) {
  const headers = new Headers();
  const token = leerToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const res = await fetch(`/api${path}`, { headers });
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new ApiError(res.status, data?.detail ?? "No se pudo descargar el reporte");
  }
  const url = URL.createObjectURL(await res.blob());
  const enlace = document.createElement("a");
  enlace.href = url;
  enlace.download = nombre;
  document.body.appendChild(enlace);
  enlace.click();
  enlace.remove();
  URL.revokeObjectURL(url);
}

export const ROL: Record<Rol, string> = {
  PLATAFORMA: "Propietario de la plataforma",
  PRODUCTOR: "Productor",
  OPERARIO: "Operario",
  VETERINARIO: "Médico veterinario",
};

/** Fecha de hoy (YYYY-MM-DD) en la hora local, no en UTC: evita que de noche el navegador mande "mañana". */
export function hoyLocal() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

/** Primera pantalla de cada cuenta después de entrar. */
export function inicio(usuario: Usuario) {
  return usuario.rol === "PLATAFORMA" ? "/plataforma/clientes" : usuario.rol === "VETERINARIO" ? "/veterinario" : "/panel";
}

export function fecha(iso: string) {
  const [y, m, d] = iso.slice(0, 10).split("-");
  return `${d}/${m}/${y}`;
}

export function num(value: number, digits = 0) {
  return value.toLocaleString("es-PE", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export type FaseAlimento = { nombre: string; dia_desde: number; dia_hasta: number; presentacion: string; producto: string };
export type Alimentacion = {
  dia_vida: number;
  fases: FaseAlimento[];
  fase_actual: string | null;
  cambios: { fecha: string; usuario: string; motivo: string; detalle: string }[];
  catalogo: { fases: (FaseAlimento & { nota: string })[]; nombres: string[]; presentaciones: string[] };
};
