import { expect, type Page } from "@playwright/test";

/** Cuentas que crea e2e/api_pruebas.py (todas con la misma clave de prueba). */
export const CLAVE = "Prueba#Pantallas2026";
export const CUENTA = {
  plataforma: "equipo@pruebas.local",
  productor: "productor@pruebas.local",
  operario: "operario@pruebas.local",
  veterinario: "veterinario@pruebas.local",
};

/** Inicia sesión y espera a salir del login (salvo que se espere un error). */
export async function entrar(page: Page, correo: string, clave = CLAVE, { esperarIngreso = true } = {}) {
  await page.goto("/login");
  await page.getByLabel("Correo").fill(correo);
  await page.getByLabel("Clave", { exact: true }).fill(clave);
  await page.getByRole("button", { name: "Iniciar sesión" }).click();
  if (esperarIngreso) await page.waitForURL((url) => !url.pathname.endsWith("/login"));
}

/** Fecha local AAAA-MM-DD, `dias` atrás. */
export function diaLocal(dias = 0) {
  const d = new Date();
  d.setDate(d.getDate() - dias);
  const dos = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}`;
}

/** dd/mm/aaaa, como lo muestra la aplicación. */
export const fechaVista = (iso: string) => iso.split("-").reverse().join("/");

export const menu = (page: Page) => page.locator(".sidebar");

export async function verPantalla(page: Page, titulo: string) {
  await expect(page.getByRole("heading", { level: 1, name: titulo })).toBeVisible();
}

/** Abre el menú del usuario (su cuenta y los ajustes), abajo en la barra lateral. */
export async function abrirCuenta(page: Page) {
  const boton = menu(page).getByRole("button", { name: "Tu cuenta y ajustes" });
  if ((await boton.getAttribute("aria-expanded")) === "false") await boton.click();
}

/** Abre un módulo del menú lateral (acordeón) si está cerrado. */
export async function abrirModulo(page: Page, nombre: string) {
  const boton = menu(page).getByRole("button", { name: nombre, exact: true });
  if ((await boton.getAttribute("aria-expanded")) === "false") await boton.click();
}

/** Pantallas que son subopción de un módulo del menú lateral (el módulo cambia según el rol). */
const MODULO: Record<string, string[]> = {
  "Vacunas y tratamientos": ["Sanidad"], "Revisión de bajas": ["Sanidad"], Laboratorio: ["Sanidad"], "Visitas técnicas": ["Sanidad"],
  "Libro de medicamentos": ["Sanidad"], Protocolos: ["Sanidad"],
  "Plan de alimento": ["Alimento"], Bodega: ["Alimento"],
  "Costos del lote": ["Dinero"], "Compras y ventas (SUNAT)": ["Dinero"],
  "Granjas y galpones": ["Granja"], Bioseguridad: ["Granja"],
  "Panel del lote": ["Lote actual"], "Registro del día": ["Lote actual"], "Cámara": ["Lote actual"],
  Lotes: ["Lotes"], Comparativo: ["Lotes", "Lote actual"],
};

/** Va a una pantalla como lo haría una persona: desde el menú o desplegando su módulo. */
export async function irA(page: Page, nombre: string) {
  const enlace = menu(page).getByRole("link", { name: nombre, exact: true });
  for (const modulo of MODULO[nombre] ?? []) {
    if (await enlace.count()) break;
    if (await menu(page).getByRole("button", { name: modulo, exact: true }).count()) await abrirModulo(page, modulo);
  }
  if ((await enlace.count()) === 0) throw new Error(`«${nombre}» no está en el menú de esta cuenta`);
  await enlace.click();
}
