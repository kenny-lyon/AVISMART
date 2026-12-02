import { defineConfig } from "@playwright/test";

/**
 * Pruebas de pantallas: npm run test:e2e
 * Levantan su propia API (e2e/api_pruebas.py: base temporal nueva, puerto 8110) y la web compilada (puerto 4180),
 * así nunca tocan la base real ni el sistema encendido. Usan el Chrome instalado; en un servidor sin Chrome:
 * npx playwright install chromium y E2E_CHROMIUM=1.
 */
const PYTHON = process.platform === "win32" ? "..\\backend\\.venv\\Scripts\\python.exe" : "../backend/.venv/bin/python";

export default defineConfig({
  testDir: "./e2e",
  // Las pruebas comparten la base (un mismo lote): van una tras otra, en orden.
  workers: 1,
  fullyParallel: false,
  timeout: 45_000,
  expect: { timeout: 10_000 },
  reporter: [["list"], ["html", { open: "never", outputFolder: "e2e-informe" }]],
  outputDir: "e2e-resultados",
  use: {
    baseURL: "http://localhost:4180",
    channel: process.env.E2E_CHROMIUM ? undefined : "chrome",
    locale: "es-PE",
    timezoneId: "America/Lima",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  webServer: [
    {
      command: `${PYTHON} e2e/api_pruebas.py`,
      url: "http://127.0.0.1:8110/api/salud",
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: "npm run build && npx vite preview --port 4180 --strictPort",
      url: "http://localhost:4180",
      env: { AVISMART_API: "http://127.0.0.1:8110" },
      reuseExistingServer: false,
      timeout: 180_000,
    },
  ],
});
