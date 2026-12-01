import { useEffect, useState } from "react";
import { api, descargar, fecha, hoyLocal, num } from "../api";
import { useAuth } from "../auth";
import { Campo, Drawer, DrawerForm, Estado, Icon, PageHeader, Panel, Seccion, Vacio, mensajeError, useToast } from "../components/ui";
import { useLote } from "../lote";
import { valorCampo } from "../textos";

type Modulo = { nombre: string; puntajes: string[]; indice: string; ayuda: string };
type Catalogo = {
  motivos: Record<string, string>; modulos: Record<string, Modulo>; sistemas: Record<string, string[]>;
  instalaciones: Record<string, string>; condiciones: Record<string, string>; podo_bueno: number; podo_aceptable: number;
};
type Puntuacion = { modulo: string; nombre: string; puntajes: string[]; conteos: number[]; aves: number; valor: number; unidad: string; nivel: string | null };
type Visita = {
  id: number; fecha: string; dia: number; estado: "PROGRAMADA" | "REALIZADA"; motivo: string; motivo_nombre: string; motivo_detalle: string;
  estado_lote: "SANO" | "ENFERMO" | null; aves_muestra: number | null; veterinario: string; puntuaciones: Puntuacion[];
  aves_necropsia: number | null; necropsia: { sistema: string; lesion: string; aves: number; prevalencia: number }[];
  instalaciones: { clave: string; nombre: string; valor: string }[]; hallazgos: string; recomendaciones: string; leida_en: string | null;
};
type Datos = { activo: boolean; dia_vida: number; visitas: Visita[] };

const NIVEL: Record<string, string> = { BUENO: "bueno", ACEPTABLE: "aceptable", PROBLEMA: "problema" };
const INFORME_VACIO = { fecha: "", estado_lote: "SANO", aves_muestra: "10", aves_necropsia: "", hallazgos: "", recomendaciones: "" };

/** Índice que se ve mientras se llenan los puntajes (el mismo cálculo que el informe). */
function indiceVivo(m: Modulo, conteos: number[]) {
  const total = conteos.reduce((t, n) => t + n, 0);
  if (!total) return "";
  if (m.indice === "SUECO") return `índice ${Math.round(((0.5 * conteos[1] + 2 * conteos[2]) / total) * 100)}`;
  const desde = { DESDE_1: 1, DESDE_2: 2, DESDE_3: 3 }[m.indice] ?? 1;
  return `${num((conteos.slice(desde).reduce((t, n) => t + n, 0) / total) * 100, 1)} % con ${desde} o más`;
}

