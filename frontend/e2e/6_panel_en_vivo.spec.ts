import { expect, test } from "@playwright/test";
import { CUENTA, entrar, menu, irA } from "./ayuda";

test("panel en vivo: se actualiza solo cada minuto mientras se ve", async ({ page }) => {
  await page.clock.install();
  await entrar(page, CUENTA.productor);
  await irA(page, "Panel del lote");
  await expect(page.getByText(/en vivo, actualizado a las/)).toBeVisible();

  const actualizacion = page.waitForRequest((r) => /\/api\/lotes\/\d+\/panel$/.test(r.url()) && r.method() === "GET");
  await page.clock.runFor(61_000);
  await actualizacion;
  await expect(page.getByText(/en vivo, actualizado a las/)).toBeVisible();
});
