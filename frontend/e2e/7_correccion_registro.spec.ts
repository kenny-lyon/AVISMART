import { expect, test } from "@playwright/test";
import { CUENTA, entrar, menu } from "./ayuda";

test("operario: corrige un registro del día y queda en el historial", async ({ page }) => {
  await entrar(page, CUENTA.operario);
  await menu(page).getByRole("link", { name: "Panel del lote" }).click();

  const dias = page.locator("section.panel").filter({ has: page.getByRole("heading", { name: "Últimos días" }) });
  const fila = dias.locator("tbody tr").first();
  await fila.getByRole("button", { name: "Corregir" }).click();

  const formulario = page.getByRole("dialog");
  await expect(formulario).toContainText("Puedes corregirlo hasta el");
  await expect(formulario).not.toContainText("..");
  await expect(formulario).toContainText("Este registro no se ha corregido.");
  await formulario.getByLabel("Agua (L)").fill("505");
  await formulario.getByLabel("Motivo (opcional)").fill("Se leyó mal el medidor");
  await formulario.getByRole("button", { name: "Guardar corrección" }).click();

  await expect(page.locator("[data-sileo-toast]").filter({ hasText: "corregido" })).toBeVisible();
  await expect(fila).toContainText("corregido");
  await expect(fila).toContainText("505");

  await fila.getByRole("button", { name: "Corregir" }).click();
  await expect(formulario.locator(".historial-correcciones li")).toHaveCount(1);
  await expect(formulario.locator(".historial-correcciones")).toContainText("Agua (L)");
  await expect(formulario.locator(".historial-correcciones")).toContainText("Se leyó mal el medidor");
  await formulario.screenshot({ path: "e2e-resultados/correccion.png" });
});
