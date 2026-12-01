import { useEffect, useState } from "react";
import { api, fecha, hoyLocal, num } from "../api";
import { useAuth } from "../auth";
import { Ayuda, Campo, Drawer, DrawerForm, Estado, Icon, PageHeader, Panel, Seccion, Vacio, mensajeError, useToast } from "../components/ui";
import { useLote } from "../lote";
import { valorCampo } from "../textos";

type Catalogo = { tipos: Record<string, string>; pruebas: Record<string, string[]>; resultados: Record<string, string>; cv_parejo: number; cv_aceptable: number };
type Serologia = { aves: number; gmt: number; cv: number | null; minimo: number; maximo: number; seropositivas_pct: number; nivel_cv: string | null };
type Muestra = {
  id: number; tipo: string; tipo_nombre: string; prueba: string; laboratorio: string; fecha_toma: string; dia: number; muestras: number; motivo: string;
  estado: "ENVIADA" | "RESULTADO"; fecha_resultado: string | null; dias_espera: number | null; titulos: number[]; serologia: Serologia | null;
  resultado: string | null; resultado_nombre: string | null; detalle: string; interpretacion: string;
};
type Datos = { activo: boolean; muestras: Muestra[]; evolucion: Record<string, { dia: number; gmt: number; cv: number | null }[]> };

const NIVEL_CV: Record<string, string> = { PAREJO: "parejo", ACEPTABLE: "aceptable", DISPAREJO: "disparejo" };
const ENVIO_VACIO = { tipo: "SEROLOGIA", prueba: "", laboratorio: "", fecha_toma: "", muestras: "10", motivo: "" };
const RES_VACIO = { fecha_resultado: "", titulos: "", resultado: "", detalle: "", interpretacion: "" };

function leerTitulos(texto: string) {
  return texto.split(/[\s,;]+/).filter(Boolean).map(Number).filter((n) => !Number.isNaN(n));
}

