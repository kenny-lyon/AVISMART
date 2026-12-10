import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { api, type Alerta, type Rol } from "../api";
import { useAuth } from "../auth";
import { useLote } from "../lote";
import Layout, { type NavGrupo, type NavItem } from "./Layout";
import { Icon, Panel, Vacio } from "./ui";

/** Pantallas que necesitan un lote elegido para mostrar algo. */
const NECESITAN_LOTE = ["/panel", "/registro", "/sanidad", "/bajas", "/visitas", "/laboratorio", "/alimentacion", "/camara", "/costos"];

function SinLotes({ puedeConfigurar }: { puedeConfigurar: boolean }) {
  return (
    <Panel>
      <Vacio
        icono="lotes"
        titulo="Todavía no hay lotes"
        texto={
          puedeConfigurar ? (
            <ol className="pasos">
              <li><b>1</b> Registra tu granja avícola y sus galpones.</li>
              <li><b>2</b> Abre el primer lote en uno de los galpones.</li>
            </ol>
          ) : (
            "Cuando el productor abra un lote, aparecerá aquí."
          )
        }
        accion={
          puedeConfigurar && (
            <div className="page-actions">
              <Link className="btn" to="/hoy">Ver primeros pasos</Link>
              <Link className="btn secondary" to="/instalaciones">Granjas y galpones</Link>
              <Link className="btn secondary" to="/lotes">Abrir lote</Link>
            </div>
          )
        }
      />
    </Panel>
  );
}

/** Franja visible mientras la plataforma trabaja dentro de un cliente. */
function FranjaSoporte({ cliente }: { cliente: { id: number; nombre: string } }) {
  const { salirSoporte } = useAuth();
  const navigate = useNavigate();
  return (
    <div className="aviso alerta franja-soporte">
      <Icon name="cuentas" />
      <span>
        <b>Modo soporte</b> en <b>{cliente.nombre}</b>. Trabajas con los permisos de su productor y lo que hagas queda registrado a tu nombre.
      </span>
      <button className="btn" type="button" onClick={() => salirSoporte().then(() => navigate(`/plataforma/clientes/${cliente.id}`, { replace: true }))}>
        Salir del modo soporte
      </button>
    </div>
  );
}

/** Módulos hermanos que comparten una sola entrada del menú y se recorren con pestañas arriba de la pantalla. */
type Seccion = { nombre: string; roles: Rol[]; pestanas: { to: string; label: string; roles?: Rol[] }[] };
const SECCIONES: Seccion[] = [
  {
    nombre: "Sanidad",
    roles: ["PRODUCTOR", "OPERARIO", "VETERINARIO"],
    pestanas: [
      { to: "/sanidad", label: "Vacunas y tratamientos" },
      { to: "/bajas", label: "Revisión de bajas" },
      { to: "/laboratorio", label: "Laboratorio" },
      { to: "/visitas", label: "Visitas técnicas" },
    ],
  },
  { nombre: "Alimento", roles: ["PRODUCTOR", "OPERARIO", "VETERINARIO"], pestanas: [{ to: "/alimentacion", label: "Plan de alimento" }, { to: "/bodega", label: "Bodega" }] },
  { nombre: "Dinero", roles: ["PRODUCTOR"], pestanas: [{ to: "/costos", label: "Costos del lote" }, { to: "/sunat", label: "Compras y ventas (SUNAT)" }] },
];
const rutas = (nombre: string) => SECCIONES.find((s) => s.nombre === nombre)!.pestanas.map((p) => p.to);

/**
 * Menú corto por rol: arriba lo del día a día; lo que se usa de vez en cuando, en «Más».
 * Cada rol ve solo lo que usa (antes eran 14 a 19 opciones a la vista).
 */
