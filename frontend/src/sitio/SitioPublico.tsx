import { Suspense, useEffect, useLayoutEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate, useNavigationType } from "react-router-dom";
import { inicio } from "../api";
import { useAuth } from "../auth";
import ConfirmarSalida, { AvatarRol, textoRol, type Salida } from "../components/ConfirmarSalida";
import { useToast } from "../components/ui";
import { Icon } from "./comun";
import { FUNCIONES } from "./contenido";
import "../pages/landing.css";
import "./sitio.css";

/**
 * Marco del sitio público (portada, Qué resuelve, Funcionalidades, Servicios y Contacto):
 * el encabezado fijo con las pestañas y la cuenta, el pie y el manejo del desplazamiento entre páginas.
 * Queda montado al pasar de una página a otra, así la marca de la pestaña activa se desliza de una a otra.
 */

const PESTANAS = [
  { to: "/", label: "Inicio", end: true },
  { to: "/que-resuelve", label: "Qué resuelve" },
  { to: "/funcionalidades", label: "Funcionalidades" },
  { to: "/servicios", label: "Servicios" },
  { to: "/contacto", label: "Contacto" },
];

/** Posición de la página en cada entrada del historial, para volver al mismo punto con «Atrás». */
const posiciones = new Map<string, number>();

function useDesplazamientoEntrePaginas() {
  const location = useLocation();
  const tipo = useNavigationType();

  // El navegador no debe restaurar por su cuenta: las páginas cargan por partes y quedaba a medio camino.
  useEffect(() => {
    if (!("scrollRestoration" in window.history)) return;
    const antes = window.history.scrollRestoration;
    window.history.scrollRestoration = "manual";
    return () => {
      window.history.scrollRestoration = antes;
    };
  }, []);

  // Al entrar a una página: con «Atrás» o «Adelante» vuelve a donde estaba; con un enlace, arriba (o al ancla #).
  useLayoutEffect(() => {
    const guardada = posiciones.get(location.key);
    if (tipo === "POP" && guardada !== undefined) {
      window.scrollTo(0, guardada);
    } else {
      const ancla = location.hash ? document.getElementById(decodeURIComponent(location.hash.slice(1))) : null;
      if (ancla) ancla.scrollIntoView();
      else window.scrollTo(0, 0);
    }
    const clave = location.key;
    const guardar = () => posiciones.set(clave, window.scrollY);
    window.addEventListener("scroll", guardar, { passive: true });
    return () => window.removeEventListener("scroll", guardar);
  }, [location.key]); // eslint-disable-line react-hooks/exhaustive-deps
}

/** ¿Ya se bajó en la página? (encabezado sólido) y ¿lo suficiente para mostrar «subir»? */
function useBajado() {
  const [estado, setEstado] = useState({ bajado: false, lejos: false });
  useEffect(() => {
    const revisar = () => {
      const y = window.scrollY;
      setEstado((e) => (e.bajado === y > 24 && e.lejos === y > 700 ? e : { bajado: y > 24, lejos: y > 700 }));
    };
    revisar();
    window.addEventListener("scroll", revisar, { passive: true });
    return () => window.removeEventListener("scroll", revisar);
  }, []);
  return estado;
}

/** Barra amarilla bajo la pestaña activa: se mide la pestaña y la barra se desliza hasta ella. */
function useIndicador(nav: React.RefObject<HTMLElement | null>, pathname: string) {
  useLayoutEffect(() => {
    const el = nav.current;
    if (!el) return;
    const medir = () => {
      const activa = el.querySelector<HTMLElement>("a.active");
      el.style.setProperty("--ind-x", `${activa?.offsetLeft ?? 0}px`);
      el.style.setProperty("--ind-w", `${activa?.offsetWidth ?? 0}px`);
    };
    medir();
    // La primera vez aparece en su sitio; desde ahí se desliza (la clase activa la transición).
    const marco = requestAnimationFrame(() => el.classList.add("indicador-listo"));
    window.addEventListener("resize", medir);
    document.fonts?.ready.then(medir).catch(() => undefined);
    return () => {
      cancelAnimationFrame(marco);
      window.removeEventListener("resize", medir);
    };
  }, [nav, pathname]);
}

