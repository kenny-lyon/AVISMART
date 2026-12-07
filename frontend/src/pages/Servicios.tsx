import { Link } from "react-router-dom";
import { CabeceraPagina, retraso, useAparecerAlBajar, useEntrar, useTitulo } from "../sitio/comun";

const SERVICIOS = [
  // DEMO oculto por ahora:
  // { n: "01", titulo: "Demostración personalizada", texto: "Recorremos AviSmart con ejemplos cercanos al tamaño, tipo de operación y necesidades de tu granja avícola." },
  { n: "01", titulo: "Configuración inicial", texto: "Preparamos la información básica de la granja avícola, los galpones y los parámetros necesarios para comenzar." },
  { n: "02", titulo: "Capacitación del personal", texto: "Explicamos a cada integrante cómo utilizar las funciones correspondientes a su trabajo cotidiano." },
  { n: "03", titulo: "Puesta en marcha del primer galpón", texto: "Acompañamos la apertura de la primera campaña y verificamos que el registro diario quede correctamente establecido." },
  { n: "04", titulo: "Soporte técnico", texto: "Atendemos dudas, problemas de acceso y consultas sobre la operación general de la plataforma." },
  { n: "05", titulo: "Alertas y Telegram", texto: "Ayudamos a configurar los umbrales y el canal de Telegram para que los avisos lleguen al responsable indicado." },
  { n: "06", titulo: "Acompañamiento de adopción", texto: "Revisamos el uso inicial del sistema y ayudamos al equipo a incorporar AviSmart en su rutina de trabajo." },
];

/** Pestaña «Servicios». El encabezado y el pie son comunes al sitio público (sitio/SitioPublico.tsx). */
export default function Servicios() {
  const entrar = useEntrar();
  useAparecerAlBajar();
  useTitulo("Servicios");

  return (
    <main className="services-page">
      <CabeceraPagina
        ruta={[{ to: "/", label: "Inicio" }, { label: "Servicios" }]}
        imagen="/images/avismart-hero-broiler.webp"
        eyebrow="Servicios AviSmart"
        titulo="No entregamos solo un sistema. Te ayudamos a ponerlo en marcha."
      >
        {/* DEMO oculto por ahora: "Desde la primera demostración hasta la adopción…" */}
        <p>Desde la configuración inicial hasta la adopción por el equipo, acompañamos la incorporación de AviSmart en la operación de la granja avícola.</p>
        <Link className="pf-button yellow large" to="/contacto">Hablar con nosotros</Link>
      </CabeceraPagina>

      <section className="services-intro">
        <div className="pf-container services-intro-grid pf-reveal">
          <p className="pf-eyebrow"><span/>Acompañamiento real</p>
          <h2>La tecnología funciona mejor cuando el equipo sabe cómo aprovecharla.</h2>
          <p>AviSmart se adapta al trabajo de una granja avícola de engorde. Por eso combinamos la plataforma con configuración, capacitación y seguimiento durante los primeros pasos.</p>
        </div>
      </section>

      <section className="services-list-section">
        <div className="pf-container services-grid">
          {SERVICIOS.map((servicio) => (
            <article key={servicio.n} className={servicio.n === "01" ? "featured pf-reveal" : "pf-reveal"} style={retraso(Number(servicio.n) * 60)}>
              <span>{servicio.n}</span><div><h2>{servicio.titulo}</h2><p>{servicio.texto}</p></div>
              <Link to="/contacto" aria-label={`Consultar sobre ${servicio.titulo}`}>→</Link>
            </article>
          ))}
        </div>
      </section>

      <section className="services-process">
        <div className="pf-container">
          <div className="services-process-heading pf-reveal"><p className="pf-eyebrow"><span/>Así trabajamos</p><h2>Un inicio ordenado, sin dejar al equipo solo.</h2></div>
          <div className="services-process-grid"><article className="pf-reveal"><b>1</b><h3>Conocemos tu operación</h3><p>Revisamos cómo registran actualmente sus galpones y qué dificultades necesitan resolver.</p></article><article className="pf-reveal" style={retraso(150)}><b>2</b><h3>Configuramos contigo</h3><p>Preparamos AviSmart y realizamos el recorrido inicial con las personas responsables.</p></article><article className="pf-reveal" style={retraso(300)}><b>3</b><h3>Acompañamos el arranque</h3><p>Resolvemos dudas durante el primer uso y ajustamos el flujo cuando sea necesario.</p></article></div>
        </div>
      </section>

      <section className="services-cta"><div className="pf-container pf-reveal"><div><p className="pf-eyebrow light"><span/>Siguiente paso</p><h2>Conversemos sobre tu granja avícola.</h2>{/* DEMO oculto por ahora: <p>Solicita una demostración y cuéntanos cómo manejas actualmente tu producción.</p> */}<p>Si ya trabajas con AviSmart, ingresa con tu cuenta.</p></div>{/* DEMO oculto por ahora: <Link className="pf-button yellow large" to="/contacto">Solicitar demostración</Link> */}<Link className="pf-button yellow large" to={entrar.to}>{entrar.texto}</Link></div></section>
    </main>
  );
}
