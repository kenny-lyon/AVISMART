import { expect, test } from "@playwright/test";
import { CUENTA, entrar, menu, verPantalla } from "./ayuda";

test.describe("Hoy y calendario", () => {
  test("operario: «Hoy» muestra lo del día y lleva al calendario", async ({ page }) => {
    await entrar(page, CUENTA.operario);
    await expect(page).toHaveURL(/\/hoy$/);
    await expect(page.getByRole("heading", { level: 1, name: /^Hoy/ })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Próximos días" })).toBeVisible();

    await page.getByRole("link", { name: "Ver calendario" }).click();
    await verPantalla(page, "Calendario");
    // La saca prevista (día 42) cae este mes o el siguiente: sale sola de la edad de saca del lote.
    const saca = page.locator(".cal-grilla").getByText(/Saca prevista/);
    if ((await saca.count()) === 0) await page.getByRole("button", { name: "Mes siguiente" }).click();
    await expect(saca.first()).toBeVisible();

    // Se pueden ocultar categorías.
    await page.locator(".cal-filtros").getByText("Producción").click();
    await expect(saca).toHaveCount(0);
  });

  test("productor: indicadores del lote y módulos hermanos con pestañas", async ({ page }) => {
    await entrar(page, CUENTA.productor);
    await expect(page.locator(".kpis").getByText("Aves vivas")).toBeVisible();
    await expect(page.getByRole("heading", { name: "Para hoy" })).toBeVisible();

    await menu(page).getByRole("link", { name: "Dinero", exact: true }).click();
    const pestanas = page.locator(".modulo-tabs");
    await expect(pestanas.getByRole("link", { name: "Costos del lote" })).toHaveAttribute("aria-current", "page");
    await pestanas.getByRole("link", { name: "Compras y ventas (SUNAT)" }).click();
    await expect(page).toHaveURL(/\/sunat$/);
    await expect(menu(page).getByRole("link", { name: "Dinero", exact: true })).toHaveAttribute("aria-current", "page");
  });

  test("celular: barra inferior con los accesos del día y «Más» con el menú completo", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await entrar(page, CUENTA.operario);
    const barra = page.getByRole("navigation", { name: "Accesos rápidos" });
    await expect(barra).toBeVisible();
    await expect(barra.getByRole("link", { name: "Hoy" })).toHaveAttribute("aria-current", "page");
    await barra.getByRole("link", { name: "Registrar" }).click();
    await expect(page).toHaveURL(/\/registro$/);

    await barra.getByRole("button", { name: "Más" }).click();
    // El menú se abre con el grupo «Más» desplegado.
    await expect(menu(page).getByRole("link", { name: "Mi cuenta" })).toBeVisible();
    await menu(page).getByRole("link", { name: "Mi cuenta" }).click();
    await expect(page).toHaveURL(/\/config$/);
    await expect(menu(page).getByRole("link", { name: "Mi cuenta" })).not.toBeInViewport();
  });
});
