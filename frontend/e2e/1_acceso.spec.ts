import { expect, test } from "@playwright/test";
import { CUENTA, entrar, menu } from "./ayuda";

test.describe("Acceso", () => {
  test("la portada abre y lleva a iniciar sesión", async ({ page }) => {
    await page.goto("/");
    await page.locator('a[href="/login"]').first().click();
    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByRole("heading", { name: "Entrar" })).toBeVisible();
  });

  test("una clave equivocada no deja entrar", async ({ page }) => {
    await entrar(page, CUENTA.productor, "ClaveEquivocada#1", { esperarIngreso: false });
    await expect(page.locator(".login-card .error")).toBeVisible();
    await expect(page).toHaveURL(/\/login$/);
  });

  test("productor: panel del lote y menú completo", async ({ page }) => {
    await entrar(page, CUENTA.productor);
    await expect(page).toHaveURL(/\/panel$/);
    for (const opcion of ["Registro del día", "Lotes", "Comparativo", "Granjas y galpones", "Personal y ajustes"]) {
      await expect(menu(page).getByRole("link", { name: opcion })).toBeVisible();
    }
  });

  test("operario: registra, pero no gestiona lotes ni personal", async ({ page }) => {
    await entrar(page, CUENTA.operario);
    await expect(page).toHaveURL(/\/panel$/);
    await expect(menu(page).getByRole("link", { name: "Registro del día" })).toBeVisible();
    await expect(menu(page).getByRole("link", { name: "Mi cuenta" })).toBeVisible();
    for (const opcion of ["Lotes", "Comparativo", "Granjas y galpones", "Personal y ajustes"]) {
      await expect(menu(page).getByRole("link", { name: opcion })).toHaveCount(0);
    }
  });

  test("veterinario: entra a su bandeja y no hace el registro diario", async ({ page }) => {
    await entrar(page, CUENTA.veterinario);
    await expect(page).toHaveURL(/\/veterinario$/);
    await expect(menu(page).getByRole("link", { name: "Mi bandeja" })).toBeVisible();
    await expect(menu(page).getByRole("link", { name: "Comparativo" })).toBeVisible();
    await expect(menu(page).getByRole("link", { name: "Registro del día" })).toHaveCount(0);
  });

  test("plataforma: solo ve clientes, no los datos de las granjas", async ({ page }) => {
    await entrar(page, CUENTA.plataforma);
    await expect(page).toHaveURL(/\/plataforma\/clientes$/);
    await expect(page.getByText("Avícola de Prueba").first()).toBeVisible();
    await page.goto("/panel");
    await expect(page).toHaveURL(/\/plataforma\/clientes$/);
  });

  test("cerrar sesión pide confirmar, vuelve al login y protege las pantallas", async ({ page }) => {
    await entrar(page, CUENTA.operario);
    await expect(page).toHaveURL(/\/panel$/);
    // Primero pregunta: con «Cancelar» la sesión sigue abierta.
    await page.getByRole("button", { name: "Cerrar sesión" }).click();
    const confirmar = page.getByRole("dialog", { name: "¿Cerrar sesión?" });
    await expect(confirmar).toBeVisible();
    await confirmar.getByRole("button", { name: "Cancelar" }).click();
    await expect(confirmar).toHaveCount(0);
    await expect(page).toHaveURL(/\/panel$/);
    await page.getByRole("button", { name: "Cerrar sesión" }).click();
    await confirmar.getByRole("button", { name: "Sí, cerrar sesión" }).click();
    await expect(page).toHaveURL(/\/login$/);
    await page.goto("/registro");
    await expect(page).toHaveURL(/\/login$/);
  });
});
