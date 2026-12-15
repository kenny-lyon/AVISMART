import { expect, test } from "@playwright/test";
import { CUENTA, entrar, menu, verPantalla } from "./ayuda";

test.describe("Hoy y calendario", () => {
  test("operario: «Hoy» muestra lo del día y lleva al calendario", async ({ page }) => {
    await entrar(page, CUENTA.operario);
    await expect(page).toHaveURL(/\/hoy$/);
    // Portada: la granja, el día de crianza y la fecha; al costado, el clima y las noticias.
    const portada = page.getByRole("region", { name: "Tu granja hoy" });
    await expect(portada.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(portada.getByText(/Hoy · Día \d+ de crianza/)).toBeVisible();
    await expect(page.getByRole("region", { name: "Clima de la zona" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Noticias del sector" })).toBeVisible();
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

  test("productor: indicadores del lote y módulos que se despliegan en el menú", async ({ page }) => {
    await entrar(page, CUENTA.productor);
    await expect(page.locator(".kpis").getByText("Aves vivas")).toBeVisible();
    await expect(page.getByRole("heading", { name: "Para hoy" })).toBeVisible();

    const dinero = menu(page).getByRole("button", { name: "Dinero", exact: true });
    await dinero.click();
    await menu(page).getByRole("link", { name: "Costos del lote" }).click();
    await expect(page).toHaveURL(/\/costos$/);
    await menu(page).getByRole("link", { name: "Compras y ventas (SUNAT)" }).click();
    await expect(page).toHaveURL(/\/sunat$/);
    // El módulo queda abierto y marcado mientras se está en una de sus pantallas.
    await expect(dinero).toHaveAttribute("aria-expanded", "true");
    await expect(menu(page).getByRole("link", { name: "Compras y ventas (SUNAT)" })).toHaveAttribute("aria-current", "page");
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
    // El menú completo se abre; la cuenta está en el menú del usuario.
    await menu(page).getByRole("button", { name: "Tu cuenta y ajustes" }).click();
    await expect(menu(page).getByRole("link", { name: "Mi cuenta" })).toBeVisible();
    await menu(page).getByRole("link", { name: "Mi cuenta" }).click();
    await expect(page).toHaveURL(/\/config$/);
    await expect(menu(page).getByRole("link", { name: "Mi cuenta" })).not.toBeInViewport();
  });
});
