import { Link, Navigate, useParams } from "react-router-dom";
import { CabeceraPagina, Franja, Icon, Llamado, retraso, useAparecerAlBajar, useEntrar, useTitulo } from "../sitio/comun";
import { FUNCIONES, buscarFuncion, type Funcion } from "../sitio/contenido";

/** Página de una funcionalidad (/funcionalidades/:slug). Si la dirección no existe, vuelve al listado. */
export default function FuncionDetalle() {
  const { slug } = useParams();
  const funcion = buscarFuncion(slug);
  if (!funcion) return <Navigate to="/funcionalidades" replace />;
  // La clave hace que al pasar a otra funcionalidad la página se monte de nuevo (animaciones desde cero).
  return <Detalle key={funcion.slug} funcion={funcion} />;
}

function Detalle({ funcion }: { funcion: Funcion }) {
  const entrar = useEntrar();
  const indice = FUNCIONES.indexOf(funcion);
  const anterior = FUNCIONES[indice - 1];
  const siguiente = FUNCIONES[indice + 1];
  const numero = String(indice + 1).padStart(2, "0");
  useAparecerAlBajar();
  useTitulo(funcion.titulo);

  return (
    <main>
      <CabeceraPagina
        ruta={[{ to: "/", label: "Inicio" }, { to: "/funcionalidades", label: "Funcionalidades" }, { label: funcion.titulo }]}
        imagen={funcion.imagen}
        icono={funcion.icono}
        numero={`${numero} / ${String(FUNCIONES.length).padStart(2, "0")}`}
        eyebrow="Funcionalidad"
        titulo={funcion.titulo}
      >
        <p>{funcion.lead}</p>
        <div className="pf-actions">
          <Link className="pf-button yellow large" to={entrar.to}>{entrar.texto}</Link>
          <a className="pf-button glass large" href="#incluye">Ver qué incluye</a>
        </div>
      </CabeceraPagina>

      <Franja items={funcion.destacados} etiqueta={`Lo principal de ${funcion.titulo}`} />

      <section className="pf-section pf-incluye" id="incluye">
        <div className="pf-container">
          <div className="pf-section-heading pf-reveal">
            <div><p className="pf-eyebrow"><span />{funcion.incluye.eyebrow}</p><h2>{funcion.incluye.titulo}</h2></div>
            <p>{funcion.incluye.texto}</p>
          </div>
          <div className="pf-incluye-grid">
            {funcion.incluye.items.map((item, i) => (
              <article key={item.titulo} className="pf-reveal" style={retraso((i % 3) * 120)}>
                <span><Icon name="check" /></span>
                <h3>{item.titulo}</h3>
                <p>{item.texto}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="pf-process">
        <div className="pf-container">
          <div className="pf-process-heading pf-reveal"><p className="pf-eyebrow light"><span />Cómo funciona</p><h2>Tres pasos, todos los días.</h2><p>{funcion.texto}</p></div>
          <div className="pf-step-grid">
            {funcion.pasos.map(([titulo, texto], i) => (
              <article key={titulo} className="pf-reveal" style={retraso(i * 150)}><span>0{i + 1}</span><div /><h3>{titulo}</h3><p>{texto}</p></article>
            ))}
          </div>
        </div>
      </section>

      <section className="pf-section pf-roles">
        <div className="pf-container pf-roles-grid">
          <div className="pf-reveal"><p className="pf-eyebrow"><span />Quién participa</p><h2>Cada rol hace su parte.</h2><p>{funcion.titulo} se reparte entre las personas de la granja según lo que le toca a cada una.</p></div>
          <div className="pf-role-list">
            {funcion.roles.map((r, i) => (
              <article key={r.rol} className="pf-reveal" style={retraso(100 + i * 120)}><b>0{i + 1}</b><span><strong>{r.rol}</strong><small>{r.texto}</small></span></article>
            ))}
          </div>
        </div>
      </section>

      <nav className="pf-recorrido" aria-label="Otras funcionalidades">
        <div className="pf-container pf-recorrido-grid">
          {anterior ? (
            <Link className="anterior pf-reveal" to={`/funcionalidades/${anterior.slug}`}>
              <span className="pf-recorrido-flecha"><Icon name="left" /></span>
              <div className="pf-feature-icon"><Icon name={anterior.icono} /></div>
              <span><small>Anterior</small><strong>{anterior.titulo}</strong></span>
            </Link>
          ) : <span />}
          <Link className="todas pf-reveal" style={retraso(100)} to="/funcionalidades">
            <Icon name="panel" /><span>Todas las funcionalidades</span>
          </Link>
          {siguiente ? (
            <Link className="siguiente pf-reveal" style={retraso(200)} to={`/funcionalidades/${siguiente.slug}`}>
              <span><small>Siguiente</small><strong>{siguiente.titulo}</strong></span>
              <div className="pf-feature-icon"><Icon name={siguiente.icono} /></div>
              <span className="pf-recorrido-flecha"><Icon name="right" /></span>
            </Link>
          ) : <span />}
        </div>
      </nav>

      <Llamado
        eyebrow="Conversemos"
        titulo="¿Quieres usar esto en tus galpones?"
        texto="Ingresa con la cuenta que te entregó tu organización o escríbenos para conocer AviSmart."
        extra={{ to: "/contacto", texto: "Hablar con nosotros" }}
      />
    </main>
  );
}
