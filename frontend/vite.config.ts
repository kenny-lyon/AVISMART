import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

/**
 * Escribe dist/sw.js a partir de la plantilla ./sw.js con la lista de archivos de esta versión.
 * La versión es la huella de esa lista: si cambia la aplicación, cambia sw.js y el navegador
 * instala la nueva, guarda todas las pantallas y borra las de la versión anterior.
 */
function serviceWorker(): Plugin {
  return {
    name: "avismart-sw",
    apply: "build",
    generateBundle(_, bundle) {
      const archivos = Object.keys(bundle)
        .filter((f) => f.startsWith("assets/") && !f.endsWith(".map"))
        .sort()
        .map((f) => "/" + f);
      const version = createHash("sha256").update(archivos.join("\n")).digest("hex").slice(0, 10);
      const fuente = readFileSync(new URL("./sw.js", import.meta.url), "utf-8")
        .replace("__VERSION__", version)
        .replace("__ARCHIVOS__", JSON.stringify(archivos));
      this.emitFile({ type: "asset", fileName: "sw.js", source: fuente });
    },
  };
}

export default defineConfig({
  plugins: [react(), serviceWorker()],
  build: {
    rollupOptions: {
      output: {
        // React y el router cambian poco: van aparte y el navegador los conserva entre versiones.
        manualChunks(id) {
          if (/node_modules[\\/](react|react-dom|scheduler|react-router|react-router-dom|cookie|set-cookie-parser)[\\/]/.test(id)) return "react";
          if (/node_modules[\\/](leaflet|react-leaflet|@react-leaflet)[\\/]/.test(id)) return "mapa";
        },
      },
    },
  },
  server: {
    port: 5173,
    proxy: {
      // xfwd envía la IP real del visitante al backend (límites por IP del formulario de contacto).
      // AVISMART_API: otra API (las pruebas de pantallas usan la suya, con una base temporal).
      "/api": { target: process.env.AVISMART_API || "http://127.0.0.1:8000", xfwd: true },
    },
  },
});
