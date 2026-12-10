import { expect, test } from "@playwright/test";
import { CUENTA, entrar, verPantalla } from "./ayuda";

test.describe("Primeros pasos", () => {
  test("productor: la guía marca sola lo hecho y se puede ocultar", async ({ page }) => {
    await entrar(page, CUENTA.productor);
    const guia = page.locator(".primeros-pasos");
    await expect(guia.getByRole("heading", { name: "Primeros pasos" })).toBeVisible();
    // El cliente de prueba ya tiene granja, equipo y lote; le falta el plan de vacunas y el alimento en la bodega.
    await expect(guia.locator("li.hecho", { hasText: "Abre el primer lote" })).toBeVisible();
    await expect(guia.locator("li.hecho", { hasText: "Crea las cuentas de tu equipo" })).toBeVisible();
    await expect(guia.locator("li.siguiente", { hasText: "Plan de vacunas" })).toBeVisible();

    await guia.locator("li", { hasText: "Anota el alimento" }).getByRole("button", { name: "Ir a la bodega" }).click();
    await expect(page).toHaveURL(/\/bodega$/);

    await page.goto("/hoy");
    await guia.getByRole("button", { name: "Ocultar por ahora" }).click();
    await expect(guia).toHaveCount(0);
    await page.reload();
    await expect(page.getByRole("heading", { name: "Para hoy" })).toBeVisible();
    await expect(guia).toHaveCount(0);
  });

  test("veterinario: su guía es el plan de vacunas y las recetas", async ({ page }) => {
    await entrar(page, CUENTA.veterinario);
    const guia = page.locator(".primeros-pasos");
    await expect(guia.getByText("Deja el plan de vacunas del cliente")).toBeVisible();
    await guia.getByRole("button", { name: "Armar el plan" }).click();
    await verPantalla(page, "Protocolos");
  });
});
