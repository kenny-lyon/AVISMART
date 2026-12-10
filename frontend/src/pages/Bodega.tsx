import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fecha, hoyLocal, num, type Bodega, type Bodegas } from "../api";
import { useAuth } from "../auth";
import { Campo, DrawerForm, Estado, Icon, PageHeader, Panel, Seccion, Vacio, mensajeError, useToast } from "../components/ui";
import { valorCampo } from "../textos";

const INGRESO_VACIO = { fecha: "", fase: "", sacos: "", kg: "", costo: "", proveedor: "", guia: "" };
const BODEGA_VACIA = { nombre: "", kg_por_saco: "50", capacidad: "", galpones: [] as number[], activa: true };
const MOVIMIENTOS_VISIBLES = 8;

/** Bodegas de alimento de cada granja: ingresos, conteos y cuánto alcanza. El consumo sale del registro del día. */
export default function BodegaPage() {
  const { usuario } = useAuth();
  const avisar = useToast();
  const [datos, setDatos] = useState<Bodegas | null>(null);
  const [error, setError] = useState("");
  // Formularios abiertos: el de ingreso y el de conteo son de una bodega; el de bodega puede ser nueva (granja) o edición.
  const [ingreso, setIngreso] = useState<Bodega | null>(null);
  const [conteo, setConteo] = useState<Bodega | null>(null);
  const [edicion, setEdicion] = useState<{ granjaId: number; bodega: Bodega | null } | null>(null);
  const [formIngreso, setFormIngreso] = useState(INGRESO_VACIO);
  const [enKilos, setEnKilos] = useState(false);
  const [formConteo, setFormConteo] = useState<{ fecha: string; detalle: string; sacos: Record<string, string> }>({ fecha: "", detalle: "", sacos: {} });
  const [formBodega, setFormBodega] = useState(BODEGA_VACIA);
  const [verTodos, setVerTodos] = useState<Record<number, boolean>>({});
  const [guardando, setGuardando] = useState(false);
  const [errorForm, setErrorForm] = useState("");

  const productor = usuario?.rol === "PRODUCTOR";
  const recibe = productor || usuario?.rol === "OPERARIO";

  async function cargar() {
    setDatos(await api<Bodegas>("/bodegas"));
  }

  useEffect(() => {
    cargar().catch((err) => setError(mensajeError(err)));
  }, []);

  async function enviar(accion: () => Promise<unknown>, exito: string, cerrar: () => void) {
    setErrorForm("");
    setGuardando(true);
    try {
      await accion();
      await cargar();
      cerrar();
      avisar(exito);
    } catch (err) {
      setErrorForm(mensajeError(err));
    } finally {
      setGuardando(false);
    }
  }

  function abrirIngreso(b: Bodega) {
    setFormIngreso({ ...INGRESO_VACIO, fecha: hoyLocal(), fase: datos?.fases[1] ?? "" });
    setEnKilos(false);
    setErrorForm("");
    setIngreso(b);
  }

  function guardarIngreso() {
    if (!ingreso) return;
    const f = formIngreso;
    enviar(
      () => api(`/bodegas/${ingreso.id}/ingresos`, {
        method: "POST",
        body: JSON.stringify({
          fecha: f.fecha, fase: f.fase, sacos: enKilos ? null : Number(f.sacos), kg: enKilos ? Number(f.kg) : null,
          costo_total: f.costo === "" ? null : Number(f.costo), proveedor: f.proveedor, guia: f.guia,
        }),
      }),
      `Ingreso registrado en ${ingreso.nombre}.`,
      () => setIngreso(null),
    );
  }

  function abrirConteo(b: Bodega) {
    setFormConteo({ fecha: hoyLocal(), detalle: "", sacos: {} });
    setErrorForm("");
    setConteo(b);
  }

  function guardarConteo() {
    if (!conteo) return;
    const fases = Object.entries(formConteo.sacos).filter(([, v]) => v !== "").map(([fase, v]) => ({ fase, sacos: Number(v) }));
    if (!fases.length) {
      setErrorForm("Anota los sacos de al menos un tipo de alimento.");
      return;
    }
    enviar(
      () => api(`/bodegas/${conteo.id}/conteo`, { method: "POST", body: JSON.stringify({ fecha: formConteo.fecha, detalle: formConteo.detalle, fases }) }),
      "Conteo guardado. Las diferencias quedaron como ajuste.",
      () => setConteo(null),
    );
  }

  function abrirBodega(granjaId: number, b: Bodega | null) {
    setFormBodega(b
      ? { nombre: b.nombre, kg_por_saco: String(b.kg_por_saco), capacidad: b.capacidad_kg != null ? String(b.capacidad_kg) : "", galpones: b.galpones.map((g) => g.id), activa: b.activa }
      : BODEGA_VACIA);
    setErrorForm("");
    setEdicion({ granjaId, bodega: b });
  }

  function guardarBodega() {
    if (!edicion) return;
    const f = formBodega;
    const cuerpo = JSON.stringify({ nombre: f.nombre, kg_por_saco: Number(f.kg_por_saco), capacidad_kg: f.capacidad === "" ? null : Number(f.capacidad), galpones: f.galpones, activa: f.activa });
    enviar(
      () => edicion.bodega
        ? api(`/bodegas/${edicion.bodega.id}`, { method: "PUT", body: cuerpo })
        : api(`/granjas/${edicion.granjaId}/bodegas`, { method: "POST", body: cuerpo }),
      edicion.bodega ? "Bodega actualizada." : `Bodega ${f.nombre} creada.`,
      () => setEdicion(null),
    );
  }

  async function quitar(id: number) {
    if (!window.confirm("Se quitará este movimiento y las existencias se recalcularán. ¿Continuar?")) return;
    try {
      await api(`/bodegas/movimientos/${id}`, { method: "DELETE" });
      await cargar();
      avisar("Movimiento quitado.");
    } catch (err) {
      avisar(mensajeError(err, "No se quitó el movimiento"), "riesgo");
    }
  }

  if (!datos) return <p className="muted">{error || "Cargando las bodegas…"}</p>;
  const variasGranjas = datos.granjas.length > 1;

  return (
    <>
      <PageHeader
        titulo="Bodega de alimento"
        descripcion="Lo que entra a la bodega menos lo que comen los galpones según el registro del día. Cuenta los sacos de vez en cuando para corregir la merma."
      />

      {datos.granjas.length === 0 && (
        <Panel><Vacio icono="granjas" titulo="Todavía no hay granjas" texto={productor ? "Registra tu granja: empieza con su almacén de sacos, listo para anotar el alimento que llega." : "Cuando el productor registre su granja, aquí verás su almacén de sacos."}
          accion={productor && <Link className="btn" to="/instalaciones">Registrar granja</Link>} /></Panel>
      )}

      {datos.granjas.map((g) => (
        <section key={g.id} className="bodega-granja">
          {(variasGranjas || productor) && (
            <div className="bodega-granja-cabecera">
              {variasGranjas ? <h2>{g.nombre}</h2> : <span />}
              {productor && (
                <button className="btn small secondary" type="button" onClick={() => abrirBodega(g.id, null)}>
                  <Icon name="mas" size={15} /> Nueva bodega
                </button>
              )}
            </div>
          )}
          {g.bodegas.length === 0 && (
            <Panel><Vacio icono="alimento" titulo="Sin bodegas activas" texto="Crea una bodega para llevar el alimento de esta granja." /></Panel>
          )}
          {g.bodegas.map((b) => {
            const poco = b.alcanza_dias != null && b.alcanza_dias < b.dias_aviso;
            const movimientos = verTodos[b.id] ? b.movimientos : b.movimientos.slice(0, MOVIMIENTOS_VISIBLES);
            return (
              <div key={b.id} className={b.activa ? undefined : "bodega-inactiva"}>
                <Panel
                  titulo={<>{b.nombre}{!b.activa && <> <Estado valor="INACTIVO" texto="Desactivada" /></>}</>}
                  descripcion={`Sacos de ${num(b.kg_por_saco)} kg${b.capacidad_kg ? ` · capacidad ${num(b.capacidad_kg)} kg` : ""} · ${b.galpones.length ? `abastece a ${b.galpones.map((x) => x.nombre).join(", ")}` : "ningún galpón saca de aquí"}`}
                  acciones={
                    <div className="actions">
                      {recibe && b.activa && <button className="btn primario small" type="button" onClick={() => abrirIngreso(b)}><Icon name="mas" size={15} /> Registrar ingreso</button>}
                      {recibe && b.activa && <button className="btn small secondary" type="button" onClick={() => abrirConteo(b)}><Icon name="check" size={15} /> Contar sacos</button>}
                      {productor && <button className="btn small secondary" type="button" onClick={() => abrirBodega(g.id, b)}><Icon name="editar" size={15} /> Editar</button>}
                    </div>
                  }
                >
                  {!b.con_movimientos ? (
                    <Vacio icono="alimento" titulo="Sin ingresos registrados" texto="Registra cada llegada de alimento con su guía, o cuenta los sacos que hay hoy para empezar." />
                  ) : (
                    <>
                      {poco && (
                        <div className="aviso riesgo" style={{ marginBottom: 12 }}>
                          <Icon name="aviso" />
                          <span>{b.existencias_kg <= 0 ? "Según el sistema el alimento se agotó: registra el ingreso que falta o cuenta los sacos." : <>Alcanza para <b>{num(b.alcanza_dias!, 1)} días</b>. Haz el pedido de alimento.</>}</span>
                        </div>
                      )}
                      <div className="prediccion">
                        <div className={poco ? "bajo" : "bien"}>
                          <span>Quedan</span>
                          <strong>{b.sacos != null ? `${num(b.sacos, 1)} sacos` : `${num(b.existencias_kg)} kg`}</strong>
                          <small>{num(b.existencias_kg)} kg en total</small>
                        </div>
                        <div className={poco ? "bajo" : ""}>
                          <span>Alcanza para</span>
                          <strong>{b.alcanza_dias != null ? `${num(b.alcanza_dias, 1)} días` : "—"}</strong>
                          <small>{b.consumo_diario_kg ? `los galpones comen ${num(b.consumo_diario_kg)} kg al día` : "sin consumo reciente"}</small>
                        </div>
                        <div>
                          <span>Merma registrada</span>
                          <strong>{num(b.merma_kg)} kg</strong>
                          <small>faltantes encontrados al contar</small>
                        </div>
                        {b.valor != null && (
                          <div>
                            <span>Valor del alimento</span>
                            <strong>S/ {num(b.valor, 2)}</strong>
                            <small>al costo promedio de compra</small>
                          </div>
                        )}
                      </div>
                      <div className="tabla-wrap" style={{ marginTop: 14 }}>
                        <table>
                          <thead><tr><th>Tipo de alimento</th><th className="num">Quedan (sacos)</th><th className="num">Quedan (kg)</th><th className="num">Ingresado</th><th className="num">Consumido</th><th className="num">Ajustes</th></tr></thead>
                          <tbody>
                            {b.por_fase.map((f) => (
                              <tr key={f.fase}>
                                <td>{f.fase}</td>
                                <td className="num">{f.sacos != null ? num(f.sacos, 1) : "—"}</td>
                                <td className="num">{f.existencias_kg < 0 ? <b style={{ color: "var(--riesgo)" }}>{num(f.existencias_kg)}</b> : num(f.existencias_kg)}</td>
                                <td className="num">{num(f.ingresado_kg)}</td>
                                <td className="num">{num(f.consumido_kg)}</td>
                                <td className="num">{f.ajuste_kg ? num(f.ajuste_kg) : "—"}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      <p className="muted" style={{ margin: "8px 0 0", fontSize: 12.5 }}>
                        La bodega cuenta desde su primer movimiento ({fecha(b.desde!)}). Un número negativo indica consumo anotado de un alimento que no tiene su ingreso.
                      </p>
                    </>
                  )}
                </Panel>
                {b.movimientos.length > 0 && (
                  <Panel titulo={`Movimientos de ${b.nombre}`} descripcion="Ingresos de alimento y ajustes por conteo. El consumo diario se ve en el registro de cada lote." sinPadding>
                    <div className="tabla-wrap">
                      <table>
                        <thead><tr><th>Fecha</th><th>Movimiento</th><th>Tipo</th><th className="num">Sacos</th><th className="num">Kilos</th>{productor && <th className="num">Costo (S/)</th>}<th>Detalle</th><th>Registró</th>{productor && <th />}</tr></thead>
                        <tbody>
                          {movimientos.map((m) => (
                            <tr key={m.id}>
                              <td>{fecha(m.fecha)}</td>
                              <td>{m.tipo === "INGRESO" ? "Ingreso" : m.kg < 0 ? "Ajuste (faltante)" : "Ajuste (sobrante)"}</td>
                              <td>{m.fase}</td>
                              <td className="num">{m.tipo === "INGRESO" && m.sacos != null ? num(m.sacos, Number.isInteger(m.sacos) ? 0 : 1) : "—"}</td>
                              <td className="num">{m.kg > 0 && m.tipo === "AJUSTE" ? "+" : ""}{num(m.kg)}</td>
                              {productor && <td className="num">{m.costo_total != null ? num(m.costo_total, 2) : <span className="muted">—</span>}</td>}
                              <td>{(m.tipo === "INGRESO" ? [m.proveedor, m.guia].filter(Boolean).join(" · ") : m.detalle) || <span className="muted">—</span>}</td>
                              <td>{m.usuario}</td>
                              {productor && <td><button className="btn small secondary" type="button" onClick={() => quitar(m.id)}>Quitar</button></td>}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    {b.movimientos.length > MOVIMIENTOS_VISIBLES && (
                      <div className="panel-body" style={{ paddingTop: 8 }}>
                        <button className="btn small secondary" type="button" onClick={() => setVerTodos({ ...verTodos, [b.id]: !verTodos[b.id] })}>
                          {verTodos[b.id] ? "Ver menos" : `Ver los ${b.movimientos.length} movimientos`}
                        </button>
                      </div>
                    )}
                  </Panel>
                )}
              </div>
            );
          })}
        </section>
      ))}

      <DrawerForm
        abierto={!!ingreso}
        titulo={`Registrar ingreso${ingreso ? ` a ${ingreso.nombre}` : ""}`}
        descripcion="Anota lo que llegó según la guía del proveedor."
        onCerrar={() => setIngreso(null)}
        onGuardar={guardarIngreso}
        guardando={guardando}
        textoGuardar="Registrar ingreso"
        error={errorForm}
      >
        <Seccion titulo="Ingreso">
          <Campo label="Fecha de llegada">
            <input type="date" value={formIngreso.fecha} max={hoyLocal()} onChange={(e) => setFormIngreso({ ...formIngreso, fecha: e.target.value })} required />
          </Campo>
          <Campo label="Tipo de alimento">
            <select value={formIngreso.fase} onChange={(e) => setFormIngreso({ ...formIngreso, fase: e.target.value })} required>
              {datos.fases.map((f) => <option key={f}>{f}</option>)}
            </select>
          </Campo>
          {enKilos ? (
            <Campo label="Kilos recibidos" ayuda={<button type="button" className="enlace" onClick={() => setEnKilos(false)}>Anotar en sacos</button>}>
              <input type="number" min="1" max="200000" step="0.1" inputMode="decimal" value={formIngreso.kg} onChange={(e) => setFormIngreso({ ...formIngreso, kg: valorCampo(e) })} required />
            </Campo>
          ) : (
            <Campo
              label={`Sacos recibidos (de ${num(ingreso?.kg_por_saco ?? 50)} kg)`}
              ayuda={<>
                {formIngreso.sacos !== "" ? `${num(Number(formIngreso.sacos) * (ingreso?.kg_por_saco ?? 50))} kg. ` : ""}
                <button type="button" className="enlace" onClick={() => setEnKilos(true)}>Anotar en kilos</button>
              </>}
            >
              <input type="number" min="1" max="5000" step="1" inputMode="numeric" value={formIngreso.sacos} onChange={(e) => setFormIngreso({ ...formIngreso, sacos: valorCampo(e) })} required />
            </Campo>
          )}
          <Campo label="Costo total (S/)" ayuda="Opcional, pero sin él no se puede calcular el costo del alimento de cada lote.">
            <input type="number" min="0" max="10000000" step="0.01" inputMode="decimal" value={formIngreso.costo} onChange={(e) => setFormIngreso({ ...formIngreso, costo: valorCampo(e) })} />
          </Campo>
        </Seccion>
        <Seccion titulo="Proveedor (opcional)">
          <Campo label="Proveedor o molino">
            <input value={formIngreso.proveedor} maxLength={120} onChange={(e) => setFormIngreso({ ...formIngreso, proveedor: e.target.value })} placeholder="Ej. Molino del Sur" />
          </Campo>
          <Campo label="N.º de guía">
            <input value={formIngreso.guia} maxLength={40} onChange={(e) => setFormIngreso({ ...formIngreso, guia: e.target.value })} placeholder="Ej. EG01-000425" />
          </Campo>
        </Seccion>
      </DrawerForm>

      <DrawerForm
        abierto={!!conteo}
        titulo={`Contar sacos${conteo ? ` de ${conteo.nombre}` : ""}`}
        descripcion="Cuenta los sacos que hay de verdad. Si no coincide con el sistema, la diferencia queda como ajuste (merma o sobrante). Deja vacío lo que no contaste."
        onCerrar={() => setConteo(null)}
        onGuardar={guardarConteo}
        guardando={guardando}
        textoGuardar="Guardar conteo"
        error={errorForm}
      >
        <Seccion titulo="Conteo">
          <Campo label="Fecha del conteo">
            <input type="date" value={formConteo.fecha} max={hoyLocal()} onChange={(e) => setFormConteo({ ...formConteo, fecha: e.target.value })} required />
          </Campo>
          {conteo && datos.fases.map((fase) => {
            const sistema = conteo.por_fase.find((f) => f.fase === fase);
            const valor = formConteo.sacos[fase] ?? "";
            const diferencia = valor !== "" && sistema ? Number(valor) * conteo.kg_por_saco - sistema.existencias_kg : null;
            return (
              <Campo
                key={fase}
                label={`${fase} (sacos)`}
                ayuda={sistema
                  ? `El sistema dice ${num(sistema.sacos ?? 0, 1)} sacos.${diferencia != null && Math.abs(diferencia) >= 0.1 ? ` Diferencia: ${diferencia > 0 ? "+" : ""}${num(diferencia)} kg.` : ""}`
                  : "El sistema no tiene de este tipo."}
              >
                <input type="number" min="0" max="5000" step="0.5" inputMode="decimal" value={valor}
                  onChange={(e) => setFormConteo({ ...formConteo, sacos: { ...formConteo.sacos, [fase]: valorCampo(e) } })} />
              </Campo>
            );
          })}
          <Campo label="Observación" ancho ayuda="Opcional. Por ejemplo: sacos rotos por roedores, humedad.">
            <input value={formConteo.detalle} maxLength={300} onChange={(e) => setFormConteo({ ...formConteo, detalle: e.target.value })} />
          </Campo>
        </Seccion>
      </DrawerForm>

      <DrawerForm
        abierto={!!edicion}
        titulo={edicion?.bodega ? `Editar ${edicion.bodega.nombre}` : "Nueva bodega"}
        descripcion="Un almacén donde se guardan sacos de alimento. Marca los galpones que sacan de aquí."
        onCerrar={() => setEdicion(null)}
        onGuardar={guardarBodega}
        guardando={guardando}
        textoGuardar={edicion?.bodega ? "Guardar cambios" : "Crear bodega"}
        error={errorForm}
      >
        <Seccion titulo="Bodega">
          <Campo label="Nombre">
            <input value={formBodega.nombre} minLength={2} maxLength={80} onChange={(e) => setFormBodega({ ...formBodega, nombre: e.target.value })} placeholder="Ej. Almacén junto al galpón 2" required />
          </Campo>
          <Campo label="Kilos por saco" ayuda="Lo habitual es 50 kg. Se usa para pasar sacos a kilos.">
            <input type="number" min="1" max="100" step="0.5" value={formBodega.kg_por_saco} onChange={(e) => setFormBodega({ ...formBodega, kg_por_saco: valorCampo(e) })} required />
          </Campo>
          <Campo label="Capacidad (kg)" ayuda="Opcional.">
            <input type="number" min="1" max="1000000" value={formBodega.capacidad} onChange={(e) => setFormBodega({ ...formBodega, capacidad: valorCampo(e) })} />
          </Campo>
          {edicion?.bodega && (
            <label className="correo-interruptor campo ancho">
              <input type="checkbox" checked={formBodega.activa} onChange={(e) => setFormBodega({ ...formBodega, activa: e.target.checked })} />
              <span>Bodega en uso</span>
            </label>
          )}
        </Seccion>
        {edicion && (
          <Seccion titulo="Galpones que sacan de aquí">
            <div className="campo ancho">
              <div className="opciones-check">
                {(datos.granjas.find((x) => x.id === edicion.granjaId)?.galpones ?? []).map((gp) => {
                  const marcado = formBodega.galpones.includes(gp.id);
                  const otra = datos.granjas.find((x) => x.id === edicion.granjaId)?.bodegas.find((b) => b.id !== edicion.bodega?.id && b.galpones.some((x) => x.id === gp.id));
                  return (
                    <label key={gp.id} className={marcado ? "opcion-check marcada" : "opcion-check"}>
                      <input type="checkbox" checked={marcado}
                        onChange={() => setFormBodega({ ...formBodega, galpones: marcado ? formBodega.galpones.filter((x) => x !== gp.id) : [...formBodega.galpones, gp.id] })} />
                      <span><b>{gp.nombre}</b>{otra && <small>{marcado ? `deja de sacar de ${otra.nombre}` : `hoy saca de ${otra.nombre}`}</small>}</span>
                    </label>
                  );
                })}
              </div>
              <small className="campo-ayuda">Un galpón sin bodega marcada saca de la primera bodega de la granja.</small>
            </div>
          </Seccion>
        )}
      </DrawerForm>
    </>
  );
}
