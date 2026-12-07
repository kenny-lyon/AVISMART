import { lazy, Suspense } from "react";
import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import { inicio } from "./api";
import PlataformaShell from "./components/PlataformaShell";
import Shell from "./components/Shell";
import { useAuth } from "./auth";
import { LoteProvider } from "./lote";

// Cada pantalla se descarga solo cuando se abre: la primera carga trae lo mínimo.
const Alertas = lazy(() => import("./pages/Alertas"));
const Camara = lazy(() => import("./pages/Camara"));
const CambiarClave = lazy(() => import("./pages/CambiarClave"));
const Confirmar = lazy(() => import("./pages/Confirmar"));
const Contacto = lazy(() => import("./pages/Contacto"));
const Configuracion = lazy(() => import("./pages/Configuracion"));
const Instalaciones = lazy(() => import("./pages/Instalaciones"));
const Landing = lazy(() => import("./pages/Landing"));
const Login = lazy(() => import("./pages/Login"));
const OlvideClave = lazy(() => import("./pages/OlvideClave"));
const RestablecerClave = lazy(() => import("./pages/RestablecerClave"));
const Lotes = lazy(() => import("./pages/Lotes"));
const Panel = lazy(() => import("./pages/Panel"));
const ClienteDetalle = lazy(() => import("./pages/plataforma/ClienteDetalle"));
const Clientes = lazy(() => import("./pages/plataforma/Clientes"));
const CuentasPlataforma = lazy(() => import("./pages/plataforma/CuentasPlataforma"));
const UsoSistema = lazy(() => import("./pages/plataforma/Uso"));
const Propietario = lazy(() => import("./pages/Propietario"));
const Registro = lazy(() => import("./pages/Registro"));
const Alimentacion = lazy(() => import("./pages/Alimentacion"));
const Sanidad = lazy(() => import("./pages/Sanidad"));
const Bajas = lazy(() => import("./pages/Bajas"));
const Comparativo = lazy(() => import("./pages/Comparativo"));
const BandejaVeterinario = lazy(() => import("./pages/BandejaVeterinario"));
const Visitas = lazy(() => import("./pages/Visitas"));
const Protocolos = lazy(() => import("./pages/Protocolos"));
const Laboratorio = lazy(() => import("./pages/Laboratorio"));
const Bioseguridad = lazy(() => import("./pages/Bioseguridad"));
const Medicamentos = lazy(() => import("./pages/Medicamentos"));
const Servicios = lazy(() => import("./pages/Servicios"));
const QueResuelve = lazy(() => import("./pages/QueResuelve"));
const Funcionalidades = lazy(() => import("./pages/Funcionalidades"));
const FuncionDetalle = lazy(() => import("./pages/FuncionDetalle"));
// Marco del sitio público: encabezado fijo con pestañas y cuenta, y pie comunes a todas sus páginas.
const SitioPublico = lazy(() => import("./sitio/SitioPublico"));

function Cargando() {
  return <p className="muted" style={{ padding: 32 }}>Cargando AviSmart…</p>;
}

/** Mientras llega una pantalla dentro del menú: el menú sigue visible. */
function CargandoPagina() {
  return <p className="muted" style={{ padding: "24px 0" }}>Cargando…</p>;
}

/** Zona de las organizaciones cliente: granjas avícolas, lotes y sanidad. */
function ZonaCliente() {
  const { usuario, listo } = useAuth();
  if (!listo) return <Cargando />;
  if (!usuario) return <Navigate to="/login" replace />;
  if (usuario.debe_cambiar_clave) return <Navigate to="/cambiar-clave" replace />;
  if (usuario.rol === "PLATAFORMA") return <Navigate to={inicio(usuario)} replace />;
  return (
    <LoteProvider>
      <Shell>
        <Suspense fallback={<CargandoPagina />}>
          <Outlet />
        </Suspense>
      </Shell>
    </LoteProvider>
  );
}

/** Zona del propietario de AviSmart: clientes y solicitudes, sin datos productivos. */
function ZonaPlataforma() {
  const { usuario, listo } = useAuth();
  if (!listo) return <Cargando />;
  if (!usuario) return <Navigate to="/login" replace />;
  if (usuario.debe_cambiar_clave) return <Navigate to="/cambiar-clave" replace />;
  if (usuario.rol !== "PLATAFORMA") return <Navigate to={inicio(usuario)} replace />;
  return (
    <PlataformaShell>
      <Suspense fallback={<CargandoPagina />}>
        <Outlet />
      </Suspense>
    </PlataformaShell>
  );
}

export default function App() {
  const { usuario, listo } = useAuth();
  return (
    <Suspense fallback={<Cargando />}>
      <Routes>
        <Route element={<SitioPublico />}>
          <Route path="/" element={<Landing />} />
          <Route path="/que-resuelve" element={<QueResuelve />} />
          <Route path="/funcionalidades" element={<Funcionalidades />} />
          <Route path="/funcionalidades/:slug" element={<FuncionDetalle />} />
          <Route path="/servicios" element={<Servicios />} />
          <Route path="/contacto" element={<Contacto />} />
        </Route>
        <Route path="/confirmar" element={<Confirmar />} />
        <Route path="/olvide-clave" element={<OlvideClave />} />
        <Route path="/restablecer-clave" element={<RestablecerClave />} />
        <Route path="/login" element={listo && usuario ? <Navigate to={usuario.debe_cambiar_clave ? "/cambiar-clave" : inicio(usuario)} replace /> : <Login />} />
        <Route path="/cambiar-clave" element={<CambiarClave />} />
        <Route path="/propietario" element={<Navigate to="/plataforma/solicitudes" replace />} />
        <Route path="/solicitudes" element={<Navigate to="/plataforma/solicitudes" replace />} />
        <Route element={<ZonaCliente />}>
          <Route path="/panel" element={<Panel />} />
          <Route path="/registro" element={<Registro />} />
          <Route path="/alimentacion" element={<Alimentacion />} />
          <Route path="/sanidad" element={<Sanidad />} />
          <Route path="/bajas" element={<Bajas />} />
          <Route path="/comparativo" element={<Comparativo />} />
          <Route path="/veterinario" element={<BandejaVeterinario />} />
          <Route path="/visitas" element={<Visitas />} />
          <Route path="/protocolos" element={<Protocolos />} />
          <Route path="/laboratorio" element={<Laboratorio />} />
          <Route path="/bioseguridad" element={<Bioseguridad />} />
          <Route path="/medicamentos" element={<Medicamentos />} />
          <Route path="/camara" element={<Camara />} />
          <Route path="/alertas" element={<Alertas />} />
          <Route path="/lotes" element={<Lotes />} />
          <Route path="/instalaciones" element={<Instalaciones />} />
          <Route path="/config" element={<Configuracion />} />
        </Route>
        <Route element={<ZonaPlataforma />}>
          <Route path="/plataforma/clientes" element={<Clientes />} />
          <Route path="/plataforma/clientes/:id" element={<ClienteDetalle />} />
          <Route path="/plataforma/solicitudes" element={<Propietario />} />
          <Route path="/plataforma/cuentas" element={<CuentasPlataforma />} />
          <Route path="/plataforma/uso" element={<UsoSistema />} />
        </Route>
        <Route path="*" element={<Navigate to={usuario ? inicio(usuario) : "/"} replace />} />
      </Routes>
    </Suspense>
  );
}
