import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, fecha, hoyLocal, num, type PorCausa } from "../api";
import { useAuth } from "../auth";
import BajasPorCausa from "../components/BajasPorCausa";
import { Campo, DrawerForm, PageHeader, Panel, Seccion, Tabs, Vacio, mensajeError, useToast } from "../components/ui";
import { ListaEvidencia, ZonaEvidencia, type Adjunto } from "../components/Evidencias";
import { useLote } from "../lote";

type Revision = {
  dictamen: "NORMAL" | "VISITA" | "BROTE";
  dictamen_nombre: string;
  causa: string;
  observaciones: string;
  fecha_visita: string | null;
  veterinario: string | null;
  creada_en: string;
  evidencias: Adjunto[];
  metodo: "FOTOS" | "LABORATORIO" | "VISITA";
  metodo_nombre: string;
  estado_causa: "PROBABLE" | "CONFIRMADA";
  causa_confirmada: string | null;
  confirmacion: string;
  confirmada_en: string | null;
  confirmada_por: string | null;
  muestra: { id: number; prueba: string; estado: "ENVIADA" | "RESULTADO"; resultado: string | null; fecha_resultado: string | null; interpretacion: string } | null;
  visita: { id: number; fecha: string; estado: "PROGRAMADA" | "REALIZADA" } | null;
  lista_para_confirmar: boolean;
};
type Envio = { usuario: string | null; enviado_en: string; signos: string[]; observacion: string };
type DiaBajas = {
  registro_id: number;
  fecha: string;
  dia: number;
  mortalidad: number;
  porcentaje: number;
  prioridad: boolean;
  por_revisar: boolean;
  umbral_aves: number;
  fotos: Adjunto[];
  envio: Envio | null;
  revision: Revision | null;
};
type Bajas = {
  umbral_pct: number; activo: boolean; pendientes: number; normales_sin_revisar: number; por_confirmar: number;
  dias: DiaBajas[]; por_causa: PorCausa;
};
type Catalogo = {
  dictamenes: Record<string, string>; causas: string[]; dias_visita: number; signos: string[]; metodos: Record<string, string>;
  laboratorio: { tipos: Record<string, string>; pruebas: Record<string, string[]> };
};

const AYUDA_DICTAMEN: Record<string, string> = {
  NORMAL: "Bajas esperables para la edad. Se registra la causa y no se avisa a nadie.",
  VISITA: "Hace falta ver el galpón. Al productor le llega la fecha de tu visita; con tu informe confirmas la causa.",
  BROTE: "Riesgo sanitario. Llega una alerta urgente al productor y al personal, y puedes indicar el tratamiento enseguida.",
};
const AYUDA_METODO: Record<string, string> = {
  FOTOS: "Las fotos y lo que reportó el personal bastan: la causa queda confirmada ahora.",
  LABORATORIO: "Se envían muestras. La causa queda probable hasta que anotes el resultado y la confirmes.",
};
const VACIO = { dictamen: "NORMAL", causa: "", observaciones: "", fechaVisita: "", metodo: "FOTOS", tipo: "", prueba: "", laboratorio: "", muestras: "5" };

function sumarDias(dias: number) {
  const f = new Date();
  f.setDate(f.getDate() + dias);
  return `${f.getFullYear()}-${String(f.getMonth() + 1).padStart(2, "0")}-${String(f.getDate()).padStart(2, "0")}`;
}

const hora = (iso: string) => `${fecha(iso)} ${iso.slice(11, 16)}`;

