import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fecha, hoyLocal, num, type CostosLote } from "../api";
import CostosResumen from "../components/CostosResumen";
import { Campo, DrawerForm, Icon, PageHeader, Panel, Seccion, Vacio, mensajeError, useToast } from "../components/ui";
import { useLote } from "../lote";
import { valorCampo } from "../textos";

const VACIO = { fecha: "", categoria: "", monto: "", detalle: "" };

/** Costos del lote durante la campaña: solo el productor. */
export default function Costos() {
  const { loteId, resumen } = useLote();
  const avisar = useToast();
  const [costos, setCostos] = useState<CostosLote | null>(null);
  const [error, setError] = useState("");
  const [abierto, setAbierto] = useState(false);
  const [form, setForm] = useState(VACIO);
  const [guardando, setGuardando] = useState(false);
  const [errorForm, setErrorForm] = useState("");
  const lote = resumen?.lotes.find((l) => l.id === loteId);
  const activo = lote?.estado === "ACTIVO";

  useEffect(() => {
    setCostos(null);
    if (loteId) api<CostosLote>(`/lotes/${loteId}/costos`).then(setCostos).catch((err) => setError(mensajeError(err)));
  }, [loteId]);

  function nuevo() {
    setForm({ ...VACIO, fecha: hoyLocal(), categoria: costos?.categorias[0]?.codigo ?? "" });
    setErrorForm("");
    setAbierto(true);
  }

  async function guardar() {
    setErrorForm("");
    setGuardando(true);
    try {
      setCostos(await api<CostosLote>(`/lotes/${loteId}/gastos`, {
        method: "POST",
        body: JSON.stringify({ fecha: form.fecha, categoria: form.categoria, monto: Number(form.monto), detalle: form.detalle }),
      }));
      setAbierto(false);
      avisar("Gasto registrado. El costo del lote se actualizó.");
    } catch (err) {
      setErrorForm(mensajeError(err, "No se registró el gasto"));
    } finally {
      setGuardando(false);
    }
  }

  async function quitar(id: number) {
    if (!window.confirm("Se quitará este gasto del lote. ¿Continuar?")) return;
    try {
      setCostos(await api<CostosLote>(`/gastos/${id}`, { method: "DELETE" }));
      avisar("Gasto quitado.");
    } catch (err) {
      avisar(mensajeError(err, "No se quitó el gasto"), "riesgo");
    }
  }

  if (!costos) return <p className="muted">{error || "Calculando los costos del lote…"}</p>;
  const c = costos;

  return (
    <>
      <PageHeader
        eyebrow={lote ? `${lote.galpon} · ${lote.linea}` : undefined}
        titulo="Costos del lote"
        descripcion="Cuánto lleva gastado la campaña y cuánto cuesta cada kilo de pollo. Solo lo ve el productor."
        acciones={activo && <button className="btn primario" type="button" onClick={nuevo}><Icon name="mas" /> Registrar gasto</button>}
      />

      {c.faltan.length > 0 && (
        <div className="aviso alerta">
          <Icon name="aviso" />
          <span>Para que el costo sea completo falta: {c.faltan.join("; ")}.</span>
        </div>
      )}

      <Panel titulo="Resumen" descripcion={`Día ${c.dia_vida} de la campaña`}>
        <CostosResumen costos={c} />
      </Panel>

      <div>
        <Panel titulo="De dónde sale el costo">
          <dl className="costos-desglose">
            <div><dt>Pollitos</dt><dd>{c.pollitos != null ? `S/ ${num(c.pollitos, 2)}` : "sin precio"}</dd></div>
            <div>
              <dt>Alimento consumido ({num(c.alimento.kg)} kg{c.alimento.precio_kg ? ` a S/ ${num(c.alimento.precio_kg, 2)}` : ""})</dt>
              <dd>{c.alimento.costo != null ? `S/ ${num(c.alimento.costo, 2)}` : "sin precio"}</dd>
            </div>
            {c.por_categoria.map((g) => (
              <div key={g.codigo}><dt>{g.nombre}</dt><dd>S/ {num(g.monto, 2)}</dd></div>
            ))}
            <div><dt>Total</dt><dd>S/ {num(c.total, 2)}</dd></div>
          </dl>
          <p className="muted" style={{ margin: "10px 0 0", fontSize: 12.5 }}>
            El alimento se cuenta por lo que comió el lote, al costo promedio de compra de la <Link to="/bodega">bodega</Link>. Lo que sigue en la bodega
            todavía no es costo de este lote.
          </p>
        </Panel>

        <Panel titulo="Gastos anotados" descripcion={c.gastos.length ? `${c.gastos.length} gasto(s)` : "Sanidad, gas, cama, sueldos, luz y otros"} sinPadding>
          {c.gastos.length === 0 ? (
            <Vacio icono="registro" titulo="Sin gastos" texto="Anota los gastos de la campaña: vacunas, gas de criadoras, cama, sueldo del operario, honorarios del veterinario…" />
          ) : (
            <div className="tabla-wrap">
              <table>
                <thead><tr><th>Fecha</th><th>Gasto</th><th className="num">Monto (S/)</th>{activo && <th />}</tr></thead>
                <tbody>
                  {c.gastos.map((g) => (
                    <tr key={g.id}>
                      <td>{fecha(g.fecha)}</td>
                      <td className="celda-principal"><strong>{g.categoria_nombre}</strong>{g.detalle && <small>{g.detalle}</small>}</td>
                      <td className="num">{num(g.monto, 2)}</td>
                      {activo && <td><button className="btn small secondary" type="button" onClick={() => quitar(g.id)}>Quitar</button></td>}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>
      </div>

      <DrawerForm
        abierto={abierto}
        titulo="Registrar gasto"
        descripcion="Un gasto de esta campaña. El pollito y el alimento ya se cuentan solos."
        onCerrar={() => setAbierto(false)}
        onGuardar={guardar}
        guardando={guardando}
        textoGuardar="Registrar gasto"
        error={errorForm}
      >
        <Seccion titulo="Gasto">
          <Campo label="Fecha">
            <input type="date" value={form.fecha} max={hoyLocal()} onChange={(e) => setForm({ ...form, fecha: e.target.value })} required />
          </Campo>
          <Campo label="Tipo de gasto">
            <select value={form.categoria} onChange={(e) => setForm({ ...form, categoria: e.target.value })} required>
              {c.categorias.map((x) => <option key={x.codigo} value={x.codigo}>{x.nombre}</option>)}
            </select>
          </Campo>
          <Campo label="Monto (S/)">
            <input type="number" min="0.01" max="1000000" step="0.01" inputMode="decimal" value={form.monto} onChange={(e) => setForm({ ...form, monto: valorCampo(e) })} required />
          </Campo>
          <Campo label="Detalle" ayuda="Opcional. Por ejemplo: 4 balones de gas, sueldo de noviembre.">
            <input value={form.detalle} maxLength={200} onChange={(e) => setForm({ ...form, detalle: e.target.value })} />
          </Campo>
        </Seccion>
      </DrawerForm>
    </>
  );
}
