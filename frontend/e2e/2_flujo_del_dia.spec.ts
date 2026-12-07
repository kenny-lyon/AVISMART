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
    // En el galpón se cuentan sacos: 4,5 sacos de 50 kg = 225 kg.
    await page.getByLabel("Alimento (sacos de 50 kg)").fill("4.5");
    await expect(page.getByText("225 kg.")).toBeVisible();
    await page.getByLabel("Agua (L)").fill("460");
    // El pesaje es diario: sin peso no se guarda.
    const peso = page.getByLabel("Peso promedio por ave (g)");
    await expect(peso).toHaveAttribute("required", "");
    await peso.fill("1029"); // lo del manual Cobb 500 al día 20 (la prueba del estándar espera 0 %)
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

    await expect(page.locator("[data-sileo-toast]").filter({ hasText: "Dictamen guardado." })).toBeVisible();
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