/** Lado derecho del encabezado: quién tiene la sesión abierta (o que falta iniciarla) y el menú de la cuenta. */
function CuentaEncabezado() {
  const { usuario, listo, salir } = useAuth();
  const avisar = useToast();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [abierto, setAbierto] = useState(false);
  const [salida, setSalida] = useState<Salida | null>(null);
  const caja = useRef<HTMLDivElement>(null);
  const botonCuenta = useRef<HTMLButtonElement>(null);

  useEffect(() => setAbierto(false), [pathname]);
  useEffect(() => {
    if (!abierto) return;
    const fuera = (e: PointerEvent) => {
      if (!caja.current?.contains(e.target as Node)) setAbierto(false);
    };
    const tecla = (e: KeyboardEvent) => {
      if (e.key === "Escape") setAbierto(false);
    };
    document.addEventListener("pointerdown", fuera);
    document.addEventListener("keydown", tecla);
    return () => {
      document.removeEventListener("pointerdown", fuera);
      document.removeEventListener("keydown", tecla);
    };
  }, [abierto]);

  // Mientras se confirma la sesión se reserva el lugar del botón (invisible) para que las pestañas no salten.
  if (!listo) return <div className="pf-cuenta" aria-hidden="true" style={{ visibility: "hidden" }}><span className="pf-button yellow pf-entrar"><Icon name="user" /><span>Iniciar sesión</span></span></div>;

  // Sin sesión: un solo botón; el icono de persona indica que aún no se ha iniciado sesión.
  if (!usuario) {
    return (
      <div className="pf-cuenta">
        <Link className="pf-button yellow pf-entrar" to="/login" title="Aún no has iniciado sesión" aria-label="Iniciar sesión (aún no has iniciado sesión)">
          <Icon name="user" /><span>Iniciar sesión</span>
        </Link>
      </div>
    );
  }

  const cuenta = usuario;
  const rolTexto = textoRol(cuenta);

  /** Primero pregunta; la sesión recién se cierra cuando la persona acepta. */
  function pedirSalida(tipo: Salida) {
    setAbierto(false);
    setSalida(tipo);
  }

  function cancelarSalida() {
    setSalida(null);
    botonCuenta.current?.focus();
  }

  /** Aceptó: cierra la sesión. Al cambiar de usuario lleva al login para entrar con otra cuenta. */
  function confirmarSalida() {
    const tipo = salida;
    setSalida(null);
    salir();
    if (tipo === "cambiar") navigate("/login", { state: { cuentaAnterior: cuenta.nombre } });
    else avisar(`Sesión de ${cuenta.nombre} cerrada.`);
  }

  return (
    <div className="pf-cuenta" ref={caja}>
      <Link className="pf-button yellow" to={inicio(cuenta)}>Ir al panel</Link>
      <button
        ref={botonCuenta}
        type="button"
        className={abierto ? "pf-cuenta-boton abierto" : "pf-cuenta-boton"}
        aria-haspopup="menu"
        aria-expanded={abierto}
        aria-label={`Cuenta de ${cuenta.nombre}, ${rolTexto}`}
        onClick={() => setAbierto(!abierto)}
      >
        <AvatarRol usuario={cuenta} />
        <span className="pf-cuenta-texto"><strong>{cuenta.nombre.split(/\s+/)[0]}</strong><small>{rolTexto}</small></span>
        <span className="pf-cuenta-flecha"><Icon name="caret" /></span>
      </button>
      {abierto && (
        <div className="pf-cuenta-menu" role="menu">
          <div className="pf-cuenta-ficha">
            <AvatarRol usuario={cuenta} grande />
            <div>
              <strong>{cuenta.nombre}</strong>
              <small>{cuenta.email}</small>
              <span className={`pf-rol-chip rol-${cuenta.rol.toLowerCase()}`}>{rolTexto}</span>
            </div>
          </div>
          <p className="pf-cuenta-estado"><i />Sesión iniciada{cuenta.organizacion ? ` · ${cuenta.organizacion.nombre}` : ""}</p>
          <Link role="menuitem" to={inicio(cuenta)}><Icon name="panel" />Ir a mi panel</Link>
          <button role="menuitem" type="button" onClick={() => pedirSalida("cambiar")}><Icon name="swap" />Cambiar de usuario</button>
          <button role="menuitem" type="button" className="salir" onClick={() => pedirSalida("cerrar")}><Icon name="logout" />Cerrar sesión</button>
        </div>
      )}
      {salida && (
        <ConfirmarSalida salida={salida} cuenta={cuenta} onCancelar={cancelarSalida} onAceptar={confirmarSalida} />
      )}
    </div>
  );
}

