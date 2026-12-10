import { useEffect, useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ROL } from "../api";
import { useAuth } from "../auth";
import { pendientes } from "../offline";
import Pendientes from "./Pendientes";
import { Avatar, Icon, type IconName } from "./ui";

/** Subopción de un módulo del menú lateral (sin ícono, con sangría). */
export type NavSub = { to: string; label: string };
/**
 * Entrada del menú. Con `hijos` es un módulo que se despliega (acordeón) y no navega por sí mismo.
 * `activoEn`: otras rutas que pertenecen a esta entrada, para marcarla como activa.
 */
export type NavItem = { to: string; label: string; icono: IconName; contador?: number; urgente?: boolean; activoEn?: string[]; hijos?: NavSub[] };
export type NavGrupo = { titulo: string; items: NavItem[] };

/** La entrada está activa en su ruta, en sus subrutas (p. ej. el detalle de un cliente) y en sus subopciones. */
const esActivo = (item: NavItem, pathname: string) =>
  pathname === item.to || pathname.startsWith(item.to + "/") || !!item.activoEn?.includes(pathname)
  || !!item.hijos?.some((h) => pathname === h.to || pathname.startsWith(h.to + "/"));

/** Grupo del menú: título opcional (PRODUCCIÓN, GESTIÓN) y sus entradas; un solo módulo abierto a la vez. */
function GrupoNav({ grupo, pathname, abierto, alternar }: {
  grupo: NavGrupo; pathname: string; abierto: string | null; alternar: (label: string) => void;
}) {
  return (
    <nav className="nav-grupo" aria-label={grupo.titulo || "Principal"}>
      {grupo.titulo && <p className="nav-titulo">{grupo.titulo}</p>}
      {grupo.items.map((item) => {
        const activo = esActivo(item, pathname);
        if (item.hijos) {
          const desplegado = abierto === item.label;
          const id = `sub-${item.label.toLowerCase().replace(/\W+/g, "-")}`;
          return (
            <div key={item.label} className={desplegado ? "nav-modulo abierto" : "nav-modulo"}>
              <button type="button" className={activo ? "nav-link nav-padre dentro" : "nav-link nav-padre"} aria-expanded={desplegado} aria-controls={id}
                onClick={() => alternar(item.label)}>
                <Icon name={item.icono} />
                <span>{item.label}</span>
                {!!item.contador && <span className={item.urgente ? "nav-contador riesgo" : "nav-contador"}>{item.contador}</span>}
                <Icon name={desplegado ? "chevronArriba" : "chevronAbajo"} size={15} />
              </button>
              {desplegado && (
                <div className="nav-subs" id={id}>
                  {item.hijos.map((h) => {
                    const actual = pathname === h.to || pathname.startsWith(h.to + "/");
                    return (
                      <Link key={h.to} to={h.to} className={actual ? "nav-sub activo" : "nav-sub"} aria-current={actual ? "page" : undefined}>
                        {h.label}
                      </Link>
                    );
                  })}
                </div>
              )}
            </div>
          );
        }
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
export default function Layout({ subtitulo, grupos, barra, cuenta, contexto, derecha, children, conPendientes = false }: {
  subtitulo: string;
  /** Menú del usuario (su cuenta y los ajustes): se abre al pulsar su nombre, abajo en la barra lateral. */
  cuenta?: NavItem[];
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
  const { pathname, search } = useLocation();
  const [menu, setMenu] = useState(false);
  const [cuentaAbierta, setCuentaAbierta] = useState(false);
  // Acordeón: queda abierto el módulo de la pantalla actual (también al llegar desde una alerta o un enlace).
  const moduloActual = () => grupos.flatMap((g) => g.items).find((i) => i.hijos && esActivo(i, pathname))?.label ?? null;
  const [abierto, setAbierto] = useState<string | null>(moduloActual);

  useEffect(() => { setMenu(false); setCuentaAbierta(false); setAbierto(moduloActual()); }, [pathname, search]);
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
        {grupos.map((grupo) => (
          <GrupoNav key={grupo.titulo || "principal"} grupo={grupo} pathname={pathname} abierto={abierto}
            alternar={(label) => setAbierto((a) => (a === label ? null : label))} />
        ))}
        {cuenta && cuentaAbierta && (
          <nav className="menu-cuenta" id="menu-cuenta" aria-label="Tu cuenta">
            {cuenta.map((item) => {
              const activo = pathname + search === item.to || (item.to === pathname && !search);
              return (
                <Link key={item.to} to={item.to} className={activo ? "nav-link activo" : "nav-link"} aria-current={activo ? "page" : undefined}>
                  <Icon name={item.icono} />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>
        )}
        <div className={cuenta && esActivo(cuenta[0], pathname) ? "sidebar-usuario activo" : "sidebar-usuario"}>
          {cuenta ? (
            <button className="usuario-boton" type="button" aria-expanded={cuentaAbierta} aria-controls="menu-cuenta" aria-label={`Tu cuenta y ajustes: ${usuario.nombre}`} title="Tu cuenta y ajustes"
              onClick={() => setCuentaAbierta((v) => !v)}>
              <Avatar nombre={usuario.nombre} />
              <div>
                <strong>{usuario.nombre}</strong>
                <small>{usuario.soporte ? "Soporte AviSmart" : ROL[usuario.rol]}</small>
              </div>
              <Icon name={cuentaAbierta ? "chevronAbajo" : "chevronArriba"} size={16} />
            </button>
          ) : (
            <>
              <Avatar nombre={usuario.nombre} />
              <div>
                <strong>{usuario.nombre}</strong>
                <small>{usuario.soporte ? "Soporte AviSmart" : ROL[usuario.rol]}</small>
              </div>
            </>
          )}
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
          <button type="button" className={menu ? "activo" : ""} aria-expanded={menu} onClick={() => setMenu(true)}>
            <span className="barra-icono"><Icon name="menu" size={22} /></span>
            Más
          </button>
        </nav>
      )}
    </div>
  );
}
