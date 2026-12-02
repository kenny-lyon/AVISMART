import { useEffect, useState } from "react";
import { api, fecha, hoyLocal, num, type Inventario } from "../api";
import { useAuth } from "../auth";
import { Campo, DrawerForm, Icon, Panel, Seccion, Vacio, mensajeError, useToast } from "./ui";
import { valorCampo } from "../textos";

const VACIA = { fecha: "", fase: "", kg: "", costo: "", proveedor: "", guia: "" };

/** Entregas de alimento del lote y cuánto queda: entregas menos lo que anota el registro diario. */
export default function InventarioAlimento({ loteId, faseActual, fechaIngreso }: { loteId: number; faseActual?: string; fechaIngreso: string }) {
  const { usuario } = useAuth();
  const avisar = useToast();
  const [datos, setDatos] = useState<Inventario | null>(null);
  const [abierto, setAbierto] = useState(false);
  const [form, setForm] = useState(VACIA);
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Inventario>(`/lotes/${loteId}/inventario`).then(setDatos).catch((err) => setError(mensajeError(err)));
  }, [loteId]);

  const recibe = datos?.activo && (usuario?.rol === "PRODUCTOR" || usuario?.rol === "OPERARIO");
  const borra = datos?.activo && (usuario?.rol === "PRODUCTOR");

  function nueva() {
    setForm({ ...VACIA, fecha: hoyLocal(), fase: faseActual ?? datos?.fases[0] ?? "" });
    setError("");
    setAbierto(true);
  }

  async function guardar() {
    setError("");
    setGuardando(true);
    try {
      setDatos(await api<Inventario>(`/lotes/${loteId}/inventario/entregas`, {
        method: "POST",
        body: JSON.stringify({
          fecha: form.fecha, fase: form.fase, kg: Number(form.kg), costo_total: form.costo === "" ? null : Number(form.costo),
          proveedor: form.proveedor, guia: form.guia,
        }),
      }));
      setAbierto(false);
      avisar("Entrega registrada. El inventario se actualizó.");
    } catch (err) {
      setError(mensajeError(err, "No se registró la entrega"));
    } finally {
      setGuardando(false);
    }
  }

  async function pasarSobrante() {
    try {
      setDatos(await api<Inventario>(`/lotes/${loteId}/inventario/sobrante`, { method: "POST" }));
      avisar("El alimento del lote anterior quedó en el inventario de este lote.");
    } catch (err) {
      avisar(mensajeError(err, "No se pasó el alimento"), "riesgo");
    }
  }

  async function quitar(id: number) {
    if (!window.confirm("Se quitará esta entrega y el inventario se recalculará. ¿Continuar?")) return;
    try {
      setDatos(await api<Inventario>(`/inventario/entregas/${id}`, { method: "DELETE" }));
      avisar("Entrega quitada.");
    } catch (err) {
      avisar(mensajeError(err, "No se quitó la entrega"));
    }
  }

  if (!datos) return error ? <p className="muted">{error}</p> : null;
  const r = datos.resumen;
  const poco = r?.alcanza_dias != null && r.alcanza_dias < r.dias_aviso;
  const set = (k: keyof typeof VACIA) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm({ ...form, [k]: valorCampo(e as React.ChangeEvent<HTMLInputElement>) });

  return (
    <>
      <Panel
        titulo="Inventario de alimento"
        descripcion="Lo que llegó a la granja menos lo que se anota cada día en el registro."
        acciones={recibe && <button className="btn primario small" type="button" onClick={nueva}><Icon name="mas" size={15} /> Registrar entrega</button>}
      >
        {datos.sobrante && recibe && (
          <div className="aviso info pendientes-fila" style={{ marginBottom: 12 }}>
            <Icon name="alimento" />
            <span>
              Del lote anterior de este galpón ({datos.sobrante.lote}) quedaron <b>{num(datos.sobrante.kg)} kg</b> de alimento
              ({datos.sobrante.por_fase.map((f) => `${f.fase} ${num(f.kg)} kg`).join(", ")}). Si sigue en el galpón, pásalo a este lote: entra sin costo, porque ya se pagó en la campaña anterior.
            </span>
            <button className="btn small" type="button" onClick={pasarSobrante}>Pasar a este lote</button>
          </div>
        )}
        {!r ? (
          <Vacio icono="alimento" titulo="Sin entregas registradas" texto="Registra cada entrega de alimento con su guía: así sabrás cuántos días te alcanza y cuándo pedir." />
        ) : (
          <>
            {poco && (
              <div className="aviso riesgo" style={{ marginBottom: 12 }}>
                <Icon name="aviso" />
                <span>{r.existencias_kg <= 0 ? "El consumo anotado ya supera las entregas: registra la entrega que falta o haz el pedido." : <>Alcanza para <b>{num(r.alcanza_dias!, 1)} días</b>. Haz el pedido de alimento.</>}</span>
              </div>
            )}
            <div className="prediccion">
              <div className={poco ? "bajo" : "bien"}>
                {r.existencias_kg < 0 ? (
                  <>
                    <span>Sin entrega registrada</span>
                    <strong>{num(-r.existencias_kg)} kg</strong>
                    <small>se anotó más consumo que lo recibido: falta registrar una entrega</small>
                  </>
                ) : (
                  <>
                    <span>Quedan</span>
                    <strong>{num(r.existencias_kg)} kg</strong>
                    <small>{num(r.recibido_kg)} kg recibidos · {num(r.consumido_kg)} kg consumidos</small>
                  </>
                )}
              </div>
              <div className={poco ? "bajo" : ""}>
                <span>Alcanza para</span>
                <strong>{r.alcanza_dias != null ? `${num(r.alcanza_dias, 1)} días` : "—"}</strong>
                <small>{r.consumo_diario_kg ? `al ritmo de ${num(r.consumo_diario_kg)} kg por día` : "falta un registro del día"}</small>
              </div>
              <div>
                <span>Costo de las entregas</span>
                <strong>{r.costo_total != null ? `S/ ${num(r.costo_total, 2)}` : "—"}</strong>
                <small>{r.entregas_sin_costo ? `${r.entregas_sin_costo} entrega(s) sin costo` : "se propone al cerrar el lote"}</small>
              </div>
            </div>
            <div className="tabla-wrap" style={{ marginTop: 14 }}>
              <table>
                <thead><tr><th>Tipo de alimento</th><th className="num">Recibido (kg)</th><th className="num">Consumido (kg)</th><th className="num">Quedan (kg)</th></tr></thead>
                <tbody>
                  {r.por_fase.map((f) => (
                    <tr key={f.fase} className={f.fase === faseActual ? "fila-actual" : undefined}>
                      <td>{f.fase}{f.fase === faseActual && <span className="muted"> · actual</span>}</td>
                      <td className="num">{num(f.recibido_kg)}</td>
                      <td className="num">{num(f.consumido_kg)}</td>
                      <td className="num">{f.existencias_kg < 0 ? <b style={{ color: "var(--riesgo)" }}>{num(f.existencias_kg)}</b> : num(f.existencias_kg)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="muted" style={{ margin: "8px 0 0", fontSize: 12.5 }}>
              El inventario cuenta desde la primera entrega ({fecha(r.desde)}). Un número negativo en un tipo indica que se anotó consumo de ese alimento sin su entrega.
            </p>
          </>
        )}
      </Panel>

      {datos.entregas.length > 0 && (
        <Panel titulo="Entregas" descripcion={`${datos.entregas.length} entrega(s) en este lote.`} sinPadding>
          <div className="tabla-wrap">
            <table>
              <thead><tr><th>Fecha</th><th>Tipo</th><th className="num">Kilos</th><th className="num">Costo (S/)</th><th>Proveedor · guía</th><th>Registró</th>{borra && <th />}</tr></thead>
              <tbody>
                {datos.entregas.map((e) => (
                  <tr key={e.id}>
                    <td>{fecha(e.fecha)}</td>
                    <td>{e.fase}</td>
                    <td className="num">{num(e.kg)}</td>
                    <td className="num">{e.costo_total != null ? num(e.costo_total, 2) : <span className="muted">—</span>}</td>
                    <td>{[e.proveedor, e.guia].filter(Boolean).join(" · ") || <span className="muted">—</span>}</td>
                    <td>{e.usuario}</td>
                    {borra && <td><button className="btn small secondary" type="button" onClick={() => quitar(e.id)}>Quitar</button></td>}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}

      <DrawerForm
        abierto={abierto}
        titulo="Registrar entrega de alimento"
        descripcion="Anota lo que llegó a la granja según la guía del proveedor."
        onCerrar={() => setAbierto(false)}
        onGuardar={guardar}
        guardando={guardando}
        textoGuardar="Registrar entrega"
        error={error}
      >
        <Seccion titulo="Entrega">
          <Campo label="Fecha de llegada">
            <input type="date" value={form.fecha} min={fechaIngreso} max={hoyLocal()} onChange={set("fecha")} required />
          </Campo>
          <Campo label="Tipo de alimento">
            <select value={form.fase} onChange={set("fase")} required>
              {datos.fases.map((f) => <option key={f}>{f}</option>)}
            </select>
          </Campo>
          <Campo label="Kilos recibidos" ayuda="Por ejemplo, 40 sacos de 50 kg = 2000 kg.">
            <input type="number" min="1" max="200000" step="0.1" inputMode="decimal" value={form.kg} onChange={set("kg")} required />
          </Campo>
          <Campo label="Costo total (S/)" ayuda="Opcional. Se suma al costo de alimento al cerrar el lote.">
            <input type="number" min="0" max="10000000" step="0.01" inputMode="decimal" value={form.costo} onChange={set("costo")} />
          </Campo>
        </Seccion>
        <Seccion titulo="Proveedor (opcional)">
          <Campo label="Proveedor o molino">
            <input value={form.proveedor} maxLength={120} onChange={set("proveedor")} placeholder="Ej. Molino del Sur" />
          </Campo>
          <Campo label="N.º de guía">
            <input value={form.guia} maxLength={40} onChange={set("guia")} placeholder="Ej. EG01-000425" />
          </Campo>
        </Seccion>
      </DrawerForm>
    </>
  );
}
