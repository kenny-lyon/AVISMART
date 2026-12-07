import { expect, test } from "@playwright/test";
import { CUENTA, diaLocal, entrar, fechaVista, menu, verPantalla } from "./ayuda";

/**
 * Causa de las bajas, de punta a punta: el operario envía las bajas con lo que vio → el veterinario deja la causa
 * probable y manda muestras al laboratorio → anota el resultado → confirma la causa → el productor la ve en el panel.
 */
test.describe.serial("Causa de las bajas", () => {
  const dia = fechaVista(diaLocal(2)); // día 18 del lote de prueba: 3 bajas, bajo el umbral

  test("operario: envía las bajas del día al veterinario", async ({ page }) => {
    await entrar(page, CUENTA.operario);
    await menu(page).getByRole("link", { name: "Revisión de bajas" }).click();
    await verPantalla(page, "Revisión de bajas");
    await page.getByRole("tab", { name: /Todos/ }).click();
    const articulo = page.locator("article.baja-dia").filter({ hasText: dia });
    await articulo.getByRole("button", { name: "Enviar al veterinario" }).click();

    const formulario = page.locator(".drawer");
    await formulario.getByLabel("Abdomen hinchado o con líquido").check();
    await formulario.getByLabel("Cresta o patas moradas").check();
    await formulario.getByLabel("Nota para el veterinario").fill("Estaban cerca de la puerta, donde entra más frío.");
    await formulario.screenshot({ path: "e2e-resultados/envio-bajas.png" });
    await formulario.getByRole("button", { name: "Enviar al veterinario" }).click();

    await expect(page.locator("[data-sileo-toast]").filter({ hasText: "Bajas enviadas al veterinario" })).toBeVisible();
    await expect(articulo).toContainText("Enviado al veterinario");
    await expect(articulo).toContainText("Abdomen hinchado o con líquido");
    await expect(articulo.getByRole("button", { name: "Enviar al veterinario" })).toHaveCount(0);
  });

  test("veterinario: deja la causa probable y manda muestras al laboratorio", async ({ page }) => {
    await entrar(page, CUENTA.veterinario);
    await menu(page).getByRole("link", { name: "Revisión de bajas" }).click();
    const articulo = page.locator("article.baja-dia").filter({ hasText: dia });
    await expect(articulo).toContainText("Cresta o patas moradas"); // le llegó en Por revisar
    await articulo.getByRole("button", { name: "Evaluar" }).click();

    const formulario = page.locator(".drawer");
    await expect(formulario).toContainText("Lo que reportó el personal");
    await formulario.getByLabel("Causa probable").selectOption("Síndrome ascítico (mal de altura)");
    await formulario.locator("label.dictamen-opcion", { hasText: "Con pruebas de laboratorio" }).click();
    await formulario.getByLabel("Análisis").selectOption({ label: "Histopatología" });
    await formulario.getByRole("combobox", { name: /^Prueba/ }).selectOption("Hígado y riñón");
    await formulario.getByLabel("Muestras (aves, hisopos u órganos)").fill("4");
    await formulario.screenshot({ path: "e2e-resultados/dictamen-laboratorio.png" });
    await formulario.getByRole("button", { name: "Guardar dictamen" }).click();
    await expect(page.locator("[data-sileo-toast]").filter({ hasText: "La muestra quedó en Laboratorio" })).toBeVisible();

    await page.getByRole("tab", { name: /Causa por confirmar/ }).click();
    await expect(articulo).toContainText("Causa probable: Síndrome ascítico (mal de altura)");
    await expect(articulo).toContainText("esperando resultado");
    await expect(articulo.getByRole("button", { name: "Confirmar causa" })).toHaveCount(0);

    // Llega el resultado del laboratorio.
    await menu(page).getByRole("link", { name: "Laboratorio" }).click();
    await page.locator("tr").filter({ hasText: "Hígado y riñón" }).getByRole("button", { name: "Registrar resultado" }).click();
    await formulario.getByRole("combobox", { name: /^Resultado/ }).selectOption("POSITIVO");
    await formulario.getByLabel("Interpretación del veterinario").fill("Lesiones compatibles con hipertensión pulmonar.");
    await formulario.getByRole("button", { name: "Guardar resultado" }).click();
    await expect(page.locator("[data-sileo-toast]").filter({ hasText: "Resultado registrado." })).toBeVisible();

    // Con el resultado, confirma la causa.
    await menu(page).getByRole("link", { name: "Revisión de bajas" }).click();
    await page.getByRole("tab", { name: /Causa por confirmar/ }).click();
    await articulo.getByRole("button", { name: "Confirmar causa" }).click();
    await expect(formulario).toContainText("Lesiones compatibles con hipertensión pulmonar.");
    await formulario.getByLabel("Lo que mostraron las pruebas").fill("Histopatología: hígado congestivo y líquido en abdomen.");
    await formulario.getByRole("button", { name: "Confirmar causa" }).click();
    await expect(page.locator("[data-sileo-toast]").filter({ hasText: "Causa confirmada" })).toBeVisible();
    await page.getByRole("tab", { name: /Revisados/ }).click();
    await expect(articulo).toContainText("Causa confirmada: Síndrome ascítico (mal de altura)");
    await expect(articulo).toContainText("por laboratorio");
    await articulo.screenshot({ path: "e2e-resultados/causa-confirmada.png" });
  });

  test("productor: ve las bajas por causa en el panel", async ({ page }) => {
    await entrar(page, CUENTA.productor);
    await menu(page).getByRole("link", { name: "Panel del lote" }).click();
    const bloque = page.locator("section.panel").filter({ has: page.getByRole("heading", { name: /Bajas por causa/ }) });
    const ascitis = bloque.locator("tr").filter({ hasText: "Síndrome ascítico (mal de altura)" });
    await expect(ascitis).toBeVisible();
    await expect(bloque.locator("tr").filter({ hasText: "Sin dictamen" })).toBeVisible();
    await bloque.screenshot({ path: "e2e-resultados/bajas-por-causa.png" });
  });
});
