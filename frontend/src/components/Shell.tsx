import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { api, type Alerta, type Rol } from "../api";
import { useAuth } from "../auth";
import { useLote } from "../lote";
import Layout, { type NavGrupo, type NavItem } from "./Layout";
import { Icon, Panel, Vacio, type IconName } from "./ui";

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

/**
 * Módulos del menú lateral que se despliegan con sus subopciones (acordeón). Una misma pantalla puede ir
 * en módulos distintos según el rol: el veterinario ve el Comparativo dentro de «Lote actual».
 */
type Sub = { to: string; label: string; roles?: Rol[] };
const MODULOS: Record<string, { icono: IconName; hijos: Sub[] }> = {
  "Lote actual": {
    icono: "panel",
    hijos: [
      { to: "/panel", label: "Panel del lote" },
      { to: "/registro", label: "Registro del día", roles: ["PRODUCTOR"] },
      { to: "/camara", label: "Cámara" },
      // El veterinario compara mortalidad, conversión y antibióticos entre campañas (sin los datos económicos).
      { to: "/comparativo", label: "Comparativo", roles: ["VETERINARIO"] },
    ],
  },
  Lotes: { icono: "lotes", hijos: [{ to: "/lotes", label: "Lotes" }, { to: "/comparativo", label: "Comparativo" }] },
  Sanidad: {
    icono: "sanidad",
    hijos: [
      { to: "/sanidad", label: "Vacunas y tratamientos" },
      { to: "/bajas", label: "Revisión de bajas" },
      { to: "/laboratorio", label: "Laboratorio" },
      { to: "/visitas", label: "Visitas técnicas" },
      { to: "/medicamentos", label: "Libro de medicamentos" },
      { to: "/protocolos", label: "Protocolos" },
    ],
  },
  Alimento: { icono: "alimento", hijos: [{ to: "/alimentacion", label: "Plan de alimento" }, { to: "/bodega", label: "Bodega" }] },
  Dinero: { icono: "dinero", hijos: [{ to: "/costos", label: "Costos del lote" }, { to: "/sunat", label: "Compras y ventas (SUNAT)" }] },
  Granja: { icono: "granjas", hijos: [{ to: "/instalaciones", label: "Granjas y galpones" }, { to: "/bioseguridad", label: "Bioseguridad" }] },
};

const modulo = (nombre: string, rol: Rol): NavItem => {
  const hijos = MODULOS[nombre].hijos.filter((h) => !h.roles || h.roles.includes(rol));
  return { to: hijos[0].to, label: nombre, icono: MODULOS[nombre].icono, hijos };
};
const rutas = (nombre: string, rol: Rol) => modulo(nombre, rol).hijos!.map((h) => h.to);

/**
 * Menú por rol: arriba lo de todos los días; luego Producción y Gestión, con módulos que se despliegan.
 * La cuenta y los ajustes van en el menú del usuario (abajo, en la barra lateral).
 */
function menuDelRol(rol: Rol, abiertas: number): NavGrupo[] {
  const alertas: NavItem = { to: "/alertas", label: "Alertas", icono: "alertas", contador: abiertas, urgente: true };
  const calendario: NavItem = { to: "/calendario", label: "Calendario", icono: "calendario" };
  const bioseguridad: NavItem = { to: "/bioseguridad", label: "Bioseguridad", icono: "llave" };

  if (rol === "VETERINARIO") {
    return [
      { titulo: "", items: [{ to: "/veterinario", label: "Mi bandeja", icono: "check" }, calendario, alertas] },
      { titulo: "Producción", items: [modulo("Lote actual", rol), modulo("Sanidad", rol), modulo("Alimento", rol), bioseguridad] },
    ];
  }
  if (rol === "OPERARIO") {
    return [
      { titulo: "", items: [{ to: "/hoy", label: "Hoy", icono: "check" }, { to: "/registro", label: "Registro del día", icono: "registro" }, calendario, alertas] },
      {
        titulo: "Producción",
        items: [{ to: "/panel", label: "Lote actual", icono: "panel", hijos: [{ to: "/panel", label: "Panel del lote" }, { to: "/camara", label: "Cámara" }] },
          modulo("Sanidad", rol), modulo("Alimento", rol), bioseguridad],
      },
    ];
  }
  return [
    { titulo: "", items: [{ to: "/hoy", label: "Hoy", icono: "check" }, calendario, alertas] },
    { titulo: "Producción", items: [modulo("Lote actual", rol), modulo("Lotes", rol), modulo("Sanidad", rol), modulo("Alimento", rol)] },
    { titulo: "Gestión", items: [modulo("Dinero", rol), modulo("Granja", rol)] },
  ];
}

/** Menú del usuario: su cuenta y los ajustes (lo que antes estaba al final de «Más»). */
function cuentaDelRol(rol: Rol): NavItem[] {
  const ajustes: NavItem =
    rol === "PRODUCTOR" ? { to: "/config", label: "Personal y ajustes", icono: "config" }
      : rol === "VETERINARIO" ? { to: "/config", label: "Parámetros y cuenta", icono: "config" }
        : { to: "/config", label: "Mi cuenta", icono: "config" };
  return [ajustes, { to: "/config?pestana=notificaciones", label: "Notificaciones", icono: "alertas" }];
}

/** Celular: los 3 accesos de todos los días de cada rol; «Más» abre el menú lateral completo. */
function barraDelRol(rol: Rol): NavItem[] {
  const calendario: NavItem = { to: "/calendario", label: "Calendario", icono: "calendario" };
  if (rol === "VETERINARIO") {
    return [{ to: "/veterinario", label: "Bandeja", icono: "check" }, calendario, { to: "/sanidad", label: "Sanidad", icono: "sanidad", activoEn: rutas("Sanidad", rol) }];
  }
  if (rol === "OPERARIO") {
    return [{ to: "/hoy", label: "Hoy", icono: "check" }, { to: "/registro", label: "Registrar", icono: "mas" }, calendario];
  }
  return [{ to: "/hoy", label: "Hoy", icono: "check" }, calendario, { to: "/panel", label: "Panel", icono: "panel", activoEn: rutas("Lote actual", rol) }];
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
  // El productor es la cuenta principal del cliente: se le pide completar su contacto de respaldo.
  const faltaContacto =
    rol === "PRODUCTOR" && !usuario.soporte && (!usuario.telefono || !usuario.correo_alterno) && pathname !== "/config" && !recordatorioPospuesto(usuario.id);

  return (
    <Layout
      conPendientes
      subtitulo={resumen?.organizacion.nombre ?? "Engorde"}
      grupos={grupos}
      barra={barra}
      cuenta={cuentaDelRol(rol)}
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
      {sinLotes ? <SinLotes puedeConfigurar={puede("PRODUCTOR")} /> : children}
    </Layout>
  );
}