function menuDelRol(rol: Rol, abiertas: number): NavGrupo[] {
  const alertas: NavItem = { to: "/alertas", label: "Alertas", icono: "alertas", contador: abiertas, urgente: true };
  const calendario: NavItem = { to: "/calendario", label: "Calendario", icono: "calendario" };
  const panel: NavItem = { to: "/panel", label: "Panel del lote", icono: "panel" };
  const sanidad: NavItem = { to: "/sanidad", label: "Sanidad", icono: "sanidad", activoEn: rutas("Sanidad") };
  const camara: NavItem = { to: "/camara", label: "Cámara", icono: "camara" };
  const bioseguridad: NavItem = { to: "/bioseguridad", label: "Bioseguridad", icono: "llave" };
  const medicamentos: NavItem = { to: "/medicamentos", label: "Libro de medicamentos", icono: "lotes" };
  const protocolos: NavItem = { to: "/protocolos", label: "Protocolos", icono: "registro" };
  const comparativo: NavItem = { to: "/comparativo", label: "Comparativo", icono: "grafico" };

  if (rol === "VETERINARIO") {
    return [
      // El veterinario compara mortalidad, conversión y antibióticos entre campañas (sin los datos económicos).
      { titulo: "", items: [{ to: "/veterinario", label: "Mi bandeja", icono: "check" }, calendario, sanidad, panel, comparativo, alertas] },
      {
        titulo: "Más", plegable: true,
        items: [protocolos, bioseguridad, medicamentos, { to: "/alimentacion", label: "Alimentación", icono: "alimento", activoEn: rutas("Alimento") }, camara,
          { to: "/config", label: "Parámetros y cuenta", icono: "config" }],
      },
    ];
  }
  if (rol === "OPERARIO") {
    return [
      {
        titulo: "",
        items: [{ to: "/hoy", label: "Hoy", icono: "check" }, { to: "/registro", label: "Registro del día", icono: "registro" }, calendario, sanidad,
          { to: "/bodega", label: "Bodega de alimento", icono: "bodega", activoEn: rutas("Alimento") }, alertas],
      },
      { titulo: "Más", plegable: true, items: [panel, bioseguridad, medicamentos, protocolos, camara, { to: "/config", label: "Mi cuenta", icono: "config" }] },
    ];
  }
  return [
    {
      titulo: "",
      items: [{ to: "/hoy", label: "Hoy", icono: "check" }, calendario, panel, { to: "/lotes", label: "Lotes", icono: "lotes" }, sanidad,
        { to: "/alimentacion", label: "Alimento", icono: "alimento", activoEn: rutas("Alimento") },
        { to: "/costos", label: "Dinero", icono: "dinero", activoEn: rutas("Dinero") }, alertas],
    },
    {
      titulo: "Más", plegable: true,
      items: [{ to: "/registro", label: "Registro del día", icono: "registro" }, comparativo, { to: "/instalaciones", label: "Granjas y galpones", icono: "granjas" }, bioseguridad, medicamentos, protocolos, camara,
        { to: "/config", label: "Personal y ajustes", icono: "config" }],
    },
  ];
}

/** Celular: los 3 accesos de todos los días de cada rol; el resto queda en «Más» (abre el menú completo). */
function barraDelRol(rol: Rol): NavItem[] {
  const calendario: NavItem = { to: "/calendario", label: "Calendario", icono: "calendario" };
  if (rol === "VETERINARIO") {
    return [{ to: "/veterinario", label: "Bandeja", icono: "check" }, calendario, { to: "/sanidad", label: "Sanidad", icono: "sanidad", activoEn: rutas("Sanidad") }];
  }
  if (rol === "OPERARIO") {
    return [{ to: "/hoy", label: "Hoy", icono: "check" }, { to: "/registro", label: "Registrar", icono: "mas" }, calendario];
  }
  return [{ to: "/hoy", label: "Hoy", icono: "check" }, calendario, { to: "/panel", label: "Panel", icono: "panel" }];
}

/** El recordatorio de datos de contacto se puede cerrar: vuelve a aparecer después de 24 horas. */
const HORAS_RECORDATORIO = 24;
const claveRecordatorio = (id: number) => `avismart_recordatorio_contacto_${id}`;

function recordatorioPospuesto(id: number) {
  try {
    const hasta = Number(localStorage.getItem(claveRecordatorio(id)) ?? 0);
    return Date.now() < hasta;
  } catch {
    return false;
  }
}

function posponerRecordatorio(id: number) {
  try {
    localStorage.setItem(claveRecordatorio(id), String(Date.now() + HORAS_RECORDATORIO * 3600 * 1000));
  } catch {
    /* sin almacenamiento local: se vuelve a mostrar en la próxima carga */
  }
}

