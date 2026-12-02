import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { AuthProvider } from "./auth";
import { ToastProvider } from "./components/ui";
import { registrarServiceWorker } from "./offline";
import "./styles.css";

registrarServiceWorker();

// Si se publicó una versión nueva con esta pestaña abierta, las pantallas viejas ya no existen:
// se recarga una vez para traer la nueva (sin señal no, y nunca más de una vez cada 30 s).
window.addEventListener("vite:preloadError", (e) => {
  if (!navigator.onLine) return;
  try {
    const ultima = Number(sessionStorage.getItem("avismart_recarga") ?? 0);
    if (Date.now() - ultima < 30_000) return;
    sessionStorage.setItem("avismart_recarga", String(Date.now()));
  } catch {
    return;
  }
  e.preventDefault();
  window.location.reload();
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <App />
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
);