export default function Laboratorio() {
  const { usuario } = useAuth();
  const { loteId } = useLote();
  const avisar = useToast();
  const esVet = usuario?.rol === "VETERINARIO";
  const [cat, setCat] = useState<Catalogo | null>(null);
  const [datos, setDatos] = useState<Datos | null>(null);
  const [error, setError] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [envio, setEnvio] = useState(ENVIO_VACIO);
  const [cargando, setCargando] = useState<Muestra | null>(null);
  const [res, setRes] = useState(RES_VACIO);
  const [detalle, setDetalle] = useState<Muestra | null>(null);
  const [guardando, setGuardando] = useState(false);
  const [errorForm, setErrorForm] = useState("");

  useEffect(() => {
    api<Catalogo>("/catalogo/laboratorio").then(setCat).catch((err) => setError(mensajeError(err)));
  }, []);
  useEffect(() => {
    if (loteId) api<Datos>(`/lotes/${loteId}/laboratorio`).then(setDatos).catch((err) => setError(mensajeError(err)));
  }, [loteId]);

  async function guardar(promesa: Promise<Datos>, mensaje: string, cerrar: () => void) {
    setErrorForm("");
    setGuardando(true);
    try {
      setDatos(await promesa);
      cerrar();
      avisar(mensaje);
    } catch (err) {
      setErrorForm(mensajeError(err, "No se guardó"));
    } finally {
      setGuardando(false);
    }
  }

  async function quitar(m: Muestra) {
    if (!window.confirm(`¿Quitar la muestra de ${m.prueba} del ${fecha(m.fecha_toma)}?`)) return;
    try {
      setDatos(await api<Datos>(`/laboratorio/${m.id}`, { method: "DELETE" }));
    } catch (err) {
      avisar(mensajeError(err, "No se quitó la muestra"));
    }
  }

  if (!datos || !cat) return <p className="muted">{error || "Cargando laboratorio…"}</p>;
  const titulos = leerTitulos(res.titulos);
  const setE = (k: keyof typeof ENVIO_VACIO) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setEnvio({ ...envio, [k]: valorCampo(e as React.ChangeEvent<HTMLInputElement>) });
  const setR = (k: keyof typeof RES_VACIO) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setRes({ ...res, [k]: e.target.value });
  const evolucion = Object.entries(datos.evolucion).filter(([, puntos]) => puntos.length > 0);

  return (
    <>
      <PageHeader
        titulo="Laboratorio"
        descripcion="Muestras enviadas al laboratorio y sus resultados: serología para comprobar la respuesta a las vacunas, cultivos con antibiograma, PCR, parasitología y calidad del agua."
        acciones={esVet && datos.activo && (
          <button className="btn primario" type="button" onClick={() => { setEnvio({ ...ENVIO_VACIO, fecha_toma: hoyLocal(), prueba: cat.pruebas.SEROLOGIA[0] }); setErrorForm(""); setEnviando(true); }}>
            <Icon name="mas" /> Registrar envío
          </button>
        )}
      />

      {evolucion.length > 0 && (
        <Panel
          titulo={<>Respuesta a las vacunas <Ayuda titulo="Cómo leerlo">La <b>media geométrica de títulos (GMT)</b> de cada toma. Los anticuerpos maternos bajan en la primera semana; después de la vacuna deben subir. El <b>CV</b> dice si la vacuna llegó pareja a todo el lote: hasta {cat.cv_parejo} % es muy parejo y hasta {cat.cv_aceptable} % aceptable.</Ayuda></>}
          descripcion="Serología por prueba, de la toma más antigua a la más reciente."
        >
          <div className="lab-evolucion">
            {evolucion.map(([prueba, puntos]) => {
              const tope = Math.max(...puntos.map((p) => p.gmt), 1);
              return (
                <div key={prueba}>
                  <b>{prueba}</b>
                  {puntos.map((p) => (
                    <div className="barra-fila" key={p.dia} title={`Día ${p.dia}: GMT ${num(p.gmt)}${p.cv != null ? ` · CV ${num(p.cv, 1)} %` : ""}`}>
                      <span className="barra-nombre">Día {p.dia}</span>
                      <span className="barra-pista"><i style={{ width: `${(p.gmt / tope) * 100}%` }} /></span>
                      <b className="barra-valor">{num(p.gmt)}{p.cv != null && <small className="muted"> · CV {num(p.cv, 0)} %</small>}</b>
                    </div>
                  ))}
                </div>
              );
            })}
          </div>
        </Panel>
      )}

      <Panel sinPadding className="panel-separado">
        {datos.muestras.length === 0 ? (
          <Vacio icono="sanidad" titulo="Sin muestras de laboratorio" texto={esVet ? "Registra el envío cuando tomes las muestras; luego anota el resultado." : "El veterinario registrará aquí los análisis del lote."} />
        ) : (
          <div className="tabla-wrap">
            <table>
              <thead><tr><th>Toma</th><th>Prueba</th><th>Estado</th><th>Resultado</th><th /></tr></thead>
              <tbody>
                {datos.muestras.map((m) => (
                  <tr key={m.id} className={m.estado === "RESULTADO" ? "clicable" : undefined} onClick={() => m.estado === "RESULTADO" && setDetalle(m)}>
                    <td className="celda-principal"><strong>{fecha(m.fecha_toma)}</strong><small>día {m.dia} · {m.muestras} muestra(s)</small></td>
                    <td className="celda-principal"><strong>{m.prueba}</strong><small>{m.tipo_nombre}{m.laboratorio ? ` · ${m.laboratorio}` : ""}</small></td>
                    <td>
                      {m.estado === "ENVIADA"
                        ? <Estado valor={(m.dias_espera ?? 0) > 7 ? "VENCIDA" : "PENDIENTE"} texto={`Esperando · ${m.dias_espera} d`} />
                        : <Estado valor="VALIDADA" texto={`Resultado ${fecha(m.fecha_resultado!)}`} />}
                    </td>
                    <td>
                      {m.serologia ? (
                        <span>GMT <b>{num(m.serologia.gmt)}</b> · CV {m.serologia.cv != null ? `${num(m.serologia.cv, 1)} % (${NIVEL_CV[m.serologia.nivel_cv ?? ""]})` : "—"}</span>
                      ) : m.resultado ? (
                        <span>{m.resultado === "POSITIVO" ? <b style={{ color: "var(--riesgo)" }}>Positivo</b> : m.resultado_nombre}{m.detalle ? ` · ${m.detalle}` : ""}</span>
                      ) : <span className="muted">—</span>}
                    </td>
                    <td style={{ whiteSpace: "nowrap", textAlign: "right" }} onClick={(e) => e.stopPropagation()}>
                      {m.estado === "ENVIADA" && esVet && datos.activo && (
                        <>
                          <button className="btn small primario" type="button" onClick={() => { setRes({ ...RES_VACIO, fecha_resultado: hoyLocal() }); setErrorForm(""); setCargando(m); }}>Registrar resultado</button>{" "}
                          <button className="btn small secondary" type="button" onClick={() => quitar(m)}>Quitar</button>
                        </>
                      )}
                      {m.estado === "RESULTADO" && <button className="btn small secondary" type="button" onClick={() => setDetalle(m)}>Ver</button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      <DrawerForm
        abierto={enviando}
        titulo="Registrar envío al laboratorio"
        descripcion="Anota las muestras que tomaste; cuando llegue el resultado lo registras aquí mismo."
        onCerrar={() => setEnviando(false)}
        onGuardar={() => guardar(api<Datos>(`/lotes/${loteId}/laboratorio`, { method: "POST", body: JSON.stringify({ ...envio, muestras: Number(envio.muestras) }) }), "Envío registrado.", () => setEnviando(false))}
        guardando={guardando}
        textoGuardar="Registrar envío"
        error={errorForm}
      >
        <Seccion titulo="Muestra">
          <Campo label="Tipo de análisis">
            <select value={envio.tipo} onChange={(e) => setEnvio({ ...envio, tipo: e.target.value, prueba: cat.pruebas[e.target.value][0] })}>
              {Object.entries(cat.tipos).map(([k, t]) => <option key={k} value={k}>{t}</option>)}
            </select>
          </Campo>
          <Campo label="Prueba">
            <select value={envio.prueba} onChange={setE("prueba")}>
              {cat.pruebas[envio.tipo].map((p) => <option key={p}>{p}</option>)}
            </select>
          </Campo>
          <Campo label="Fecha de toma"><input type="date" value={envio.fecha_toma} max={hoyLocal()} onChange={setE("fecha_toma")} required /></Campo>
          <Campo label={envio.tipo === "SEROLOGIA" ? "Aves sangradas" : "Muestras"} ayuda={envio.tipo === "SEROLOGIA" ? "Lo usual son 20 aves por galpón." : "Hisopos, órganos, frascos o pools."}>
            <input type="number" min="1" max="200" value={envio.muestras} onChange={setE("muestras")} required />
          </Campo>
          <Campo label="Laboratorio (opcional)" ancho><input value={envio.laboratorio} maxLength={120} onChange={setE("laboratorio")} placeholder="Ej. Laboratorio de diagnóstico SENASA" /></Campo>
          <Campo label="Motivo (opcional)" ancho><textarea rows={2} maxLength={500} value={envio.motivo} onChange={setE("motivo")} placeholder="Ej. Control de respuesta a Newcastle La Sota" /></Campo>
        </Seccion>
      </DrawerForm>

      <DrawerForm
        abierto={cargando !== null}
        titulo="Resultado del laboratorio"
        descripcion={cargando ? `${cargando.prueba} · toma del ${fecha(cargando.fecha_toma)} (día ${cargando.dia})` : undefined}
        onCerrar={() => setCargando(null)}
        onGuardar={() => cargando && guardar(api<Datos>(`/laboratorio/${cargando.id}/resultado`, {
          method: "POST",
          body: JSON.stringify({ fecha_resultado: res.fecha_resultado, titulos: cargando.tipo === "SEROLOGIA" ? titulos : [], resultado: cargando.tipo === "SEROLOGIA" ? null : res.resultado, detalle: res.detalle, interpretacion: res.interpretacion }),
        }), "Resultado registrado.", () => setCargando(null))}
        guardando={guardando}
        textoGuardar="Guardar resultado"
        error={errorForm}
      >
        <Seccion titulo="Resultado">
          <Campo label="Fecha del resultado"><input type="date" value={res.fecha_resultado} min={cargando?.fecha_toma} max={hoyLocal()} onChange={setR("fecha_resultado")} required /></Campo>
          {cargando?.tipo === "SEROLOGIA" ? (
            <Campo label="Títulos de cada ave" ancho ayuda={titulos.length ? `${titulos.length} de ${cargando.muestras} aves anotadas.` : "Copia los títulos del informe, separados por espacios."}>
              <textarea rows={3} value={res.titulos} onChange={setR("titulos")} placeholder="3120 2890 4010 3550 2760" />
            </Campo>
          ) : (
            <>
              <Campo label="Resultado">
                <select value={res.resultado} onChange={setR("resultado")} required>
                  <option value="" disabled>Elegir…</option>
                  {Object.entries(cat.resultados).map(([k, t]) => <option key={k} value={k}>{t}</option>)}
                </select>
              </Campo>
              <Campo label="Detalle (opcional)" ancho ayuda="Agente aislado, antibiograma (sensible / resistente), conteo, etc.">
                <textarea rows={3} maxLength={2000} value={res.detalle} onChange={setR("detalle")} placeholder="Ej. E. coli. Sensible a florfenicol y amoxicilina; resistente a enrofloxacina." />
              </Campo>
            </>
          )}
          <Campo label="Interpretación del veterinario" ancho ayuda="Si el resultado es positivo, le llega al productor como alerta de salud.">
            <textarea rows={3} minLength={5} maxLength={2000} required value={res.interpretacion} onChange={setR("interpretacion")} placeholder="Qué significa para el lote y qué hacer" />
          </Campo>
        </Seccion>
      </DrawerForm>

      <Drawer abierto={detalle !== null} titulo={detalle?.prueba ?? ""} descripcion={detalle ? `Toma del ${fecha(detalle.fecha_toma)} (día ${detalle.dia}) · resultado del ${fecha(detalle.fecha_resultado!)}` : undefined} onCerrar={() => setDetalle(null)}>
        {detalle && (
          <div className="visita-detalle">
            {detalle.serologia ? (
              <div className="prediccion">
                <div><span>GMT</span><strong>{num(detalle.serologia.gmt)}</strong><small>{detalle.serologia.aves} aves</small></div>
                <div className={detalle.serologia.nivel_cv === "DISPAREJO" ? "bajo" : "bien"}>
                  <span>CV</span><strong>{detalle.serologia.cv != null ? `${num(detalle.serologia.cv, 1)} %` : "—"}</strong><small>{NIVEL_CV[detalle.serologia.nivel_cv ?? ""] ?? ""}</small>
                </div>
                <div><span>Seropositivas</span><strong>{num(detalle.serologia.seropositivas_pct)} %</strong><small>títulos de {num(detalle.serologia.minimo)} a {num(detalle.serologia.maximo)}</small></div>
              </div>
            ) : (
              <div className={detalle.resultado === "POSITIVO" ? "aviso riesgo" : "aviso ok"}>
                <Icon name={detalle.resultado === "POSITIVO" ? "aviso" : "check"} /><span><b>{detalle.resultado_nombre}</b>{detalle.detalle ? ` · ${detalle.detalle}` : ""}</span>
              </div>
            )}
            {detalle.motivo && (<><h3>Motivo</h3><p className="visita-texto">{detalle.motivo}</p></>)}
            <h3>Interpretación del veterinario</h3>
            <p className="visita-texto">{detalle.interpretacion}</p>
            {detalle.titulos.length > 0 && (<><h3>Títulos</h3><p className="visita-texto muted">{detalle.titulos.map((t) => num(t)).join(" · ")}</p></>)}
            {detalle.laboratorio && <p className="muted" style={{ marginTop: 12 }}>Laboratorio: {detalle.laboratorio}</p>}
          </div>
        )}
      </Drawer>
    </>
  );
}