export default function Visitas() {
  const { usuario } = useAuth();
  const { loteId } = useLote();
  const avisar = useToast();
  const [datos, setDatos] = useState<Datos | null>(null);
  const [cat, setCat] = useState<Catalogo | null>(null);
  const [error, setError] = useState("");
  // Programar
  const [programando, setProgramando] = useState(false);
  const [prog, setProg] = useState({ fecha: "", motivo: "RUTINA", detalle: "" });
  // Informe: id de la visita programada, o "nueva" si se registra sin programar.
  const [informe, setInforme] = useState<number | "nueva" | null>(null);
  const [form, setForm] = useState(INFORME_VACIO);
  const [motivoNueva, setMotivoNueva] = useState("RUTINA");
  const [conteos, setConteos] = useState<Record<string, string[]>>({});
  const [lesiones, setLesiones] = useState<Record<string, string>>({});
  const [galpon, setGalpon] = useState<Record<string, string>>({});
  const [detalle, setDetalle] = useState<Visita | null>(null);
  const [guardando, setGuardando] = useState(false);
  const [errorForm, setErrorForm] = useState("");

  const esVet = usuario?.rol === "VETERINARIO";
  const esProductor = usuario?.rol === "PRODUCTOR" || usuario?.rol === "ADMIN";

  useEffect(() => {
    api<Catalogo>("/catalogo/visitas").then(setCat).catch((err) => setError(mensajeError(err)));
  }, []);
  useEffect(() => {
    if (!loteId) return;
    api<Datos>(`/lotes/${loteId}/visitas`).then(setDatos).catch((err) => setError(mensajeError(err)));
  }, [loteId]);

  function abrirInforme(destino: number | "nueva") {
    setForm({ ...INFORME_VACIO, fecha: hoyLocal() });
    setConteos({});
    setLesiones({});
    setGalpon({});
    setMotivoNueva("RUTINA");
    setErrorForm("");
    setInforme(destino);
  }

  async function enviar(promesa: Promise<Datos>, mensaje: string, cerrar: () => void) {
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

  function guardarInforme() {
    const cuerpo = {
      fecha: form.fecha,
      estado_lote: form.estado_lote,
      aves_muestra: Number(form.aves_muestra),
      puntuaciones: Object.fromEntries(Object.entries(conteos).map(([m, c]) => [m, c.map((n) => Number(n || 0))]).filter(([, c]) => (c as number[]).some((n) => n > 0))),
      aves_necropsia: form.aves_necropsia === "" ? null : Number(form.aves_necropsia),
      necropsia: Object.fromEntries(Object.entries(lesiones).filter(([, n]) => Number(n) > 0).map(([l, n]) => [l, Number(n)])),
      instalaciones: Object.fromEntries(Object.entries(galpon).filter(([, v]) => v)),
      hallazgos: form.hallazgos,
      recomendaciones: form.recomendaciones,
    };
    const ruta = informe === "nueva" ? `/lotes/${loteId}/visitas/realizada` : `/visitas/${informe}/resultados`;
    const body = informe === "nueva" ? { ...cuerpo, motivo: motivoNueva } : cuerpo;
    enviar(api<Datos>(ruta, { method: "POST", body: JSON.stringify(body) }), "Informe guardado. Se avisó al productor.", () => setInforme(null));
  }

  async function cancelar(v: Visita) {
    if (!window.confirm(`¿Cancelar la visita del ${fecha(v.fecha)}?`)) return;
    try {
      setDatos(await api<Datos>(`/visitas/${v.id}`, { method: "DELETE" }));
      avisar("Visita cancelada.");
    } catch (err) {
      avisar(mensajeError(err, "No se canceló la visita"));
    }
  }

  async function confirmarLectura(v: Visita) {
    try {
      const nuevos = await api<Datos>(`/visitas/${v.id}/leida`, { method: "POST" });
      setDatos(nuevos);
      setDetalle(nuevos.visitas.find((x) => x.id === v.id) ?? null);
      avisar("Lectura confirmada. El veterinario lo verá en el informe.");
    } catch (err) {
      avisar(mensajeError(err, "No se confirmó la lectura"));
    }
  }

  if (!datos || !cat) return <p className="muted">{error || "Cargando visitas…"}</p>;
  const hoy = hoyLocal();
  const setF = (k: keyof typeof INFORME_VACIO) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setForm({ ...form, [k]: valorCampo(e as React.ChangeEvent<HTMLInputElement>) });
  const visitaInforme = typeof informe === "number" ? datos.visitas.find((v) => v.id === informe) : null;

  return (
    <>
      <PageHeader
        titulo="Visitas técnicas"
        descripcion="Informe del veterinario en cada visita al galpón: puntuaciones de bienestar en una muestra de aves, necropsia, condiciones del galpón y recomendaciones."
        acciones={esVet && datos.activo && (
          <>
            <button className="btn secondary" type="button" onClick={() => { setProg({ fecha: hoy, motivo: "RUTINA", detalle: "" }); setErrorForm(""); setProgramando(true); }}>
              <Icon name="calendario" /> Programar visita
            </button>
            <button className="btn primario" type="button" onClick={() => abrirInforme("nueva")}><Icon name="mas" /> Registrar visita</button>
          </>
        )}
      />

      <Panel sinPadding>
        {datos.visitas.length === 0 ? (
          <Vacio icono="sanidad" titulo="Sin visitas registradas" texto={esVet ? "Programa la próxima visita o registra la que hiciste hoy." : "Aquí aparecerán los informes del veterinario."} />
        ) : (
          <div className="tabla-wrap">
            <table>
              <thead><tr><th>Fecha</th><th>Motivo</th><th>Estado</th><th>Resumen</th><th /></tr></thead>
              <tbody>
                {datos.visitas.map((v) => {
                  const podo = v.puntuaciones.find((p) => p.modulo === "pododermatitis");
                  const vencida = v.estado === "PROGRAMADA" && v.fecha < hoy;
                  return (
                    <tr key={v.id} className={v.estado === "REALIZADA" ? "clicable" : undefined} onClick={() => v.estado === "REALIZADA" && setDetalle(v)}>
                      <td className="celda-principal"><strong>{fecha(v.fecha)}</strong><small>día {v.dia}{v.veterinario ? ` · ${v.veterinario}` : ""}</small></td>
                      <td className="celda-principal"><strong>{v.motivo_nombre}</strong>{v.motivo_detalle && <small>{v.motivo_detalle}</small>}</td>
                      <td>
                        {v.estado === "PROGRAMADA"
                          ? <Estado valor={vencida ? "FALLIDA" : "PENDIENTE"} texto={vencida ? "Vencida" : "Programada"} />
                          : <Estado valor={v.leida_en ? "VALIDADA" : "ACTIVO"} texto={v.leida_en ? "Leída" : "Informe enviado"} />}
                      </td>
                      <td>
                        {v.estado === "REALIZADA" ? (
                          <span>
                            Lote {v.estado_lote === "ENFERMO" ? <b style={{ color: "var(--riesgo)" }}>enfermo</b> : "sano"} · {v.aves_muestra} aves
                            {podo ? ` · pododermatitis ${podo.valor} (${NIVEL[podo.nivel ?? ""] ?? ""})` : ""}
                            {v.necropsia.length ? ` · ${v.necropsia.length} lesión(es) en necropsia` : ""}
                          </span>
                        ) : <span className="muted">—</span>}
                      </td>
                      <td style={{ whiteSpace: "nowrap", textAlign: "right" }} onClick={(e) => e.stopPropagation()}>
                        {v.estado === "PROGRAMADA" && esVet && datos.activo && (
                          <>
                            <button className="btn small primario" type="button" onClick={() => abrirInforme(v.id)}>Registrar informe</button>{" "}
                            <button className="btn small secondary" type="button" onClick={() => cancelar(v)}>Cancelar</button>
                          </>
                        )}
                        {v.estado === "REALIZADA" && <button className="btn small secondary" type="button" onClick={() => setDetalle(v)}>Ver informe</button>}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      <DrawerForm
        abierto={programando}
        titulo="Programar visita"
        descripcion="Queda en tu bandeja hasta que registres el informe."
        onCerrar={() => setProgramando(false)}
        onGuardar={() => enviar(api<Datos>(`/lotes/${loteId}/visitas`, { method: "POST", body: JSON.stringify({ fecha: prog.fecha, motivo: prog.motivo, motivo_detalle: prog.detalle }) }), "Visita programada.", () => setProgramando(false))}
        guardando={guardando}
        textoGuardar="Programar"
        error={errorForm}
      >
        <Seccion titulo="Visita">
          <Campo label="Fecha"><input type="date" value={prog.fecha} min={hoy} onChange={(e) => setProg({ ...prog, fecha: e.target.value })} required /></Campo>
          <Campo label="Motivo">
            <select value={prog.motivo} onChange={(e) => setProg({ ...prog, motivo: e.target.value })}>
              {Object.entries(cat.motivos).map(([k, t]) => <option key={k} value={k}>{t}</option>)}
            </select>
          </Campo>
          <Campo label="Detalle (opcional)" ancho><textarea rows={2} maxLength={500} value={prog.detalle} onChange={(e) => setProg({ ...prog, detalle: e.target.value })} placeholder="Ej. Revisar cojeras en la zona de comederos" /></Campo>
        </Seccion>
      </DrawerForm>

      <DrawerForm
        abierto={informe !== null}
        titulo={informe === "nueva" ? "Registrar visita" : "Informe de la visita"}
        descripcion={visitaInforme ? `${visitaInforme.motivo_nombre}${visitaInforme.motivo_detalle ? ` · ${visitaInforme.motivo_detalle}` : ""}` : "Para una visita que no estaba programada."}
        onCerrar={() => setInforme(null)}
        onGuardar={guardarInforme}
        guardando={guardando}
        textoGuardar="Guardar y enviar al productor"
        error={errorForm}
        ancho="amplio"
      >
        <Seccion titulo="1. Visita">
          <Campo label="Fecha de la visita"><input type="date" value={form.fecha} max={hoy} onChange={setF("fecha")} required /></Campo>
          {informe === "nueva" && (
            <Campo label="Motivo">
              <select value={motivoNueva} onChange={(e) => setMotivoNueva(e.target.value)}>
                {Object.entries(cat.motivos).map(([k, t]) => <option key={k} value={k}>{t}</option>)}
              </select>
            </Campo>
          )}
          <Campo label="Estado del lote">
            <select value={form.estado_lote} onChange={setF("estado_lote")}>
              <option value="SANO">Sano (visita de control)</option>
              <option value="ENFERMO">Enfermo (seguimiento)</option>
            </select>
          </Campo>
          <Campo label="Aves en la muestra" ayuda="Escogidas al azar en distintas zonas del galpón.">
            <input type="number" min="1" max="500" value={form.aves_muestra} onChange={setF("aves_muestra")} required />
          </Campo>
        </Seccion>

        <Seccion titulo="2. Puntuaciones de bienestar (opcional)">
          <p className="muted visita-nota">Anota cuántas aves de la muestra recibió cada puntaje.</p>
          {Object.entries(cat.modulos).map(([clave, m]) => {
            const valores = conteos[clave] ?? m.puntajes.map(() => "");
            const numeros = valores.map((n) => Number(n || 0));
            return (
              <div className="visita-modulo" key={clave}>
                <div className="visita-modulo-cab"><b>{m.nombre}</b><span className="muted">{indiceVivo(m, numeros)}</span></div>
                <small className="muted">{m.ayuda}</small>
                <div className="visita-puntajes">
                  {m.puntajes.map((p, i) => (
                    <label key={p}>
                      <span>{p}</span>
                      <input type="number" min="0" max="500" inputMode="numeric" value={valores[i]}
                        onChange={(e) => setConteos({ ...conteos, [clave]: valores.map((x, j) => (j === i ? e.target.value : x)) })} />
                    </label>
                  ))}
                </div>
              </div>
            );
          })}
        </Seccion>

        <Seccion titulo="3. Necropsia (opcional)">
          <Campo label="Aves necropsiadas">
            <input type="number" min="0" max="100" value={form.aves_necropsia} onChange={setF("aves_necropsia")} placeholder="Ej. 5" />
          </Campo>
          <div className="visita-sistemas">
            {Object.entries(cat.sistemas).map(([sistema, lista]) => (
              <fieldset key={sistema}>
                <legend>{sistema}</legend>
                {lista.map((l) => (
                  <label key={l}>
                    <span>{l}</span>
                    <input type="number" min="0" max={form.aves_necropsia || 100} inputMode="numeric" aria-label={`Aves con ${l}`} value={lesiones[l] ?? ""}
                      onChange={(e) => setLesiones({ ...lesiones, [l]: e.target.value })} placeholder="0" />
                  </label>
                ))}
              </fieldset>
            ))}
          </div>
        </Seccion>

        <Seccion titulo="4. Condiciones del galpón (opcional)">
          {Object.entries(cat.instalaciones).map(([clave, nombre]) => (
            <Campo key={clave} label={nombre}>
              <select value={galpon[clave] ?? ""} onChange={(e) => setGalpon({ ...galpon, [clave]: e.target.value })}>
                <option value="">No evaluado</option>
                {Object.entries(cat.condiciones).map(([k, t]) => <option key={k} value={k}>{t}</option>)}
              </select>
            </Campo>
          ))}
        </Seccion>

        <Seccion titulo="5. Conclusión">
          <Campo label="Hallazgos" ancho><textarea rows={3} maxLength={3000} value={form.hallazgos} onChange={setF("hallazgos")} placeholder="Lo que observaste en el galpón y en las aves" /></Campo>
          <Campo label="Recomendaciones para el productor" ancho ayuda="Le llega como aviso; el informe completo queda en PDF.">
            <textarea rows={4} minLength={5} maxLength={3000} required value={form.recomendaciones} onChange={setF("recomendaciones")} placeholder="Ej. Cambiar la cama húmeda junto a los bebederos y bajar su altura" />
          </Campo>
        </Seccion>
      </DrawerForm>

      <Drawer
        abierto={detalle !== null}
        titulo={detalle ? `Visita del ${fecha(detalle.fecha)}` : ""}
        descripcion={detalle ? `Día ${detalle.dia} · ${detalle.motivo_nombre} · ${detalle.veterinario}` : undefined}
        onCerrar={() => setDetalle(null)}
        ancho="amplio"
        pie={detalle && (
          <>
            <button className="btn secondary" type="button" onClick={() => descargar(`/visitas/${detalle.id}/informe.pdf`, `visita_${detalle.fecha}.pdf`)}>
              <Icon name="descarga" /> Descargar PDF
            </button>
            {esProductor && !detalle.leida_en && (
              <button className="btn primario" type="button" onClick={() => confirmarLectura(detalle)}><Icon name="check" /> Confirmar lectura</button>
            )}
          </>
        )}
      >
        {detalle && (
          <div className="visita-detalle">
            <div className={detalle.estado_lote === "ENFERMO" ? "aviso riesgo" : "aviso ok"}>
              <Icon name={detalle.estado_lote === "ENFERMO" ? "aviso" : "check"} />
              <span>Lote {detalle.estado_lote === "ENFERMO" ? "enfermo" : "sano"} · {detalle.aves_muestra} aves en la muestra{detalle.leida_en ? ` · leído por el productor el ${fecha(detalle.leida_en)}` : ""}</span>
            </div>
            <h3>Recomendaciones</h3>
            <p className="visita-texto">{detalle.recomendaciones}</p>
            {detalle.hallazgos && (<><h3>Hallazgos</h3><p className="visita-texto">{detalle.hallazgos}</p></>)}
            {detalle.puntuaciones.length > 0 && (
              <>
                <h3>Puntuaciones de bienestar</h3>
                <table>
                  <thead><tr><th>Módulo</th><th>Aves por puntaje</th><th className="num">Resultado</th></tr></thead>
                  <tbody>
                    {detalle.puntuaciones.map((p) => (
                      <tr key={p.modulo}>
                        <td>{p.nombre}</td>
                        <td>{p.puntajes.map((etq, i) => `${etq.split(" ")[0]}: ${p.conteos[i]}`).join(" · ")}</td>
                        <td className="num">{p.valor} {p.unidad}{p.nivel ? <> · <b style={{ color: p.nivel === "PROBLEMA" ? "var(--riesgo)" : undefined }}>{NIVEL[p.nivel]}</b></> : ""}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </>
            )}
            {detalle.necropsia.length > 0 && (
              <>
                <h3>Necropsia · {detalle.aves_necropsia} aves</h3>
                <table>
                  <thead><tr><th>Sistema</th><th>Lesión</th><th className="num">Aves</th><th className="num">Prevalencia</th></tr></thead>
                  <tbody>
                    {detalle.necropsia.map((n) => (
                      <tr key={n.lesion}><td>{n.sistema}</td><td>{n.lesion}</td><td className="num">{n.aves}</td><td className="num">{num(n.prevalencia, 1)} %</td></tr>
                    ))}
                  </tbody>
                </table>
              </>
            )}
            {detalle.instalaciones.length > 0 && (
              <>
                <h3>Condiciones del galpón</h3>
                <ul className="visita-galpon">
                  {detalle.instalaciones.map((i) => (
                    <li key={i.clave}><span>{i.nombre}</span><Estado valor={i.valor === "BIEN" ? "VALIDADA" : i.valor === "MAL" ? "FALLIDA" : "PENDIENTE"} texto={cat.condiciones[i.valor]} /></li>
                  ))}
                </ul>
              </>
            )}
          </div>
        )}
      </Drawer>
    </>
  );
}
