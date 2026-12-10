/** Eventos del calendario y tareas de «Hoy»: salen solos de los datos de cada lote (ver backend/app/agenda.py). */

export type Categoria = "PRODUCCION" | "SANIDAD" | "ALIMENTO" | "BIOSEGURIDAD";

export type Evento = {
  id: string;
  fecha: string;
  categoria: Categoria;
  titulo: string;
  detalle: string;
  lote_id: number | null;
  galpon: string | null;
  granja: string | null;
  enlace: string;
};

export type Tarea = {
  id: string;
  prioridad: "ALTA" | "MEDIA" | "BAJA";
  titulo: string;
  detalle: string;
  accion: string;
  enlace: string;
  lote_id: number | null;
  galpon: string | null;
};

export type LoteHoy = {
  id: number; granja: string; galpon: string; linea: string; dia_vida: number; fecha_saca: string; dias_para_saca: number;
  edad_saca: number; aves_vivas: number; poblacion_inicial: number;
};

export type DatosHoy = { fecha: string; lotes: LoteHoy[]; tareas: Tarea[]; proximos: Evento[] };

export const CATEGORIAS: { id: Categoria; nombre: string }[] = [
  { id: "PRODUCCION", nombre: "Producción" },
  { id: "SANIDAD", nombre: "Sanidad" },
  { id: "ALIMENTO", nombre: "Alimento" },
  { id: "BIOSEGURIDAD", nombre: "Bioseguridad" },
];
export const NOMBRE_CATEGORIA = Object.fromEntries(CATEGORIAS.map((c) => [c.id, c.nombre])) as Record<Categoria, string>;

export const DIAS_CORTOS = ["LUN", "MAR", "MIÉ", "JUE", "VIE", "SÁB", "DOM"];
const DIAS = ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"];
export const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];

/** AAAA-MM-DD como fecha local (sin pasar por UTC). */
export function aFecha(iso: string) {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d);
}

export function aIso(d: Date) {
  const dos = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}`;
}

export function sumarDias(d: Date, n: number) {
  const r = new Date(d);
  r.setDate(r.getDate() + n);
  return r;
}

/** «lunes 7 de diciembre» */
export function fechaLarga(iso: string) {
  const d = aFecha(iso);
  return `${DIAS[d.getDay()]} ${d.getDate()} de ${MESES[d.getMonth()]}`;
}

/** «Hoy», «Mañana» o «Miércoles 9». */
export function diaRelativo(iso: string, hoy: string) {
  const n = Math.round((aFecha(iso).getTime() - aFecha(hoy).getTime()) / 86400000);
  if (n === 0) return "Hoy";
  if (n === 1) return "Mañana";
  if (n === -1) return "Ayer";
  const d = aFecha(iso);
  const texto = `${DIAS[d.getDay()]} ${d.getDate()}`;
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

export function agruparPorDia(eventos: Evento[]) {
  const grupos = new Map<string, Evento[]>();
  for (const e of eventos) grupos.set(e.fecha, [...(grupos.get(e.fecha) ?? []), e]);
  return [...grupos.entries()];
}
