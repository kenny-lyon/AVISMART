import { useEffect, type CSSProperties, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { inicio } from "../api";
import { useAuth } from "../auth";
import type { IconName } from "./contenido";

/** Piezas comunes del sitio público: iconos, animaciones, migas de pan y cabeceras de página. */

export type Icono = IconName | "user" | "logout" | "swap" | "panel" | "left" | "right" | "up" | "home" | "caret" | "check" | "clipboard";

const TRAZOS: Record<Icono, ReactNode> = {
  chart: <><path d="M4 19V9"/><path d="M10 19V5"/><path d="M16 19v-7"/><path d="M22 19H2"/></>,
  alert: <><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9"/><path d="M10 21h4"/></>,
  health: <><path d="M12 21s-8-4.6-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 10c0 6.4-8 11-8 11Z"/><path d="M9 12h6M12 9v6"/></>,
  climate: <><path d="M14 14.8V5a2 2 0 0 0-4 0v9.8a4 4 0 1 0 4 0Z"/><path d="M12 9v7"/></>,
  users: <><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/></>,
  report: <><path d="M4 3h16v18H4z"/><path d="M8 8h8M8 12h8M8 16h5"/></>,
  camera: <><path d="M3 8a2 2 0 0 1 2-2h2.5L9 4h6l1.5 2H19a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/><circle cx="12" cy="13" r="3.5"/></>,
  scale: <><rect x="3" y="11" width="18" height="10" rx="2"/><path d="M7 11a5 5 0 0 1 10 0"/><path d="m12 11 2-3"/></>,
  lab: <><path d="M9 3h6"/><path d="M10 3v6l-5.5 9.5A1.7 1.7 0 0 0 6 21h12a1.7 1.7 0 0 0 1.5-2.5L14 9V3"/><path d="M7 15h10"/></>,
  shield: <><path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6Z"/><path d="m9 12 2 2 4-4"/></>,
  book: <><path d="M4 19V5a2 2 0 0 1 2-2h14v16H6a2 2 0 0 0-2 2 2 2 0 0 0 2 2h14"/><path d="M9 7h7"/></>,
  calendar: <><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/></>,
  wifi: <><path d="M2 8.5a15 15 0 0 1 20 0"/><path d="M5 12a10 10 0 0 1 14 0"/><path d="M8.5 15.5a5 5 0 0 1 7 0"/><path d="M12 19h.01"/><path d="M3 3l18 18"/></>,
  send: <><path d="M22 2 11 13"/><path d="M22 2 15 22l-4-9-9-4Z"/></>,
  user: <><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></>,
  logout: <><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5"/><path d="M21 12H9"/></>,
  swap: <><path d="m16 3 4 4-4 4"/><path d="M20 7H4"/><path d="m8 21-4-4 4-4"/><path d="M4 17h16"/></>,
  panel: <><rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/></>,
  left: <><path d="M19 12H5"/><path d="m12 19-7-7 7-7"/></>,
  right: <><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></>,
  up: <><path d="M12 19V5"/><path d="m5 12 7-7 7 7"/></>,
  home: <><path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5"/></>,
  caret: <path d="m6 9 6 6 6-6"/>,
  check: <path d="M20 6 9 17l-5-5"/>,
  clipboard: <><rect x="5" y="4" width="14" height="18" rx="2"/><path d="M9 4V2.5h6V4"/><path d="M9 11h6M9 15h4"/></>,
};

export function Icon({ name }: { name: Icono }) {
  return <svg viewBox="0 0 24 24" aria-hidden="true">{TRAZOS[name]}</svg>;
}

/**
 * Texto cuyas letras se elevan una a una al pasar el cursor (vuelven solas al salir).
 * Cada palabra va junta para que el salto de línea no la corte; los lectores de pantalla leen el texto completo.
 */
export function LetrasInteractivas({ texto }: { texto: string }) {
  const palabras = texto.split(" ");
  return (
    <span aria-label={texto} role="text">
      {palabras.map((palabra, p) => (
        <span key={p} aria-hidden="true">
          <span className="pf-palabra">
            {[...palabra].map((letra, l) => <span key={l} className="pf-letra">{letra}</span>)}
          </span>
          {p < palabras.length - 1 && " "}
        </span>
      ))}
    </span>
  );
}

/** Retraso de la aparición al bajar (para que las tarjetas entren una tras otra). */
export const retraso = (ms: number) => ({ "--d": `${ms}ms` }) as CSSProperties;

/**
 * Al bajar, cada bloque con la clase pf-reveal sube y aparece cuando entra en pantalla.
 * Si la persona vuelve a subir y el bloque queda por debajo de la pantalla, se reinicia y la animación se repite.
 * Cada página la llama al montarse (`clave` la repite si la misma página cambia de contenido).
 */
export function useAparecerAlBajar(clave?: string) {
  useEffect(() => {
    const bloques = document.querySelectorAll<HTMLElement>(".pf-reveal");
    if (!("IntersectionObserver" in window)) {
      bloques.forEach((b) => b.classList.add("visible"));
      return;
    }
    const observador = new IntersectionObserver(
      (entradas) => {
        for (const e of entradas) {
          if (e.isIntersecting) {
            e.target.classList.add("visible");
          } else if (e.boundingClientRect.top > 0) {
            // Salió por abajo (la persona volvió a subir): se esconde para animarse otra vez al bajar.
            e.target.classList.remove("visible");
          }
        }
      },
      // Sin margen inferior: el bloque ya está 40 px más abajo por la animación; con margen, la franja que asoma
      // al pie de la portada quedaba vacía hasta que la persona bajaba.
      { threshold: 0.1 },
    );
    bloques.forEach((b) => observador.observe(b));
    return () => observador.disconnect();
  }, [clave]);
}

/** Título de la pestaña del navegador mientras la página está abierta. */
export function useTitulo(titulo?: string) {
  useEffect(() => {
    document.title = titulo ? `${titulo} · AviSmart` : "AviSmart · Gestión avícola";
    return () => {
      document.title = "AviSmart";
    };
  }, [titulo]);
}

/** A dónde lleva el botón principal: al panel si hay sesión, si no al login. */
export function useEntrar() {
  const { usuario } = useAuth();
  return usuario ? { to: inicio(usuario), texto: "Ir al panel" } : { to: "/login", texto: "Iniciar sesión" };
}

export type Miga = { to?: string; label: string };

/**
 * «Volver» y la ruta de la página (Inicio › Funcionalidades › Control diario).
 * Volver regresa a la página anterior; si la persona entró directo con el enlace, sube un nivel en la ruta.
 */
export function Migas({ ruta }: { ruta: Miga[] }) {
  const navigate = useNavigate();
  const location = useLocation();
  const padre = [...ruta].reverse().find((m) => m.to)?.to ?? "/";
  return (
    <div className="pf-migas">
      <button type="button" className="pf-volver" onClick={() => (location.key !== "default" ? navigate(-1) : navigate(padre))}>
        <Icon name="left" />Volver
      </button>
      <nav aria-label="Estás aquí">
        <ol>
          {ruta.map((m, i) => (
            <li key={m.label}>
              {m.to ? (
                <Link to={m.to}>{i === 0 && <Icon name="home" />}{m.label}</Link>
              ) : (
                <span aria-current="page">{m.label}</span>
              )}
            </li>
          ))}
        </ol>
      </nav>
    </div>
  );
}

/**
 * Cabecera oscura de cada página, con la misma imagen en movimiento, sombra y letras interactivas de la portada.
 * `compacta`: solo la franja con Volver y la ruta (para páginas que ya tienen su propio título, como Contacto).
 */
export function CabeceraPagina({ ruta, imagen, eyebrow, titulo, icono, numero, compacta, children }: {
  ruta: Miga[];
  imagen?: string;
  eyebrow?: string;
  titulo?: string;
  icono?: Icono;
  numero?: string;
  compacta?: boolean;
  children?: ReactNode;
}) {
  return (
    <section className={compacta ? "pf-page-hero compacta" : "pf-page-hero"}>
      {imagen && <img className="pf-page-hero-img" src={imagen} alt="" />}
      <div className="pf-page-hero-shade" />
      <div className="pf-container pf-page-hero-content">
        <Migas ruta={ruta} />
        {!compacta && (
          <div className="pf-page-hero-copy">
            {icono && (
              <div className="pf-page-hero-marca">
                <span className="pf-feature-icon"><Icon name={icono} /></span>
                {numero && <b>{numero}</b>}
              </div>
            )}
            {eyebrow && <p className="pf-eyebrow light"><span />{eyebrow}</p>}
            {titulo && <h1><LetrasInteractivas texto={titulo} /></h1>}
            {children}
          </div>
        )}
      </div>
    </section>
  );
}

/** Franja amarilla de datos destacados (igual a la de la portada). */
export function Franja({ items, etiqueta }: { items: [string, string][]; etiqueta: string }) {
  return (
    <section className="pf-strip" aria-label={etiqueta}>
      <div className="pf-container">
        {items.map(([dato, detalle], i) => (
          <div key={dato} className="pf-reveal" style={retraso(i * 100)}><strong>{dato}</strong><span>{detalle}</span></div>
        ))}
      </div>
    </section>
  );
}

/** Cierre verde de cada página con el botón de entrar y un segundo enlace opcional. */
export function Llamado({ eyebrow, titulo, texto, extra }: { eyebrow: string; titulo: string; texto: string; extra?: { to: string; texto: string } }) {
  const entrar = useEntrar();
  return (
    <section className="pf-cta">
      <div className="pf-container pf-cta-inner">
        <div className="pf-reveal"><p className="pf-eyebrow light"><span />{eyebrow}</p><h2>{titulo}</h2><p>{texto}</p></div>
        <div className="pf-cta-actions pf-reveal" style={retraso(150)}>
          <Link className="pf-button yellow large" to={entrar.to}>{entrar.texto}</Link>
          {extra && <Link className="pf-button glass large" to={extra.to}>{extra.texto}</Link>}
        </div>
      </div>
    </section>
  );
}

/** Ilustración del panel del galpón (portada y «Qué resuelve»). */
export function EscenaPanel() {
  return (
    <div className="pf-dashboard-scene pf-reveal">
      <div className="pf-window">
        <div className="pf-window-bar"><i/><i/><i/><span>Panel del galpón</span></div>
        <div className="pf-window-body">
          <aside><img src="/images/avismart-logo.png" alt="" /><span className="active"/><span/><span/><span/></aside>
          <div className="pf-window-content">
            <div className="pf-skeleton-title"><span/><i/></div>
            <div className="pf-kpi-row"><div><small>Aves vivas</small><b>4 837</b></div><div><small>Mortalidad</small><b>3,26%</b></div><div><small>FCR</small><b>1,18</b></div></div>
            <div className="pf-ui-grid"><div className="pf-ui-chart"><span/><span/><span/><span/><span/><svg viewBox="0 0 240 80" preserveAspectRatio="none"><path d="M0 68C28 63 42 54 68 57s40-20 66-16 35-23 55-17 26-15 51-19"/></svg></div><div className="pf-ui-side"><b>Estado</b><span>Clima estable</span><span>Peso en rango</span><span>Vacuna pendiente</span></div></div>
          </div>
        </div>
      </div>
      <div className="pf-floating-note"><Icon name="alert"/><span><small>Nueva alerta</small><strong>Temperatura fuera de rango</strong></span></div>
    </div>
  );
}