export default function Bajas() {
  const { usuario } = useAuth();
  const { loteId } = useLote();
  const avisar = useToast();
  const navigate = useNavigate();
  const [datos, setDatos] = useState<Bajas | null>(null);
  const [catalogo, setCatalogo] = useState<Catalogo | null>(null);
  const [filtro, setFiltro] = useState(({ confirmar: "CONFIRMAR", todos: "TODOS" } as Record<string, string>)[new URLSearchParams(window.location.search).get("ver") ?? ""] ?? "PENDIENTES");
  const [evaluando, setEvaluando] = useState<DiaBajas | null>(null);
  const [form, setForm] = useState(VACIO);
  const [evidencias, setEvidencias] = useState<Adjunto[]>([]);
  const [enviando, setEnviando] = useState<DiaBajas | null>(null);
  const [envio, setEnvio] = useState({ signos: [] as string[], observacion: "" });
  const [fotosEnvio, setFotosEnvio] = useState<Adjunto[]>([]);
  const [confirmando, setConfirmando] = useState<DiaBajas | null>(null);
  const [confirmacion, setConfirmacion] = useState({ causa: "", detalle: "" });
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState("");
  const esVet = usuario?.rol === "VETERINARIO";
  const esPersonal = usuario?.rol === "PRODUCTOR" || usuario?.rol === "OPERARIO";

  async function cargar() {
    if (!loteId) return;
    setDatos(await api<Bajas>(`/lotes/${loteId}/bajas`));
  }

  useEffect(() => {
    cargar().catch((err) => avisar(mensajeError(err), "riesgo"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loteId]);

  useEffect(() => {
    api<Catalogo>("/catalogo/causas-bajas").then(setCatalogo).catch(() => undefined);
  }, []);

  function abrir(dia: DiaBajas) {
    setError("");
    setForm(VACIO);
    setEvidencias([]);
    setEvaluando(dia);
  }

  function abrirEnvio(dia: DiaBajas) {
    setError("");
    setEnvio({ signos: [], observacion: "" });
    setFotosEnvio([]);
    setEnviando(dia);
  }

  function abrirConfirmacion(dia: DiaBajas) {
    setError("");
    setConfirmacion({ causa: dia.revision?.causa ?? "", detalle: "" });
    setConfirmando(dia);
  }

  async function guardar() {
    if (!evaluando) return;
    setError("");
    setGuardando(true);
    const conLaboratorio = form.dictamen !== "VISITA" && form.metodo === "LABORATORIO";
    try {
      await api(`/registros/${evaluando.registro_id}/revision`, {
        method: "POST",
        body: JSON.stringify({
          dictamen: form.dictamen,
          causa: form.causa,
          observaciones: form.observaciones,
          fecha_visita: form.dictamen === "VISITA" ? form.fechaVisita : null,
          metodo: form.dictamen === "VISITA" ? "VISITA" : form.metodo,
          muestra: conLaboratorio ? { tipo: form.tipo, prueba: form.prueba, laboratorio: form.laboratorio, muestras: Number(form.muestras) } : null,
          adjuntos: evidencias.map((a) => a.id),
        }),
      });
      const dia = evaluando;
      setEvaluando(null);
      await cargar();
      if (form.dictamen === "BROTE") {
        avisar("Dictamen guardado. Se avisó al productor y al personal. Indica ahora el tratamiento.", "riesgo");
        const diagnostico = `Bajas del ${fecha(dia.fecha)} (${dia.mortalidad} aves): ${form.causa}. ${form.observaciones}`.slice(0, 300);
        navigate(`/sanidad?indicar=1&diagnostico=${encodeURIComponent(diagnostico)}`);
      } else if (form.dictamen === "VISITA") {
        avisar("Dictamen guardado. Se avisó al productor de tu visita; con tu informe confirmarás la causa.");
      } else {
        avisar(conLaboratorio ? "Dictamen guardado. La muestra quedó en Laboratorio; al anotar el resultado confirmarás la causa." : "Dictamen guardado.");
      }
    } catch (err) {
      setError(mensajeError(err, "No se guardó el dictamen"));
    } finally {
      setGuardando(false);
    }
  }

  async function guardarEnvio() {
    if (!enviando) return;
    setError("");
    setGuardando(true);
    try {
      setDatos(await api<Bajas>(`/registros/${enviando.registro_id}/envio-bajas`, {
        method: "POST",
        body: JSON.stringify({ ...envio, adjuntos: fotosEnvio.map((a) => a.id) }),
      }));
      setEnviando(null);
      avisar("Bajas enviadas al veterinario. Le llegó el aviso.");
    } catch (err) {
      setError(mensajeError(err, "No se enviaron"));
    } finally {
      setGuardando(false);
    }
  }

  async function guardarConfirmacion() {
    if (!confirmando) return;
    setError("");
    setGuardando(true);
    try {
      setDatos(await api<Bajas>(`/registros/${confirmando.registro_id}/revision/confirmar`, { method: "POST", body: JSON.stringify(confirmacion) }));
      setConfirmando(null);
      avisar("Causa confirmada. Se avisó al productor.");
    } catch (err) {
      setError(mensajeError(err, "No se confirmó"));
    } finally {
      setGuardando(false);
    }
  }

  async function darPorNormales() {
    if (!loteId || !datos) return;
    if (!window.confirm(`Se registrará «Mortalidad normal» en los ${datos.normales_sin_revisar} día(s) sin dictamen que no superan el umbral (${num(datos.umbral_pct, 2)} % de las aves vivas) ni envió el personal. ¿Continuar?`)) return;
    try {
      const r = await api<{ revisados: number }>(`/lotes/${loteId}/bajas/normales`, { method: "POST" });
      await cargar();
      avisar(`${r.revisados} día(s) quedaron revisados como mortalidad normal.`);
    } catch (err) {
      avisar(mensajeError(err), "riesgo");
    }
  }

  if (!datos) return <p className="muted">Cargando…</p>;
  // Por revisar: los días sobre el umbral y los que envió el personal. Los demás sin dictamen se ven en Todos.
  const visibles = datos.dias.filter((d) =>
    filtro === "PENDIENTES" ? d.por_revisar
      : filtro === "CONFIRMAR" ? d.revision?.estado_causa === "PROBABLE"
        : filtro === "REVISADOS" ? !!d.revision : true);
  const revisados = datos.dias.filter((d) => d.revision).length;
  const puedeEvaluar = esVet && datos.activo;
  const pruebas = form.tipo ? catalogo?.laboratorio.pruebas[form.tipo] ?? [] : [];

  return (
    <>
      <PageHeader
        titulo="Revisión de bajas"
        descripcion={
          esVet
            ? `Te llegan los días que superan el umbral (${num(datos.umbral_pct, 2)} % de las aves vivas) y los que envía el personal. Deja la causa probable y confírmala por las fotos, con laboratorio o con una visita.`
            : "Envía al veterinario las bajas del día con lo que viste en las aves. Él determina la causa con las fotos, pruebas de laboratorio o una visita."
        }
      />
      {datos.normales_sin_revisar > 0 && datos.activo && (
        <div className="aviso info pendientes-fila" style={{ marginBottom: 16 }}>
          <span>
            <b>{datos.normales_sin_revisar} día(s) con bajas bajo el umbral</b> sin dictamen.
            {esVet ? " Revísalos en Todos si quieres, o dalos por normales de una vez." : " Si notaste algo raro en las aves, envíalos al veterinario desde Todos."}
          </span>
          {esVet && <button className="btn small" type="button" onClick={darPorNormales}>Dar por normales</button>}
        </div>
      )}
      <Panel sinPadding>
        <div className="panel-body" style={{ paddingBottom: 0 }}>
          <Tabs
            valor={filtro}
            onCambio={setFiltro}
            items={[
              { id: "PENDIENTES", label: "Por revisar", cantidad: datos.pendientes },
              { id: "CONFIRMAR", label: "Causa por confirmar", cantidad: datos.por_confirmar },
              { id: "REVISADOS", label: "Revisados", cantidad: revisados },
              { id: "TODOS", label: "Todos", cantidad: datos.dias.length },
            ]}
          />
        </div>
        <div className="panel-body bajas-lista">
          {visibles.length === 0 ? (
            <Vacio
              icono="ave"
              titulo={filtro === "PENDIENTES" ? "No hay bajas por revisar" : filtro === "CONFIRMAR" ? "No hay causas esperando pruebas" : "No hay días en esta lista"}
              texto={filtro === "PENDIENTES" ? `Aparecen aquí los días que superan el ${num(datos.umbral_pct, 2)} % de las aves vivas y los que envía el personal.` : undefined}
            />
          ) : (
            visibles.map((d) => {
              const r = d.revision;
              return (
                <article key={d.registro_id} className={`baja-dia${d.por_revisar ? " prioridad" : ""}`}>
                  <header>
                    <div>
                      <h3>{fecha(d.fecha)} · día {d.dia}</h3>
                      <p>
                        <b>{num(d.mortalidad)} {d.mortalidad === 1 ? "baja" : "bajas"}</b> · {num(d.porcentaje, 2)} % de las aves
                        {d.prioridad && <span className="chip-riesgo">Supera el umbral ({d.umbral_aves} aves)</span>}
                      </p>
                    </div>
                    <div className="baja-acciones">
                      {r ? (
                        <span className={`dictamen ${r.dictamen.toLowerCase()}`}>{r.dictamen_nombre}</span>
                      ) : puedeEvaluar ? (
                        <button className="btn primario small" type="button" onClick={() => abrir(d)}>Evaluar</button>
                      ) : esPersonal && datos.activo && !d.envio ? (
                        <button className="btn primario small" type="button" onClick={() => abrirEnvio(d)}>Enviar al veterinario</button>
                      ) : (
                        <span className="dictamen pendiente">{d.por_revisar ? "Por revisar" : "Sin dictamen"}</span>
                      )}
                      {esVet && r?.lista_para_confirmar && (
                        <button className="btn primario small" type="button" onClick={() => abrirConfirmacion(d)}>Confirmar causa</button>
                      )}
                    </div>
                  </header>
                  {d.envio && (
                    <div className="baja-envio">
                      <p><b>Enviado al veterinario</b> por {d.envio.usuario ?? "el personal"} · {hora(d.envio.enviado_en)}</p>
                      {d.envio.signos.length > 0 && <ul className="signos">{d.envio.signos.map((s) => <li key={s}>{s}</li>)}</ul>}
                      {d.envio.observacion && <p>{d.envio.observacion}</p>}
                    </div>
                  )}
                  {d.fotos.length > 0 ? (
                    <ListaEvidencia seccion="BAJAS" archivos={d.fotos} />
                  ) : (
                    <p className="muted baja-sin-fotos">El personal no adjuntó fotos de las bajas de este día.</p>
                  )}
                  {r && (
                    <div className="baja-revision">
                      {r.estado_causa === "CONFIRMADA" ? (
                        <p>
                          <b>Causa confirmada:</b> {r.causa_confirmada}
                          <span className="causa-estado confirmada">{r.metodo === "FOTOS" ? "por las fotos y el reporte" : r.metodo === "LABORATORIO" ? "por laboratorio" : "en la visita"}</span>
                        </p>
                      ) : (
                        <p><b>Causa probable:</b> {r.causa}<span className="causa-estado probable">{r.metodo_nombre.toLowerCase()}</span></p>
                      )}
                      {r.estado_causa === "CONFIRMADA" && r.causa_confirmada !== r.causa && <p className="muted">Causa probable al evaluar: {r.causa}</p>}
                      {r.muestra && (
                        <p>
                          <b>Laboratorio:</b> {r.muestra.prueba} ·{" "}
                          {r.muestra.estado === "RESULTADO"
                            ? <>resultado {r.muestra.resultado?.toLowerCase() ?? "anotado"} ({fecha(r.muestra.fecha_resultado!)})</>
                            : <>esperando resultado · <Link to="/laboratorio">anotarlo en Laboratorio</Link></>}
                        </p>
                      )}
                      {r.visita && (
                        <p>
                          <b>Visita al galpón:</b> {fecha(r.visita.fecha)} ·{" "}
                          {r.visita.estado === "REALIZADA" ? "informe registrado" : <>pendiente · <Link to="/visitas">ver visitas</Link></>}
                        </p>
                      )}
                      {!r.visita && r.fecha_visita && <p><b>Visita al galpón:</b> {fecha(r.fecha_visita)}</p>}
                      {r.confirmacion && <p><b>Lo que mostraron las pruebas:</b> {r.confirmacion}</p>}
                      {r.observaciones && <p><b>Indicaciones:</b> {r.observaciones}</p>}
                      {r.evidencias.length > 0 && <ListaEvidencia seccion="REVISION" archivos={r.evidencias} />}
                      <small className="muted">
                        {r.veterinario ?? "Médico veterinario"} · {hora(r.creada_en)}
                        {r.confirmada_en && r.metodo !== "FOTOS" && <> · confirmada {hora(r.confirmada_en)}</>}
                        {r.dictamen === "BROTE" && <> · <Link to="/sanidad">Ver tratamientos</Link></>}
                      </small>
                    </div>
                  )}
                </article>
              );
            })
          )}
        </div>
      </Panel>

      <BajasPorCausa datos={datos.por_causa} />

      <DrawerForm
        abierto={enviando !== null}
        titulo={enviando ? `Enviar las bajas del ${fecha(enviando.fecha)}` : "Enviar bajas"}
        descripcion={enviando ? `Día ${enviando.dia} · ${num(enviando.mortalidad)} bajas. Cuéntale al veterinario qué viste en las aves.` : undefined}
        onCerrar={() => setEnviando(null)}
        onGuardar={guardarEnvio}
        guardando={guardando}
        textoGuardar="Enviar al veterinario"
        error={error}
        ancho="amplio"
      >
        <Seccion titulo="¿Qué viste en las aves?">
          <div className="opciones-check">
            {catalogo?.signos.map((s) => {
              const marcado = envio.signos.includes(s);
              return (
                <label key={s} className={`opcion-check${marcado ? " marcada" : ""}`}>
                  <input type="checkbox" checked={marcado}
                    onChange={() => setEnvio({ ...envio, signos: marcado ? envio.signos.filter((x) => x !== s) : [...envio.signos, s] })} />
                  <span>{s}</span>
                </label>
              );
            })}
          </div>
          <Campo label="Nota para el veterinario" ancho ayuda="Dónde estaban, desde cuándo, si comen y toman agua… Si no marcaste nada arriba, descríbelo aquí.">
            <textarea rows={3} maxLength={1000} value={envio.observacion} onChange={(e) => setEnvio({ ...envio, observacion: e.target.value })} />
          </Campo>
        </Seccion>
        <Seccion titulo="Fotos de las bajas">
          {enviando && enviando.fotos.length > 0 && <ListaEvidencia seccion="BAJAS" archivos={enviando.fotos} />}
          <ZonaEvidencia
            seccion="BAJAS"
            ayuda="Fotos de las aves muertas o enfermas: ayudan al veterinario a orientar la causa."
            archivos={fotosEnvio}
            ruta="/adjuntos/temporales"
            onCambio={setFotosEnvio}
          />
        </Seccion>
      </DrawerForm>

      <DrawerForm
        abierto={evaluando !== null}
        titulo={evaluando ? `Evaluar bajas del ${fecha(evaluando.fecha)}` : "Evaluar bajas"}
        descripcion={evaluando ? `Día ${evaluando.dia} · ${num(evaluando.mortalidad)} bajas (${num(evaluando.porcentaje, 2)} % de las aves).` : undefined}
        onCerrar={() => setEvaluando(null)}
        onGuardar={guardar}
        guardando={guardando}
        textoGuardar="Guardar dictamen"
        error={error}
        ancho="amplio"
      >
        {evaluando?.envio && (
          <Seccion titulo="Lo que reportó el personal">
            <div className="baja-envio">
              {evaluando.envio.signos.length > 0 && <ul className="signos">{evaluando.envio.signos.map((s) => <li key={s}>{s}</li>)}</ul>}
              {evaluando.envio.observacion && <p>{evaluando.envio.observacion}</p>}
            </div>
          </Seccion>
        )}
        {evaluando && evaluando.fotos.length > 0 && (
          <Seccion titulo="Fotos del personal">
            <ListaEvidencia seccion="BAJAS" archivos={evaluando.fotos} />
          </Seccion>
        )}
        <Seccion titulo="Dictamen">
          <div className="dictamen-opciones" role="radiogroup">
            {Object.entries(catalogo?.dictamenes ?? {}).map(([id, nombre]) => (
              <label key={id} className={`dictamen-opcion ${id.toLowerCase()}${form.dictamen === id ? " elegida" : ""}`}>
                <input type="radio" name="dictamen" value={id} checked={form.dictamen === id} onChange={() => setForm({ ...form, dictamen: id })} />
                <b>{nombre}</b>
                <small>{AYUDA_DICTAMEN[id]}</small>
              </label>
            ))}
          </div>
          <Campo label="Causa probable">
            <select value={form.causa} onChange={(e) => setForm({ ...form, causa: e.target.value })} required>
              <option value="" disabled>Elige la causa…</option>
              {catalogo?.causas.map((c) => <option key={c}>{c}</option>)}
            </select>
          </Campo>
          {form.dictamen === "VISITA" && (
            <Campo label="Fecha de la visita" ayuda={`Desde hoy y hasta ${catalogo?.dias_visita ?? 14} días. Con el informe de la visita confirmarás la causa.`}>
              <input type="date" value={form.fechaVisita} min={hoyLocal()} max={sumarDias(catalogo?.dias_visita ?? 14)} onChange={(e) => setForm({ ...form, fechaVisita: e.target.value })} required />
            </Campo>
          )}
          <Campo
            label={form.dictamen === "BROTE" ? "Qué observaste y qué debe hacer el personal" : "Observaciones"}
            ancho
            ayuda={form.dictamen === "BROTE" ? "Por ejemplo: aislar el galpón, no mover aves, retirar las muertas dos veces al día." : undefined}
          >
            <textarea rows={3} maxLength={1000} value={form.observaciones} onChange={(e) => setForm({ ...form, observaciones: e.target.value })} required={form.dictamen === "BROTE"} minLength={form.dictamen === "BROTE" ? 10 : undefined} />
          </Campo>
        </Seccion>
        {form.dictamen !== "VISITA" && (
          <Seccion titulo="¿Cómo se confirma la causa?">
            <div className="dictamen-opciones" role="radiogroup">
              {(["FOTOS", "LABORATORIO"] as const).map((id) => (
                <label key={id} className={`dictamen-opcion normal${form.metodo === id ? " elegida" : ""}`}>
                  <input type="radio" name="metodo" value={id} checked={form.metodo === id} onChange={() => setForm({ ...form, metodo: id })} />
                  <b>{catalogo?.metodos[id] ?? id}</b>
                  <small>{AYUDA_METODO[id]}</small>
                </label>
              ))}
            </div>
            {form.metodo === "LABORATORIO" && (
              <>
                <Campo label="Análisis">
                  <select value={form.tipo} onChange={(e) => setForm({ ...form, tipo: e.target.value, prueba: "" })} required>
                    <option value="" disabled>Elige el análisis…</option>
                    {Object.entries(catalogo?.laboratorio.tipos ?? {}).map(([id, nombre]) => <option key={id} value={id}>{nombre}</option>)}
                  </select>
                </Campo>
                <Campo label="Prueba">
                  <select value={form.prueba} onChange={(e) => setForm({ ...form, prueba: e.target.value })} required disabled={!form.tipo}>
                    <option value="" disabled>Elige la prueba…</option>
                    {pruebas.map((p) => <option key={p}>{p}</option>)}
                  </select>
                </Campo>
                <Campo label="Muestras (aves, hisopos u órganos)">
                  <input type="number" min="1" max="200" inputMode="numeric" value={form.muestras} onChange={(e) => setForm({ ...form, muestras: e.target.value })} required />
                </Campo>
                <Campo label="Laboratorio (opcional)">
                  <input value={form.laboratorio} maxLength={120} onChange={(e) => setForm({ ...form, laboratorio: e.target.value })} placeholder="Ej. Laboratorio de diagnóstico SENASA" />
                </Campo>
              </>
            )}
          </Seccion>
        )}
        <Seccion titulo="Tus evidencias">
          <ZonaEvidencia
            seccion="REVISION"
            ayuda="Fotos de la necropsia, de lesiones o el resultado del laboratorio. Son opcionales."
            archivos={evidencias}
            ruta="/adjuntos/temporales"
            onCambio={setEvidencias}
          />
        </Seccion>
      </DrawerForm>

      <DrawerForm
        abierto={confirmando !== null}
        titulo={confirmando ? `Confirmar la causa de las bajas del ${fecha(confirmando.fecha)}` : "Confirmar causa"}
        descripcion={confirmando?.revision ? `Causa probable: ${confirmando.revision.causa}. Puedes confirmarla o elegir otra según las pruebas.` : undefined}
        onCerrar={() => setConfirmando(null)}
        onGuardar={guardarConfirmacion}
        guardando={guardando}
        textoGuardar="Confirmar causa"
        error={error}
      >
        {confirmando?.revision?.muestra && (
          <Seccion titulo="Resultado del laboratorio">
            <div className="baja-revision">
              <p><b>{confirmando.revision.muestra.prueba}:</b> {confirmando.revision.muestra.resultado ?? "resultado anotado"}</p>
              {confirmando.revision.muestra.interpretacion && <p>{confirmando.revision.muestra.interpretacion}</p>}
            </div>
          </Seccion>
        )}
        {confirmando?.revision?.visita && (
          <Seccion titulo="Visita al galpón">
            <p className="muted" style={{ margin: 0 }}>Informe del {fecha(confirmando.revision.visita.fecha)}. <Link to="/visitas">Ver el informe</Link></p>
          </Seccion>
        )}
        <Seccion titulo="Causa">
          <Campo label="Causa confirmada">
            <select value={confirmacion.causa} onChange={(e) => setConfirmacion({ ...confirmacion, causa: e.target.value })} required>
              {catalogo?.causas.map((c) => <option key={c}>{c}</option>)}
            </select>
          </Campo>
          <Campo label="Lo que mostraron las pruebas" ancho ayuda="Por ejemplo: cultivo positivo a E. coli; necropsia con ascitis en 6 de 10 aves.">
            <textarea rows={3} maxLength={1000} minLength={5} value={confirmacion.detalle} onChange={(e) => setConfirmacion({ ...confirmacion, detalle: e.target.value })} required />
          </Campo>
        </Seccion>
      </DrawerForm>
    </>
  );
}
