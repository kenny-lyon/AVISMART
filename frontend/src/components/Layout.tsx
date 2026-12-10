import { useEffect, useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ROL } from "../api";
import { useAuth } from "../auth";
import { pendientes } from "../offline";
import Pendientes from "./Pendientes";
import { Avatar, Icon, type IconName } from "./ui";

/** `activoEn`: otras rutas que pertenecen a esta entrada (sus pestañas), para marcarla como activa. */
export type NavItem = { to: string; label: string; icono: IconName; contador?: number; urgente?: boolean; activoEn?: string[] };
/** `plegable`: grupo «Más», cerrado salvo que se esté en una de sus pantallas o el usuario lo abra. */
export type NavGrupo = { titulo: string; items: NavItem[]; plegable?: boolean };

const CLAVE_MAS = "avismart_menu_mas";

/** La entrada está activa en su ruta, en sus subrutas (p. ej. el detalle de un cliente) y en sus pestañas. */
const esActivo = (item: NavItem, pathname: string) =>
  pathname === item.to || pathname.startsWith(item.to + "/") || !!item.activoEn?.includes(pathname);

/** `desplegado`: el menú se abrió con «Más» de la barra inferior, así que el grupo «Más» se muestra abierto. */
function GrupoNav({ grupo, pathname, desplegado = false }: { grupo: NavGrupo; pathname: string; desplegado?: boolean }) {
  const dentro = grupo.items.some((i) => esActivo(i, pathname));
  const [abierto, setAbierto] = useState(() => {
    try { return localStorage.getItem(CLAVE_MAS) === "1"; } catch { return false; }
  });
  const visible = !grupo.plegable || abierto || dentro || desplegado;
  const alternar = () => {
    const nuevo = !abierto;
    setAbierto(nuevo);
    try { localStorage.setItem(CLAVE_MAS, nuevo ? "1" : "0"); } catch { /* sin almacenamiento local */ }
  };
  return (
    <nav className={grupo.plegable ? "nav-grupo plegable" : "nav-grupo"} aria-label={grupo.titulo || "Principal"}>
      {grupo.plegable ? (
        <button type="button" className="nav-mas" aria-expanded={visible} disabled={dentro} onClick={alternar}>
          <span>{grupo.titulo}</span>
          <Icon name={visible ? "subir" : "descarga"} size={14} />
        </button>
      ) : (
        grupo.titulo && <p className="nav-titulo">{grupo.titulo}</p>
      )}
      {visible && grupo.items.map((item) => {
        const activo = esActivo(item, pathname);
        return (
          <Link key={item.to} to={item.to} className={activo ? "nav-link activo" : "nav-link"} aria-current={activo ? "page" : undefined}>
            <Icon name={item.icono} />
            <span>{item.label}</span>
            {!!item.contador && <span className={item.urgente ? "nav-contador riesgo" : "nav-contador"}>{item.contador}</span>}
          </Link>
        );
      })}
    </nav>
  );
}

/** Marco común del sistema interno: barra lateral, barra superior y contenido. */
export default function Layout({ subtitulo, grupos, barra, contexto, derecha, children, conPendientes = false }: {
  subtitulo: string;
  /** Celular: accesos fijos abajo (los de todos los días) y «Más», que abre el menú completo. */
  barra?: NavItem[];
  /** Sistema del cliente: muestra y envía los registros guardados sin señal (necesita LoteProvider). */
  conPendientes?: boolean;
  grupos: NavGrupo[];
  contexto?: ReactNode;
  derecha?: ReactNode;
  children: ReactNode;
}) {
  const { usuario, salir } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [menu, setMenu] = useState(false);
  const [desdeBarra, setDesdeBarra] = useState(false);

  useEffect(() => { setMenu(false); setDesdeBarra(false); }, [pathname]);
  if (!usuario) return null;

  return (
    <div className={["app", menu && "menu-abierto", barra && "con-barra"].filter(Boolean).join(" ")}>
      <aside className="sidebar">
        <Link className="sidebar-brand" to="/">
          <img src="/images/avismart-logo.png" alt="" />
          <span>
            <strong>AviSmart</strong>
            <small>{subtitulo}</small>
          </span>
        </Link>
        {grupos.map((grupo) => <GrupoNav key={grupo.titulo || "principal"} grupo={grupo} pathname={pathname} desplegado={desdeBarra} />)}
        <div className="sidebar-usuario">
          <Avatar nombre={usuario.nombre} />
          <div>
            <strong>{usuario.nombre}</strong>
            <small>{usuario.soporte ? "Soporte AviSmart" : ROL[usuario.rol]}</small>
          </div>
          <button
            className="icon-btn"
            type="button"
            title="Cerrar sesión"
            aria-label="Cerrar sesión"
            onClick={() => {
              const n = pendientes(usuario.id).length;
              if (n && !window.confirm(`Hay ${n} registro(s) guardados en este equipo que aún no se enviaron. Si cierras sesión no se enviarán hasta que vuelvas a entrar con esta cuenta en este equipo. ¿Cerrar sesión igual?`)) return;
              salir();
              navigate("/login");
            }}
          >
            <Icon name="salir" />
          </button>
        </div>
      </aside>
      <div className="capa-menu" onClick={() => setMenu(false)} />
      <div className="contenido">
        <header className="topbar">
          <button className="icon-btn topbar-menu" type="button" aria-label="Abrir menú" onClick={() => setMenu(true)}>
            <Icon name="menu" />
          </button>
          <div className="topbar-contexto">{contexto}</div>
          <div className="topbar-derecha">{derecha}</div>
        </header>
        <main className="pagina">
          {conPendientes && <Pendientes />}
          {children}
        </main>
      </div>
      {barra && (
        <nav className="barra-inferior" aria-label="Accesos rápidos">
          {barra.map((item) => {
            const activo = esActivo(item, pathname);
            return (
              <Link key={item.to} to={item.to} className={activo ? "activo" : ""} aria-current={activo ? "page" : undefined}>
                <span className="barra-icono">
                  <Icon name={item.icono} size={22} />
                  {!!item.contador && <span className="barra-contador">{item.contador}</span>}
                </span>
                {item.label}
              </Link>
            );
          })}
          <button type="button" className={menu ? "activo" : ""} aria-expanded={menu} onClick={() => { setDesdeBarra(true); setMenu(true); }}>
            <span className="barra-icono"><Icon name="menu" size={22} /></span>
            Más
          </button>
        </nav>
      )}
    </div>
  );
}
