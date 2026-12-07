import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { CUENTA, entrar, menu, verPantalla } from "./ayuda";

/** Exportar en cualquier momento: reporte del lote en curso, CSV de registros y Excel de toda la organización. */
test.describe("Exportar datos", () => {
  test("productor: descarga el reporte al día y el CSV del lote en curso", async ({ page }) => {
    await entrar(page, CUENTA.productor);
    await menu(page).getByRole("link", { name: "Lotes" }).click();
    await verPantalla(page, "Lotes");
    await page.locator("tbody tr").first().getByRole("button", { name: "Descargar" }).click();

    const panel = page.locator(".drawer");
    await expect(panel.getByRole("button", { name: /Reporte al día \(PDF\)/ })).toBeVisible();
    await panel.screenshot({ path: "e2e-resultados/descargas-lote.png" });

    const [pdf] = await Promise.all([page.waitForEvent("download"), panel.getByRole("button", { name: /Reporte al día \(PDF\)/ }).click()]);
    expect(pdf.suggestedFilename()).toMatch(/\.pdf$/);
    expect(readFileSync(await pdf.path()).subarray(0, 4).toString()).toBe("%PDF");

    const [csv] = await Promise.all([page.waitForEvent("download"), panel.getByRole("button", { name: /Registros diarios \(CSV\)/ }).click()]);
    const texto = readFileSync(await csv.path(), "utf-8");
    expect(texto.replace(/^﻿/, "").split(/\r?\n/)[0]).toContain("Fecha,Día de vida,Mortalidad");
    await panel.getByRole("button", { name: "Cerrar" }).click();

    const [todo] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Exportar todo" }).click()]);
    expect(todo.suggestedFilename()).toMatch(/^avismart-datos-.*\.xlsx$/);
    expect(readFileSync(await todo.path()).subarray(0, 2).toString()).toBe("PK");
  });

  test("veterinario: descarga desde el panel, sin el reporte económico", async ({ page }) => {
    await entrar(page, CUENTA.veterinario);
    await menu(page).getByRole("link", { name: "Panel del lote" }).click();
    await page.getByRole("button", { name: "Descargar" }).click();
    const panel = page.locator(".drawer");
    await expect(panel.getByRole("button", { name: /Registros diarios \(CSV\)/ })).toBeVisible();
    await expect(panel.getByRole("button", { name: /Reporte al día/ })).toHaveCount(0);
  });
});
