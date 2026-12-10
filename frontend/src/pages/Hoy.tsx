import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, num, type Panel as DatosPanel } from "../api";
import { agruparPorDia, diaRelativo, fechaLarga, NOMBRE_CATEGORIA, type DatosHoy, type Tarea } from "../agenda";
import { useAuth } from "../auth";
import PrimerosPasos from "../components/PrimerosPasos";
import { Icon, PageHeader, Panel, Vacio, mensajeError } from "../components/ui";
import { useLote } from "../lote";

/** Primera pantalla del productor y del operario: qué hay que hacer hoy y qué viene en los próximos días. */
export default function Hoy() {
  const { usuario } = useAuth();
  const { loteId, elegir } = useLote();
  const navegar = useNavigate();
  const [datos, setDatos] = useState<DatosHoy | null>(null);
  const [panel, setPanel] = useState<DatosPanel | null>(null);
  const [error, setError] = useState("");
  // Sin lotes y con la guía a medias, la guía ya dice qué hacer: no hace falta otro aviso.
  const [guiaCompleta, setGuiaCompleta] = useState(true);
  const productor = usuario?.rol === "PRODUCTOR";

  useEffect(() => {
    const cargar = () => api<DatosHoy>("/hoy").then(setDatos).catch((err) => setError(mensajeError(err)));
    cargar();
    window.addEventListener("avismart:cambios", cargar);
    return () => window.removeEventListener("avismart:cambios", cargar);
  }, []);

  // El lote que se mira arriba: el elegido si está activo; si no, el primero activo.
  const lote = datos?.lotes.find((l) => l.id === loteId) ?? datos?.lotes[0] ?? null;

  useEffect(() => {
    if (!productor || !lote) return setPanel(null);
    api<DatosPanel>(`/lotes/${lote.id}/panel`).then(setPanel).catch(() => setPanel(null));
  }, [productor, lote?.id]);

  if (!datos) return <p className="muted">{error || "Cargando…"}</p>;

  const ir = (t: { lote_id: number | null; enlace: string }) => {
    if (t.lote_id) elegir(t.lote_id);
    navegar(t.enlace);
  };

  // Para el operario, el registro del día va primero y grande: es lo que hace todos los días.
  const registro = !productor ? datos.tareas.find((t) => t.id.startsWith("registro-")) : undefined;
  const resto = datos.tareas.filter((t) => t !== registro);
  const varios = datos.lotes.length > 1;

  return (
    <>
      <PageHeader
        eyebrow={lote ? (varios ? `${datos.lotes.length} lotes activos` : `${lote.granja} · ${lote.galpon} · ${lote.linea}`) : undefined}
        titulo={lote && !varios ? `Hoy · día ${lote.dia_vida}` : "Hoy"}
        descripcion={fechaLarga(datos.fecha).replace(/^./, (c) => c.toUpperCase())}
        acciones={lote && !varios && lote.dias_para_saca >= 0 && (
          <span className="hoy-saca">
            <Icon name="calendario" size={16} />
            {lote.dias_para_saca === 0 ? "Saca hoy" : `Saca en ${lote.dias_para_saca} día${lote.dias_para_saca === 1 ? "" : "s"}`}
          </span>
        )}
      />

      {productor && <PrimerosPasos siempre={datos.lotes.length === 0} onEstado={setGuiaCompleta} />}

      {datos.lotes.length === 0 && (!productor || guiaCompleta) && (
        <Panel>
          <Vacio
            icono="lotes"
            titulo="No hay lotes activos"
            texto={productor ? "Abre un lote para empezar a recibir las tareas del día." : "Cuando el productor abra un lote, tus tareas aparecerán aquí."}
            accion={productor && <Link className="btn" to="/lotes">Abrir lote</Link>}
          />
        </Panel>
      )}

      {productor && panel && (
        <div className="kpis">
          <article className="kpi">
            <span className="kpi-icono"><Icon name="ave" /></span>
            <div><span>Aves vivas</span><strong>{num(panel.aves_vivas)}</strong><em>de {num(panel.lote.poblacion_inicial)} alojadas</em></div>
          </article>
          <article className={panel.mortalidad_acumulada > 4 ? "kpi riesgo" : "kpi"}>
            <span className="kpi-icono"><Icon name="aviso" /></span>
            <div><span>Mortalidad</span><strong>{num(panel.mortalidad_acumulada, 2)} %</strong><em>acumulada desde el ingreso</em></div>
          </article>
          <article className="kpi">
            <span className="kpi-icono"><Icon name="peso" /></span>
            <div><span>Último peso</span><strong>{num(panel.peso_actual_g)} g</strong><em>esperado {num(panel.peso_esperado_g)} g</em></div>
          </article>
          <article className="kpi acento">
            <span className="kpi-icono"><Icon name="grafico" /></span>
            <div><span>Conversión ajustada</span><strong>{panel.fcr_ajustado != null ? num(panel.fcr_ajustado, 2) : "—"}</strong><em>kg de alimento por kg de pollo</em></div>
          </article>
        </div>
      )}

      {registro && (
        <section className="hoy-primero">
          <span className="hoy-primero-etiqueta">Primero</span>
          <h2>{registro.titulo}</h2>
          <p>{registro.detalle}</p>
          <button type="button" className="btn grande" onClick={() => ir(registro)}>{registro.accion}</button>
        </section>
      )}

      {datos.lotes.length > 0 && (
        <div className="hoy-columnas">
          <Panel
            titulo={registro ? "También hoy" : "Para hoy"}
            descripcion={resto.length ? "Cada pendiente lleva a la pantalla donde se resuelve." : undefined}
          >
            {resto.length === 0 ? (
              <p className="muted bandeja-al-dia"><Icon name="check" size={16} /> Al día: no hay nada pendiente.</p>
            ) : (
              <ul className="hoy-tareas">
                {resto.map((t) => <FilaTarea key={t.id} tarea={t} onIr={() => ir(t)} />)}
              </ul>
            )}
          </Panel>

          <Panel titulo="Próximos días" acciones={<Link className="btn small secondary" to="/calendario">Ver calendario</Link>}>
            {datos.proximos.length === 0 ? (
              <p className="muted">Nada programado en los próximos 7 días.</p>
            ) : (
              <ul className="hoy-proximos">
                {agruparPorDia(datos.proximos).map(([dia, eventos]) => (
                  <li key={dia}>
                    <b>{diaRelativo(dia, datos.fecha)}</b>
                    <div>
                      {eventos.map((e) => (
                        <button type="button" key={e.id} className={`evento ${e.categoria.toLowerCase()}`} onClick={() => ir(e)} title={e.detalle}>
                          <small>{NOMBRE_CATEGORIA[e.categoria]}</small> {e.titulo}
                        </button>
                      ))}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
      )}
    </>
  );
}

function FilaTarea({ tarea, onIr }: { tarea: Tarea; onIr: () => void }) {
  return (
    <li className={`hoy-tarea ${tarea.prioridad.toLowerCase()}`}>
      <span className="hoy-punto" aria-hidden="true" />
      <div>
        <b>{tarea.titulo}</b>
        <span>{tarea.detalle}</span>
      </div>
      <button type="button" className="btn small secondary" onClick={onIr}>{tarea.accion}</button>
    </li>
  );
}
