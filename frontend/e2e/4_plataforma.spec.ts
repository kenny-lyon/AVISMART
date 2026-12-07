import { expect, test } from "@playwright/test";
import { CUENTA, entrar } from "./ayuda";

test("plataforma: crea una copia de seguridad a mano", async ({ page }) => {
  await entrar(page, CUENTA.plataforma);
  await page.goto("/plataforma/cuentas");
  const copias = page.locator("section.panel").filter({ has: page.getByRole("heading", { name: "Copias de seguridad" }) });
  await expect(copias).toBeVisible();
  await copias.getByRole("button", { name: "Crear copia ahora" }).click();
  await expect(page.locator("[data-sileo-toast]").filter({ hasText: "Copia de seguridad creada." })).toBeVisible();
  await expect(copias.getByRole("cell", { name: "Manual" }).first()).toBeVisible();
  await expect(copias).toContainText("Al día");
});

test("plataforma: ve el uso del sistema por cliente, sin datos de las granjas", async ({ page }) => {
  await entrar(page, CUENTA.plataforma);
  await page.locator(".sidebar").getByRole("link", { name: "Uso del sistema" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Uso del sistema" })).toBeVisible();

  const fila = page.locator("table.uso-clientes tbody tr").filter({ hasText: "Avícola de Prueba" });
  await expect(fila).toContainText("Al día");
  await expect(fila).toContainText("1 lote en campaña");
  await expect(page.locator(".kpi").filter({ hasText: "Clientes al día" })).toContainText("1 de 1");

  // El gráfico se recorre con el teclado: el detalle del día aparece igual que al pasar el mouse.
  const grafico = page.getByRole("img", { name: /Registros diarios recibidos/ });
  await grafico.focus();
  await expect(page.locator(".uso-tooltip")).toContainText("en curso");
  await page.keyboard.press("ArrowLeft");
  await expect(page.locator(".uso-tooltip")).not.toContainText("en curso");

  // Cambiar el periodo vuelve a calcular.
  await page.getByRole("tab", { name: "7 días" }).click();
  await expect(page.locator(".kpi").filter({ hasText: "Registros recibidos" })).toContainText("en los últimos 7 días");
  // Nada productivo en pantalla.
  await expect(page.locator("main, .contenido").first()).not.toContainText(/mortalidad|alimento \(kg\)|peso/i);
});
