import { expect, test } from "@playwright/test";
import { CUENTA, diaLocal, entrar, fechaVista, menu, verPantalla } from "./ayuda";

/** En el galpón sin señal: la aplicación abre, el registro queda en el equipo y se envía solo al volver la conexión. */
test("operario: registra sin señal y se envía al volver la conexión", async ({ page, context }) => {
  const ayer = diaLocal(1);
  await entrar(page, CUENTA.operario);
  // Recién iniciada la sesión ya queda la copia de la cuenta: si el teléfono recarga la página en el galpón,
  // se sigue dentro (antes solo se guardaba al abrir la aplicación y la recarga sin señal mandaba al login).
  expect(await page.evaluate(() => !!localStorage.getItem("avismart_copia_usuario"))).toBe(true);
  await menu(page).getByRole("link", { name: "Registro del día" }).click();
  await verPantalla(page, "Registro del día");
  // La aplicación queda guardada en el equipo (service worker) y controla la página.
  await page.waitForFunction(async () => (await navigator.serviceWorker.ready).active?.state === "activated", null, { timeout: 30_000 });
  if (!(await page.evaluate(() => !!navigator.serviceWorker.controller))) await page.reload();
  await expect.poll(() => page.evaluate(() => !!navigator.serviceWorker.controller)).toBe(true);

  // Se corta la señal y se vuelve a abrir la pantalla.
  await context.setOffline(true);
  await page.reload();
  await verPantalla(page, "Registro del día");
  await expect(page.getByText("Sin conexión.").first()).toBeVisible();

  await page.getByLabel("Día que se registra").fill(ayer);
  await page.getByLabel("Aves muertas").fill("4");
  // También se puede anotar en kilos (sin señal se usa el peso por saco de la copia guardada).
  await page.getByRole("button", { name: "Anotar en kilos" }).click();
  await page.getByLabel("Alimento (kg)").fill("215");
  await page.getByLabel("Agua (L)").fill("430");
  await page.getByLabel("Peso promedio por ave (g)").fill("940");
  await page.getByRole("button", { name: "Guardar registro" }).click();
  await expect(page.getByText(`Registro del ${fechaVista(ayer)} guardado en este equipo.`)).toBeVisible();

  // Vuelve la señal: se envía solo.
  await context.setOffline(false);
  await expect(page.getByText(`Volvió la señal: el registro del ${fechaVista(ayer)} ya se envió.`)).toBeVisible({ timeout: 20_000 });

  // Quedó en el sistema: al elegir esa fecha, ya está registrada.
  await page.reload();
  await page.getByLabel("Día que se registra").fill(ayer);
  await expect(page.getByText("Ya hay un registro para esta fecha.")).toBeVisible();
});
