import { expect, test } from "@playwright/test";
import { CUENTA, entrar, menu } from "./ayuda";

test("veterinario: fija la meta de mortalidad y el panel compara cada semana con ella", async ({ page }) => {
  await entrar(page, CUENTA.veterinario);
  await page.goto("/config?pestana=parametros");
  const campo = page.getByLabel("Mortalidad esperada al día de la saca (%)");
  await expect(campo).toHaveValue("5");
  await campo.fill("8");
  await page.getByRole("button", { name: "Guardar meta" }).click();
  await expect(page.locator("[data-sileo-toast]").filter({ hasText: "Meta de mortalidad actualizada." })).toBeVisible();

  await menu(page).getByRole("link", { name: "Panel del lote" }).click();
  // La granja de prueba no tiene lotes cerrados: se compara con la meta del veterinario.
  const bloque = page.locator("section.panel").filter({ has: page.getByRole("heading", { name: /Mortalidad por edad/ }) });
  await expect(bloque).toContainText("Meta del veterinario: 8 % a la saca (día 42)");
  await expect(bloque.locator("tbody tr")).toHaveCount(3); // días 0–7, 8–14 y 15–20
  await expect(bloque.locator("tbody tr").first()).toContainText("Semana 1");
  await expect(page.locator(".kpi").filter({ hasText: "Mortalidad acumulada" })).toContainText(/esperada al día \d+: [\d.,]+ % \(meta\)/);
  await bloque.screenshot({ path: "e2e-resultados/mortalidad.png" });
});
