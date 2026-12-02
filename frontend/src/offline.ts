/**
 * Trabajo sin señal en el galpón.
 *
 * - Copias: las últimas respuestas que hacen falta para registrar (usuario, lotes y panel del lote) se guardan
 *   en este equipo. Si no hay conexión, la pantalla abre con esa copia.
 * - Pendientes: un registro del día que no se pudo enviar queda en este equipo y se envía solo cuando vuelve
 *   la señal (o con "Enviar ahora"). Si el servidor lo rechaza, queda marcado para que la persona lo revise.
 */
import { ApiError, api } from "./api";

const COPIA = "avismart_copia_";
const PENDIENTES = "avismart_pendientes";
export const EVENTO = "avismart:pendientes";

export type Pendiente = {
  id: string;
  usuarioId: number;
  loteId: number;
  lote: string;
  fecha: string;
  cuerpo: Record<string, unknown>;
  creado: string;
  error?: string;
};

function leer<T>(clave: string): T | null {
  try {
    const texto = localStorage.getItem(clave);
    return texto ? (JSON.parse(texto) as T) : null;
  } catch {
    return null;
  }
}

function escribir(clave: string, valor: unknown) {
  try {
    localStorage.setItem(clave, JSON.stringify(valor));
  } catch {
    // Sin espacio en el equipo: la copia es una ayuda, no un requisito.
  }
}

/** Fecha y hora local "AAAA-MM-DDTHH:MM" (toISOString daría la hora UTC, 5 h adelantada en Perú). */
function ahoraLocal() {
  const d = new Date();
  const dos = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}T${dos(d.getHours())}:${dos(d.getMinutes())}`;
}

export const sinConexion = (err: unknown) => err instanceof ApiError && err.status === 0;

/** Pide al servidor y guarda una copia; sin conexión devuelve la última copia (y avisa con `copia: true`). */
export async function conCopia<T>(clave: string, pedir: () => Promise<T>): Promise<{ datos: T; copia: boolean; guardada?: string }> {
  try {
    const datos = await pedir();
    escribir(COPIA + clave, { datos, guardada: ahoraLocal() });
    return { datos, copia: false };
  } catch (err) {
    const copia = sinConexion(err) ? leer<{ datos: T; guardada: string }>(COPIA + clave) : null;
    if (!copia) throw err;
    return { datos: copia.datos, copia: true, guardada: copia.guardada };
  }
}

/** Guarda una copia de datos que ya llegaron por otro camino (p. ej. el usuario al iniciar sesión). */
export function guardarCopia<T>(clave: string, datos: T) {
  escribir(COPIA + clave, { datos, guardada: ahoraLocal() });
}

// Las copias se borran al cerrar sesión (cerrarSesionLocal en api.ts).

// ------------------------------------------------------------------ registros pendientes de envío
export function pendientes(usuarioId?: number): Pendiente[] {
  const todos = leer<Pendiente[]>(PENDIENTES) ?? [];
  return usuarioId == null ? todos : todos.filter((p) => p.usuarioId === usuarioId);
}

function guardarLista(lista: Pendiente[]) {
  escribir(PENDIENTES, lista);
  window.dispatchEvent(new Event(EVENTO));
}

export function agregarPendiente(p: Omit<Pendiente, "id" | "creado">) {
  const lista = pendientes().filter((x) => !(x.usuarioId === p.usuarioId && x.loteId === p.loteId && x.fecha === p.fecha));
  guardarLista([...lista, { ...p, id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`, creado: ahoraLocal() }]);
}

export function descartarPendiente(id: string) {
  guardarLista(pendientes().filter((p) => p.id !== id));
}

let enviando = false;

/** Envía los pendientes de esta persona. Devuelve cuántos se enviaron. Sin conexión se detiene sin marcar error. */
export async function enviarPendientes(usuarioId: number): Promise<number> {
  if (enviando) return 0;
  enviando = true;
  let enviados = 0;
  try {
    for (const p of pendientes(usuarioId).filter((x) => !x.error)) {
      try {
        await api(`/lotes/${p.loteId}/registros`, { method: "POST", body: JSON.stringify(p.cuerpo) });
        descartarPendiente(p.id);
        enviados++;
      } catch (err) {
        if (sinConexion(err)) break;
        // El servidor lo rechazó (por ejemplo, ya había un registro ese día): queda para revisarlo.
        guardarLista(pendientes().map((x) => (x.id === p.id ? { ...x, error: err instanceof Error ? err.message : "No se pudo enviar" } : x)));
      }
    }
  } finally {
    enviando = false;
  }
  if (enviados) window.dispatchEvent(new Event(EVENTO));
  return enviados;
}

/** Vuelve a intentar uno que el servidor rechazó (después de corregir lo que hacía falta en el sistema). */
export function reintentarPendiente(id: string) {
  guardarLista(pendientes().map((p) => (p.id === id ? { ...p, error: undefined } : p)));
}

/** La aplicación carga sin señal en producción (en desarrollo, Vite sirve los módulos en vivo). */
export function registrarServiceWorker() {
  if (import.meta.env.PROD && "serviceWorker" in navigator) {
    window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => undefined));
  }
}
