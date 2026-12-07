import { Link } from "react-router-dom";
import { CabeceraPagina, Icon, Llamado, retraso, useAparecerAlBajar, useEntrar, useTitulo } from "../sitio/comun";
import { FUNCIONES, PASOS, TAMBIEN_INCLUYE } from "../sitio/contenido";

/** Pestaña «Funcionalidades»: las seis funciones (cada tarjeta abre su página) y lo que además trae el sistema. */
export default function Funcionalidades() {
  const entrar = useEntrar();
  useAparecerAlBajar();
  useTitulo("Funcionalidades");

  return (
    <main>
      <CabeceraPagina
        ruta={[{ to: "/", label: "Inicio" }, { label: "Funcionalidades" }]}
        imagen="/images/gallinas-pastoreo.png"
        eyebrow="Funcionalidades"
        titulo="Una plataforma construida alrededor de tus galpones."
      >
        <p>Funciones concretas para registrar, interpretar y actuar, sin añadir complejidad al trabajo diario. Elige una para ver cómo funciona.</p>
        <div className="pf-actions">
          <Link className="pf-button yellow large" to={entrar.to}>{entrar.texto}</Link>
          <a className="pf-button glass large" href="#lista">Ver las funcionalidades</a>
        </div>
      </CabeceraPagina>

      <section className="pf-section pf-features" id="lista">
        <div className="pf-container">
          <div className="pf-section-heading pf-reveal">
            <div><p className="pf-eyebrow"><span />Lo esencial del engorde</p><h2>Seis funciones, una sola campaña.</h2></div>
            <p>Cada tarjeta abre su propia página con lo que incluye, cómo funciona y quién participa.</p>
          </div>
          <div className="pf-feature-grid">
            {FUNCIONES.map((f, i) => (
              <article key={f.slug} className="pf-reveal" style={retraso((i % 3) * 120)}>
                <span className="pf-feature-number">0{i + 1}</span>
                <div className="pf-feature-icon"><Icon name={f.icono} /></div>
                <h3><Link className="pf-feature-enlace" to={`/funcionalidades/${f.slug}`}>{f.titulo}</Link></h3>
                <p>{f.texto}</p>
                <span className="pf-feature-mas" aria-hidden="true">Ver detalle <Icon name="right" /></span>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="pf-process">
        <div className="pf-container">
          <div className="pf-process-heading pf-reveal"><p className="pf-eyebrow light"><span />De principio a fin</p><h2>Las funciones se conectan solas.</h2><p>Lo que se registra en el galpón alimenta las alertas, la sanidad y el cierre, sin volver a escribir los datos.</p></div>
          <div className="pf-step-grid">{PASOS.map(([numero, titulo, texto], i) => <article key={numero} className="pf-reveal" style={retraso(i * 150)}><span>{numero}</span><div /><h3>{titulo}</h3><p>{texto}</p></article>)}</div>
        </div>
      </section>

      <section className="pf-section pf-extras">
        <div className="pf-container">
          <div className="pf-section-heading pf-reveal">
            <div><p className="pf-eyebrow"><span />Además</p><h2>También incluye.</h2></div>
            <p>Herramientas que acompañan a las seis funciones principales dentro del mismo sistema.</p>
          </div>
          <div className="pf-extras-grid">
            {TAMBIEN_INCLUYE.map((e, i) => (
              <article key={e.titulo} className="pf-reveal" style={retraso((i % 4) * 90)}>
                <div className="pf-feature-icon"><Icon name={e.icono} /></div>
                <h3>{e.titulo}</h3>
                <p>{e.texto}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <Llamado
        eyebrow="Siguiente paso"
        titulo="Conoce cómo AviSmart acompaña la puesta en marcha."
        texto="Configuración, capacitación y soporte para que el equipo use el sistema desde el primer lote."
        extra={{ to: "/servicios", texto: "Ver servicios" }}
      />
    </main>
  );
}
