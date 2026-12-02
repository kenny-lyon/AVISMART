import { expect, test } from "@playwright/test";
import { CUENTA, diaLocal, entrar, fechaVista, menu, verPantalla } from "./ayuda";

/**
 * Un día con muchas bajas, de punta a punta:
 * el operario registra → el sistema alerta → el veterinario da su dictamen → el productor lo ve.
 */
test.describe.serial("Flujo del día", () => {
  const hoy = diaLocal(0);

  test("operario: registra el día con bajas sobre el umbral y recibe la alerta", async ({ page }) => {
    await entrar(page, CUENTA.operario);
    await menu(page).getByRole("link", { name: "Registro del día" }).click();
    await verPantalla(page, "Registro del día");
    await expect(page.getByLabel("Día que se registra")).toHaveValue(hoy);

    await page.getByLabel("Aves muertas").fill("30"); // el umbral es 0,4 % de ~2950 aves: 12
    await page.getByLabel("Alimento (kg)").fill("230");
    await page.getByLabel("Agua (L)").fill("460");
    await page.getByRole("button", { name: "Guardar registro" }).click();

    const resultado = page.locator(".aviso").filter({ hasText: `Registro del ${fechaVista(hoy)} guardado.` });
    await expect(resultado).toBeVisible();
    await expect(resultado).toContainText("Mortalidad");
    // El mismo día no se puede registrar dos veces.
    await expect(page.getByRole("button", { name: "Guardar registro" })).toBeDisabled();
    await expect(page.getByText("Ya hay un registro para esta fecha.")).toBeVisible();
  });

  test("veterinario: el día aparece por revisar y deja su dictamen", async ({ page }) => {
    await entrar(page, CUENTA.veterinario);
    await menu(page).getByRole("link", { name: "Revisión de bajas" }).click();
    await verPantalla(page, "Revisión de bajas");

    const dia = page.locator("article.baja-dia").filter({ hasText: fechaVista(hoy) });
    await expect(dia).toContainText("30 bajas");
    await expect(dia).toContainText("Supera el umbral");
    await dia.getByRole("button", { name: "Evaluar" }).click();

    await page.locator("label.dictamen-opcion", { hasText: "Requiere visita" }).click();
    await expect(page.locator('input[name="dictamen"][value="VISITA"]')).toBeChecked();
    await page.getByLabel("Causa probable").selectOption("Síndrome ascítico (mal de altura)");
    await page.getByLabel("Fecha de la visita").fill(diaLocal(-1));
    await page.getByLabel("Observaciones").fill("Revisar ventilación y temperatura del galpón.");
    await page.getByRole("button", { name: "Guardar dictamen" }).click();

    await expect(page.locator(".toast").filter({ hasText: "Dictamen guardado." })).toBeVisible();
    await page.getByRole("tab", { name: /Revisados/ }).click();
    await expect(page.locator("article.baja-dia").filter({ hasText: fechaVista(hoy) })).toContainText("Requiere visita");
  });

  test("productor: ve el dictamen y la visita programada", async ({ page }) => {
    await entrar(page, CUENTA.productor);
    await menu(page).getByRole("link", { name: "Revisión de bajas" }).click();
    await page.getByRole("tab", { name: /Revisados/ }).click();
    const dia = page.locator("article.baja-dia").filter({ hasText: fechaVista(hoy) });
    await expect(dia).toContainText("Síndrome ascítico (mal de altura)");
    await expect(dia).toContainText(`Visita al galpón: ${fechaVista(diaLocal(-1))}`);
  });
});
