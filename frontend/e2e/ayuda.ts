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
