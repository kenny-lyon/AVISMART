// AviSmart: guarda la aplicación en el equipo para abrirla sin señal en el galpón.
// Los datos de la API nunca se guardan aquí (de eso se encarga offline.ts, por usuario y con cierre de sesión).
// Plantilla: al compilar (vite.config.ts) se escriben la versión y la lista de archivos de la aplicación.
const CACHE = "avismart-app-__VERSION__";
const INICIO = ["/", "/images/avismart-logo.png", "/favicon.ico"];
// Todas las pantallas, aunque todavía no se hayan abierto: así el registro diario abre sin señal.
const ARCHIVOS = __ARCHIVOS__;

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll([...INICIO, ...ARCHIVOS])).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((claves) => Promise.all(claves.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== self.location.origin || url.pathname.startsWith("/api/")) return;

  // Páginas: primero la red (versión nueva); sin señal, la aplicación guardada.
  if (req.mode === "navigate") {
    e.respondWith(
      fetch(req)
        .then((r) => {
          const copia = r.clone();
          caches.open(CACHE).then((c) => c.put("/", copia));
          return r;
        })
        .catch(() => caches.match("/")),
    );
    return;
  }

  // Archivos de la aplicación (llevan huella en el nombre) e imágenes: primero lo guardado.
  if (url.pathname.startsWith("/assets/") || url.pathname.startsWith("/images/")) {
    e.respondWith(
      caches.match(req).then((guardado) =>
        guardado ||
        fetch(req).then((r) => {
          if (r.ok) {
            const copia = r.clone();
            caches.open(CACHE).then((c) => c.put(req, copia));
          }
          return r;
        }),
      ),
    );
  }
});