export default function Shell({ children }: { children: React.ReactNode }) {
  const { usuario } = useAuth();
  const { resumen, loteId, elegir } = useLote();
  const { pathname } = useLocation();
  const [abiertas, setAbiertas] = useState(0);
  const [, setPospuesto] = useState(0);

  useEffect(() => {
    const contar = () =>
      api<Alerta[]>("/alertas")
        .then((lista) => setAbiertas(lista.filter((a) => a.estado !== "ATENDIDA").length))
        .catch(() => setAbiertas(0));
    contar();
    window.addEventListener("avismart:cambios", contar);
    return () => window.removeEventListener("avismart:cambios", contar);
  }, [pathname]);

  if (!usuario) return null;
  const rol = usuario.rol;
  const puede = (...roles: string[]) => roles.includes(rol);
  const variasGranjas = (resumen?.granjas.length ?? 0) > 1;
  const sinLotes = resumen !== null && resumen.lotes.length === 0 && NECESITAN_LOTE.includes(pathname);
  const lote = resumen?.lotes.find((l) => l.id === loteId);

  const grupos = menuDelRol(rol, abiertas);
  const barra = barraDelRol(rol);
  const seccion = SECCIONES.find((s) => s.pestanas.some((p) => p.to === pathname) && s.roles.includes(rol));
  // El productor es la cuenta principal del cliente: se le pide completar su contacto de respaldo.
  const faltaContacto =
    rol === "PRODUCTOR" && !usuario.soporte && (!usuario.telefono || !usuario.correo_alterno) && pathname !== "/config" && !recordatorioPospuesto(usuario.id);

  return (
    <Layout
      conPendientes
      subtitulo={resumen?.organizacion.nombre ?? "Engorde"}
      grupos={grupos}
      barra={barra}
      contexto={
        <>
          <small>{resumen?.organizacion.nombre}</small>
          <strong>{lote ? lote.granja : variasGranjas ? `${resumen?.granjas.length} granjas avícolas` : resumen?.granja?.nombre ?? "Sin granja avícola"}</strong>
        </>
      }
      derecha={
        <>
          {resumen && resumen.lotes.length > 0 && (
            <label className="selector-lote">
              <span>Lote</span>
              <select value={loteId ?? ""} onChange={(e) => elegir(Number(e.target.value))}>
                {resumen.lotes.map((l) => (
                  <option key={l.id} value={l.id}>
                    {variasGranjas ? `${l.granja} · ` : ""}{l.galpon} · {l.linea} · día {l.dia_vida}{l.estado === "CERRADO" ? " (cerrado)" : ""}
                  </option>
                ))}
              </select>
            </label>
          )}
          <Link className="icon-btn campana" to="/alertas" aria-label={`Alertas abiertas: ${abiertas}`} title="Alertas">
            <Icon name="alertas" />
            {abiertas > 0 && <span className="campana-num">{abiertas}</span>}
          </Link>
        </>
      }
    >
      {usuario.soporte && usuario.organizacion && <FranjaSoporte cliente={usuario.organizacion} />}
      {faltaContacto && (
        <div className="aviso info aviso-cerrable">
          <Icon name="cuentas" />
          <span>
            Completa tu <b>celular con WhatsApp</b> y un <b>correo de respaldo</b>. Los usamos solo para verificar que eres tú si alguna vez pierdes el acceso.{" "}
            <Link to="/config?pestana=cuenta">Completar ahora</Link>
          </span>
          <button
            type="button"
            className="aviso-cerrar"
            aria-label="Recordármelo más tarde"
            title="Recordármelo más tarde"
            onClick={() => { posponerRecordatorio(usuario.id); setPospuesto((n) => n + 1); }}
          >
            ×
          </button>
        </div>
      )}
      {seccion && (
        <nav className="modulo-tabs" aria-label={seccion.nombre}>
          {seccion.pestanas.filter((p) => !p.roles || p.roles.includes(rol)).map((p) => (
            <Link key={p.to} to={p.to} className={p.to === pathname ? "activo" : ""} aria-current={p.to === pathname ? "page" : undefined}>
              {p.label}
            </Link>
          ))}
        </nav>
      )}
      {sinLotes ? <SinLotes puedeConfigurar={puede("PRODUCTOR")} /> : children}
    </Layout>
  );
}
