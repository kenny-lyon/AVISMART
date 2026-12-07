import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { EscenaPanel, Icon, LetrasInteractivas, retraso, useAparecerAlBajar, useTitulo } from "../sitio/comun";
import { FUNCIONES, PASOS } from "../sitio/contenido";

const PANTALLAS = 3; // video, gallinas en pastoreo y gallinas en el galpón
// 1 s de deslizamiento + 6 s con la pantalla completa y quieta. Si se cambia, ajustar pf-ken en landing.css.
const SEGUNDOS_PANTALLA = 7;

/**
 * Portada. El encabezado (pestañas y cuenta) y el pie son comunes a todo el sitio público: sitio/SitioPublico.tsx.
 */
export default function Landing() {
  const { usuario } = useAuth();
  const entrar = usuario ? "/panel" : "/login";
  // Portada: alterna el video y la imagen en movimiento cada SEGUNDOS_PANTALLA.
  const [paso, setPaso] = useState(0);
  const pantalla = paso % PANTALLAS;
  const saliendo = paso > 0 ? (paso - 1) % PANTALLAS : -1;
  // La que entra viene desde la derecha y la anterior sale por la izquierda (al cargar, la primera no se desliza).
  const claseSlide = (i: number) =>
    `pf-hero-slide${i === pantalla ? (paso === 0 ? " activa inicio" : " activa") : i === saliendo ? " saliendo" : ""}`;
  useAparecerAlBajar();
  useTitulo();

  useEffect(() => {
    const id = window.setInterval(() => setPaso((p) => p + 1), SEGUNDOS_PANTALLA * 1000);
    return () => window.clearInterval(id);
  }, []);

  return (
    <>
      <main>
        <section className="pf-hero">
          <div className="pf-hero-slides">
            <div className={claseSlide(0)}>
              <video
                className="pf-hero-image"
                src="/images/Crear_video_de_pollo_picoteando_20261014142323.mp4"
                poster="/images/avismart-hero-broiler.webp"
                autoPlay
                muted
                loop
                playsInline
                preload="auto"
                aria-label="Pollo de engorde picoteando en un galpón avícola moderno"
              />
            </div>
            <div className={claseSlide(1)}>
              <img
                className="pf-hero-image pf-hero-ken"
                src="/images/gallinas-pastoreo.png"
                alt="Aves de corral en pastoreo junto a su galpón móvil"
              />
            </div>
            <div className={claseSlide(2)}>
              <img
                className="pf-hero-image pf-hero-ken inversa"
                src="/images/gallinas-galpon-luz.png"
                alt="Aves dentro de un galpón con cama de paja iluminado por la luz de la ventana"
              />
            </div>
          </div>
          <div className="pf-hero-shade" />
          <div className="pf-container pf-hero-grid">
            <div className="pf-hero-copy">
              <p className="pf-eyebrow light"><span/>Software para pollos de engorde</p>
              <h1><LetrasInteractivas texto="Tus galpones, bajo control." /></h1>
              <p className="pf-hero-lead">AviSmart reúne producción, sanidad y ambiente para que cada decisión se tome con información del día.</p>
              <div className="pf-actions">
                {/* DEMO oculto por ahora: <Link className="pf-button yellow large" to="/contacto">Solicitar una demostración</Link> */}
                <Link className="pf-button yellow large" to={entrar}>{usuario ? "Ir al panel" : "Iniciar sesión"}</Link>
                <a className="pf-button glass large" href="#funciones">Conocer el sistema</a>
              </div>
              <div className="pf-trust"><span>Sin registro público</span><span>Acceso por roles</span><span>Datos de cada campaña</span></div>
            </div>
          </div>
          <a className="pf-scroll" href="#solucion"><span/>Descubrir AviSmart</a>
        </section>

        <section className="pf-strip" aria-label="Resumen del sistema">
          <div className="pf-container">
            <div className="pf-reveal" style={retraso(0)}><strong>Un solo registro</strong><span>para todo el galpón</span></div>
            <div className="pf-reveal" style={retraso(100)}><strong>Indicadores diarios</strong><span>sin cálculos manuales</span></div>
            <div className="pf-reveal" style={retraso(200)}><strong>Sanidad trazable</strong><span>con validación veterinaria</span></div>
            <div className="pf-reveal" style={retraso(300)}><strong>Decisiones oportunas</strong><span>con alertas claras</span></div>
          </div>
        </section>

        <section className="pf-section pf-intro" id="solucion">
          <div className="pf-container pf-intro-grid">
            <EscenaPanel />
            <div className="pf-intro-copy pf-reveal" style={retraso(150)}>
              <p className="pf-eyebrow"><span/>Información que sí ayuda</p>
              <h2>Del cuaderno a una visión completa de la campaña.</h2>
              <p>Los datos del engorde suelen quedar separados entre hojas, mensajes y personas. AviSmart los organiza alrededor de tus galpones para que producción y sanidad trabajen con la misma información.</p>
              <ul className="pf-checks"><li>Historial diario sin registros duplicados.</li><li>Curvas Ross 308, Cobb 500, Hubbard y Arbor Acres para comparar el peso.</li><li>Alertas que conservan su seguimiento.</li><li>Cierre productivo y económico de la campaña.</li></ul>
              {/* DEMO oculto por ahora: <Link className="pf-text-link" to="/contacto">Conocer AviSmart con una demo <span>→</span></Link> */}
              <Link className="pf-text-link" to={entrar}>{usuario ? "Ir al panel" : "Iniciar sesión"} <span>→</span></Link>
            </div>
          </div>
        </section>

        <section className="pf-section pf-features" id="funciones">
          <div className="pf-container">
            <div className="pf-section-heading pf-reveal"><div><p className="pf-eyebrow"><span/>Lo esencial del engorde</p><h2>Una plataforma construida alrededor de tus galpones.</h2></div><p>Funciones concretas para registrar, interpretar y actuar, sin añadir complejidad innecesaria al trabajo diario.</p></div>
            <div className="pf-feature-grid">
              {FUNCIONES.map((item, index) => (
                <article key={item.slug} className="pf-reveal" style={retraso((index % 3) * 120)}>
                  <span className="pf-feature-number">0{index + 1}</span>
                  <div className="pf-feature-icon"><Icon name={item.icono}/></div>
                  <h3><Link className="pf-feature-enlace" to={`/funcionalidades/${item.slug}`}>{item.titulo}</Link></h3>
                  <p>{item.texto}</p>
                  <span className="pf-feature-mas" aria-hidden="true">Ver detalle <Icon name="right"/></span>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section className="pf-process" id="como">
          <div className="pf-container">
            <div className="pf-process-heading pf-reveal"><p className="pf-eyebrow light"><span/>De principio a fin</p><h2>La campaña avanza. La información también.</h2><p>Desde el ingreso de las aves hasta el cierre, cada etapa queda conectada con la siguiente.</p></div>
            <div className="pf-step-grid">{PASOS.map(([numero, titulo, texto], index) => <article key={numero} className="pf-reveal" style={retraso(index * 150)}><span>{numero}</span><div/><h3>{titulo}</h3><p>{texto}</p></article>)}</div>
          </div>
        </section>

        <section className="pf-section pf-roles">
          <div className="pf-container pf-roles-grid">
            <div className="pf-reveal"><p className="pf-eyebrow"><span/>Un equipo, una campaña</p><h2>Cada persona ve lo que necesita para trabajar.</h2><p>AviSmart protege las funciones por rol y mantiene a todos dentro del mismo flujo de información.</p></div>
            <div className="pf-role-list"><article className="pf-reveal" style={retraso(100)}><b>01</b><span><strong>Productor</strong><small>Supervisa los galpones y toma decisiones.</small></span></article><article className="pf-reveal" style={retraso(220)}><b>02</b><span><strong>Operario</strong><small>Registra el trabajo diario del galpón.</small></span></article><article className="pf-reveal" style={retraso(340)}><b>03</b><span><strong>Médico veterinario</strong><small>Valida sanidad, tratamientos y alertas.</small></span></article></div>
          </div>
        </section>

        <section className="pf-cta">
          <div className="pf-container pf-cta-inner"><div className="pf-reveal"><p className="pf-eyebrow light"><span/>Conversemos</p><h2>Tus galpones pueden trabajar mejor informados.</h2>{/* DEMO oculto por ahora: <p>Cuéntanos cómo trabaja tu granja avícola y te mostraremos AviSmart con un recorrido adaptado a tu operación.</p> */}<p>Ingresa con la cuenta que te entregó tu organización para revisar tus galpones.</p></div><div className="pf-cta-actions pf-reveal" style={retraso(150)}>{/* DEMO oculto por ahora: <Link className="pf-button yellow large" to="/contacto">Solicitar demostración</Link><Link className="pf-button glass large" to={entrar}>{usuario ? "Ir al panel" : "Ya tengo una cuenta"}</Link> */}<Link className="pf-button yellow large" to={entrar}>{usuario ? "Ir al panel" : "Iniciar sesión"}</Link></div></div>
        </section>
      </main>
    </>
  );
}
