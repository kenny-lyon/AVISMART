import { Link } from "react-router-dom";
import { CabeceraPagina, EscenaPanel, Franja, Icon, Llamado, retraso, useAparecerAlBajar, useEntrar, useTitulo } from "../sitio/comun";
import { PASOS, PROBLEMAS } from "../sitio/contenido";

/** Pestaña «Qué resuelve»: el problema del registro en papel y cómo lo ordena AviSmart. */
export default function QueResuelve() {
  const entrar = useEntrar();
  useAparecerAlBajar();
  useTitulo("Qué resuelve");

  return (
    <main>
      <CabeceraPagina
        ruta={[{ to: "/", label: "Inicio" }, { label: "Qué resuelve" }]}
        imagen="/images/gallinas-galpon-luz.png"
        eyebrow="Qué resuelve"
        titulo="Del cuaderno a una visión completa de la campaña."
      >
        <p>Los datos del engorde suelen quedar separados entre hojas, mensajes y personas. AviSmart los organiza alrededor de tus galpones para que producción y sanidad trabajen con la misma información.</p>
        <div className="pf-actions">
          <Link className="pf-button yellow large" to={entrar.to}>{entrar.texto}</Link>
          <a className="pf-button glass large" href="#problemas">Ver qué cambia</a>
        </div>
      </CabeceraPagina>

      <Franja
        etiqueta="Resumen del sistema"
        items={[
          ["Un solo registro", "para todo el galpón"],
          ["Indicadores diarios", "sin cálculos manuales"],
          ["Sanidad trazable", "con validación veterinaria"],
          ["Decisiones oportunas", "con alertas claras"],
        ]}
      />

      <section className="pf-section pf-intro">
        <div className="pf-container pf-intro-grid">
          <EscenaPanel />
          <div className="pf-intro-copy pf-reveal" style={retraso(150)}>
            <p className="pf-eyebrow"><span />Información que sí ayuda</p>
            <h2>Todo el galpón en una sola pantalla.</h2>
            <p>El panel del lote reúne lo que antes había que buscar en varios lugares: cuántas aves quedan, cómo va el peso, qué pasa con el clima y qué falta en sanidad.</p>
            <ul className="pf-checks"><li>Historial diario sin registros duplicados.</li><li>Curvas Ross 308, Cobb 500, Hubbard y Arbor Acres para comparar el peso.</li><li>Alertas que conservan su seguimiento.</li><li>Cierre productivo y económico de la campaña.</li></ul>
            <Link className="pf-text-link" to="/funcionalidades">Ver las funcionalidades <span>→</span></Link>
          </div>
        </div>
      </section>

      <section className="pf-section pf-problemas" id="problemas">
        <div className="pf-container">
          <div className="pf-section-heading pf-reveal">
            <div><p className="pf-eyebrow"><span />Antes y después</p><h2>Lo que cambia en el día a día.</h2></div>
            <p>Seis problemas comunes en las granjas de engorde y cómo los resuelve AviSmart. Cada uno lleva a la función que lo atiende.</p>
          </div>
          <div className="pf-problemas-lista">
            {PROBLEMAS.map((p, i) => (
              <article key={p.problema} className="pf-problema pf-reveal" style={retraso((i % 3) * 100)}>
                <div className="pf-feature-icon"><Icon name={p.icono} /></div>
                <div className="antes"><small>Antes</small><p>{p.problema}</p></div>
                <span className="pf-problema-flecha"><Icon name="right" /></span>
                <div className="despues"><small>Con AviSmart</small><p>{p.solucion}</p></div>
                <Link to={`/funcionalidades/${p.slug}`} aria-label={`${p.solucion} Ver la funcionalidad`}>Ver cómo <Icon name="right" /></Link>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="pf-process">
        <div className="pf-container">
          <div className="pf-process-heading pf-reveal"><p className="pf-eyebrow light"><span />De principio a fin</p><h2>La campaña avanza. La información también.</h2><p>Desde el ingreso de las aves hasta el cierre, cada etapa queda conectada con la siguiente.</p></div>
          <div className="pf-step-grid">{PASOS.map(([numero, titulo, texto], i) => <article key={numero} className="pf-reveal" style={retraso(i * 150)}><span>{numero}</span><div /><h3>{titulo}</h3><p>{texto}</p></article>)}</div>
        </div>
      </section>

      <section className="pf-section pf-roles">
        <div className="pf-container pf-roles-grid">
          <div className="pf-reveal"><p className="pf-eyebrow"><span />Un equipo, una campaña</p><h2>Cada persona ve lo que necesita para trabajar.</h2><p>AviSmart protege las funciones por rol y mantiene a todos dentro del mismo flujo de información.</p><Link className="pf-text-link" to="/funcionalidades/trabajo-por-roles">Ver el trabajo por roles <span>→</span></Link></div>
          <div className="pf-role-list"><article className="pf-reveal" style={retraso(100)}><b>01</b><span><strong>Productor</strong><small>Supervisa los galpones y toma decisiones.</small></span></article><article className="pf-reveal" style={retraso(220)}><b>02</b><span><strong>Operario</strong><small>Registra el trabajo diario del galpón.</small></span></article><article className="pf-reveal" style={retraso(340)}><b>03</b><span><strong>Médico veterinario</strong><small>Valida sanidad, tratamientos y alertas.</small></span></article></div>
        </div>
      </section>

      <Llamado
        eyebrow="Conversemos"
        titulo="Tus galpones pueden trabajar mejor informados."
        texto="Ingresa con la cuenta que te entregó tu organización para revisar tus galpones."
        extra={{ to: "/funcionalidades", texto: "Ver funcionalidades" }}
      />
    </main>
  );
}