function Encabezado({ bajado }: { bajado: boolean }) {
  const { pathname } = useLocation();
  const [menu, setMenu] = useState(false);
  const nav = useRef<HTMLElement>(null);
  useIndicador(nav, pathname);
  useEffect(() => setMenu(false), [pathname]);

  return (
    <header className={`pf-header fijo${bajado || menu ? " solido" : ""}`}>
      <Link className="pf-brand" to="/" aria-label="AviSmart, inicio">
        <img className="pf-brand-mark" src="/images/avismart-logo.png" alt="" />
        <span><strong>AviSmart</strong><small>Gestión avícola</small></span>
      </Link>
      <nav ref={nav} className={menu ? "pf-nav open" : "pf-nav"} aria-label="Secciones del sitio" onClick={() => setMenu(false)}>
        {PESTANAS.map((p) => <NavLink key={p.to} to={p.to} end={p.end}>{p.label}</NavLink>)}
        <span className="pf-nav-indicador" aria-hidden="true" />
      </nav>
      <div className="pf-header-actions"><CuentaEncabezado /></div>
      <button className="pf-menu-button" type="button" aria-label={menu ? "Cerrar menú" : "Abrir menú"} aria-expanded={menu} onClick={() => setMenu(!menu)}>
        <span/><span/><span/>
      </button>
    </header>
  );
}

function Pie() {
  const { usuario } = useAuth();
  return (
    <footer className="pf-footer">
      <div className="pf-container pf-footer-grid pf-footer-sitio">
        <div>
          <Link className="pf-brand footer" to="/"><img className="pf-brand-mark" src="/images/avismart-logo.png" alt="" /><span><strong>AviSmart</strong><small>Gestión avícola</small></span></Link>
          <p>Software para el seguimiento de pollos de engorde, desde el ingreso de los pollitos hasta la venta, galpón por galpón.</p>
        </div>
        <div>
          <strong>Plataforma</strong>
          <Link to="/">Inicio</Link>
          <Link to="/que-resuelve">Qué resuelve</Link>
          <Link to="/funcionalidades">Funcionalidades</Link>
          <Link to="/servicios">Servicios</Link>
        </div>
        <div>
          <strong>Funcionalidades</strong>
          {FUNCIONES.map((f) => <Link key={f.slug} to={`/funcionalidades/${f.slug}`}>{f.titulo}</Link>)}
        </div>
        <div>
          <strong>Contacto</strong>
          {/* DEMO oculto por ahora: <Link to="/contacto">Solicitar demo</Link> */}
          <Link to="/contacto">Soporte</Link>
          {usuario ? <Link to={inicio(usuario)}>Ir al panel</Link> : <Link to="/login">Iniciar sesión</Link>}
        </div>
      </div>
      <div className="pf-container pf-footer-bottom"><span>© 2026 AviSmart</span><span>Gestión responsable para producción avícola.</span></div>
    </footer>
  );
}

export default function SitioPublico() {
  const { bajado, lejos } = useBajado();
  useDesplazamientoEntrePaginas();
  return (
    <div className="pf-page">
      <a className="pf-saltar" href="#contenido">Saltar al contenido</a>
      <Encabezado bajado={bajado} />
      <div id="contenido">
        <Suspense fallback={<div className="pf-cargando" role="status">Cargando…</div>}>
          <Outlet />
        </Suspense>
      </div>
      <Pie />
      <button
        type="button"
        className={lejos ? "pf-subir visible" : "pf-subir"}
        aria-label="Volver arriba"
        title="Volver arriba"
        tabIndex={lejos ? 0 : -1}
        onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
      >
        <Icon name="up" />
      </button>
    </div>
  );
}
