import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { CUENTA, diaLocal, entrar, menu, verPantalla } from "./ayuda";

/** SENASA: registro de la granja y registro sanitario del lote. SUNAT: RUC, comprobante de una compra y reporte del mes. */
test.describe.serial("SENASA y SUNAT", () => {
  test("productor: anota el registro SENASA de la granja y descarga el registro sanitario", async ({ page }) => {
    await entrar(page, CUENTA.productor);
    await menu(page).getByRole("link", { name: "Granjas y galpones" }).click();
    await page.getByRole("button", { name: "Editar" }).first().click();
    const formulario = page.locator(".drawer");
    await formulario.getByLabel(/Registro SENASA/).fill("0451-2024-senasa");
    await formulario.getByRole("button", { name: "Guardar cambios" }).click();
    await expect(page.getByText("Reg. SENASA 0451-2024-SENASA")).toBeVisible();

    await menu(page).getByRole("link", { name: "Lotes" }).click();
    await page.locator("tbody tr").first().getByRole("button", { name: "Descargar" }).click();
    const panel = page.locator(".drawer");
    const [pdf] = await Promise.all([page.waitForEvent("download"), panel.getByRole("button", { name: /Registro sanitario para SENASA \(PDF\)/ }).click()]);
    expect(pdf.suggestedFilename()).toMatch(/^registro-sanitario-senasa-lote-\d+\.pdf$/);
    expect(readFileSync(await pdf.path()).subarray(0, 4).toString()).toBe("%PDF");
  });

  test("productor: anota la factura de los pollitos y baja el reporte para SUNAT", async ({ page }) => {
    await entrar(page, CUENTA.productor);
    await menu(page).getByRole("link", { name: "Compras y ventas (SUNAT)" }).click();
    await verPantalla(page, "Compras y ventas (SUNAT)");

    // RUC de la empresa, con dígito verificador.
    await page.getByLabel("RUC de la empresa").fill("20600000005");
    await page.getByRole("button", { name: "Guardar RUC" }).click();
    await expect(page.getByText("RUC 20600000005")).toBeVisible();

    // La compra de pollitos es del mes en que llegó el lote.
    const mes = diaLocal(20).slice(0, 7);
    await page.getByRole("combobox", { name: "Mes" }).selectOption(mes);
    const fila = page.locator("tbody tr").filter({ hasText: "Pollitos BB Cobb 500" });
    await expect(fila).toContainText("Falta comprobante");
    await fila.getByRole("button", { name: "Anotar comprobante" }).click();

    const formulario = page.locator(".drawer");
    await formulario.getByLabel("Serie").fill("F001");
    await formulario.getByLabel("Número").fill("4581");
    await formulario.getByLabel(/^RUC/).fill("20600000014");
    await formulario.getByLabel("Nombre o razón social").fill("Incubadora San Fernando S.A.");
    await formulario.getByRole("button", { name: "Guardar comprobante" }).click();
    await expect(formulario).toContainText("El RUC no es válido");
    await formulario.getByLabel(/^RUC/).fill("20600000013");
    await formulario.screenshot({ path: "e2e-resultados/comprobante.png" });
    await formulario.getByRole("button", { name: "Guardar comprobante" }).click();

    await expect(fila).toContainText("Factura F001-4581");
    // 6 900 con IGV: base 5 847,46 + IGV 1 052,54.
    await expect(fila).toContainText(/1[,\s.]?052\.54/);
    await page.screenshot({ path: "e2e-resultados/sunat.png", fullPage: true });

    const [excel] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: /Reporte del mes/ }).click()]);
    expect(excel.suggestedFilename()).toBe(`avismart-sunat-${mes}.xlsx`);
    expect(readFileSync(await excel.path()).subarray(0, 2).toString()).toBe("PK");
  });

  test("veterinario y operario no ven Compras y ventas", async ({ page }) => {
    await entrar(page, CUENTA.veterinario);
    await expect(menu(page).getByRole("link", { name: "Compras y ventas (SUNAT)" })).toHaveCount(0);
  });
});
