import { expect, test } from "@playwright/test";
import { CUENTA, entrar, menu } from "./ayuda";

test("productor: compara el lote con el manual de su línea", async ({ page }) => {
  await entrar(page, CUENTA.productor);
  await menu(page).getByRole("link", { name: "Panel del lote" }).click();

  const bloque = page.locator("section.panel").filter({ has: page.getByRole("heading", { name: /Frente al estándar Cobb 500/ }) });
  await expect(bloque).toBeVisible();
  await expect(bloque).toContainText("Cobb500 Performance & Nutrition Supplement 2022");
  // El lote de prueba pesa justo lo del manual: el peso queda en 0 % el día que se pesó.
  const peso = bloque.locator("tr").filter({ hasText: "Peso por ave" });
  await expect(peso).toContainText("pesaje del día 20");
  await expect(peso).toContainText("0 %");
  await expect(bloque.locator("tr").filter({ hasText: "Consumo por ave al día" })).toBeVisible();
  await bloque.screenshot({ path: "e2e-resultados/estandar.png" });

  // Conversión: el número grande es el ajustado por mortalidad; el común va debajo.
  const conversion = page.locator(".kpi").filter({ hasText: "Conversión alimenticia" });
  await expect(conversion).toContainText("común (sin ajustar)");
  await expect(conversion).toContainText("últimos 7 días");
  // Pesaje diario: cada día de «Últimos días» trae su conversión acumulada.
  const dias = page.locator("section.panel").filter({ has: page.getByRole("heading", { name: "Últimos días" }) });
  await expect(dias.locator("thead th").nth(6)).toHaveText("FCR");
  await expect(dias.locator("tbody tr").first().locator("td").nth(6)).toHaveText(/^\d[.,]\d\d$/);
  await page.locator(".kpis").screenshot({ path: "e2e-resultados/kpis.png" });

  // Proyección a la saca: peso, mortalidad y conversión con la que terminaría el lote.
  const prediccion = page.locator("section.panel").filter({ has: page.getByRole("heading", { name: /Predicción a la saca/ }) });
  const conversionSaca = prediccion.locator(".prediccion > div").filter({ hasText: "Conversión a la saca" });
  await expect(conversionSaca.locator("strong")).toHaveText(/^\d[.,]\d\d$/);
  await expect(conversionSaca).toContainText("manual 1");
  await prediccion.screenshot({ path: "e2e-resultados/prediccion.png" });
});
