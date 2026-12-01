import { useEffect, useState } from "react";
import { api, fecha, hoyLocal, num } from "../api";
import { useAuth } from "../auth";
import { Campo, Drawer, DrawerForm, Estado, Icon, PageHeader, Panel, Seccion, Vacio, mensajeError, useToast } from "../components/ui";
import { valorCampo } from "../textos";

type Salida = { id: number; fecha: string; cantidad: number; motivo: string; tratamiento: { id: number; galpon: string; inicio: string } | null };
type Ingreso = {
  id: number; medicamento: string; lote_fabricante: string; vencimiento: string; dias_para_vencer: number; cantidad: number; unidad: string;
  existencias: number; proveedor: string; registro_senasa: string; documento: string; fecha_ingreso: string;
  estado: "VIGENTE" | "POR_VENCER" | "VENCIDO" | "AGOTADO"; antibiotico: { grupo: string; ameg: string } | null; salidas: Salida[];
};
type Datos = {
  dias_aviso: number; unidades: string[]; medicamentos: string[]; ingresos: Ingreso[]; resumen: { vencidos: number; por_vencer: number };
  tratamientos: { id: number; medicamento: string; galpon: string; inicio: string; estado: string }[];
};

const ESTADO: Record<Ingreso["estado"], { valor: string; texto: string }> = {
  VIGENTE: { valor: "VALIDADA", texto: "Vigente" },
  POR_VENCER: { valor: "PENDIENTE", texto: "Por vencer" },
  VENCIDO: { valor: "FALLIDA", texto: "Vencido" },
  AGOTADO: { valor: "CERRADO", texto: "Agotado" },
};
const INGRESO_VACIO = { medicamento: "", lote_fabricante: "", vencimiento: "", cantidad: "", unidad: "frascos", proveedor: "", registro_senasa: "", documento: "", fecha_ingreso: "" };

export default function Medicamentos() {
  const { usuario } = useAuth();
  const avisar = useToast();
  const [datos, setDatos] = useState<Datos | null>(null);
  const [error, setError] = useState("");
  const [nuevo, setNuevo] = useState(false);
  const [form, setForm] = useState(INGRESO_VACIO);
  const [usando, setUsando] = useState<Ingreso | null>(null);
  const [salida, setSalida] = useState({ fecha: "", cantidad: "", tratamiento_id: "", motivo: "" });
  const [detalle, setDetalle] = useState<Ingreso | null>(null);
  const [verAgotados, setVerAgotados] = useState(false);
  const [guardando, setGuardando] = useState(false);
  const [errorForm, setErrorForm] = useState("");
  const esGestor = usuario?.rol === "PRODUCTOR" || usuario?.rol === "ADMIN";

  useEffect(() => {
    api<Datos>("/medicamentos").then(setDatos).catch((err) => setError(mensajeError(err)));
  }, []);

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

  async function quitar(i: Ingreso) {
    if (!window.confirm(`¿Quitar el lote ${i.lote_fabricante} de ${i.medicamento} del libro?`)) return;
    try {
      setDatos(await api<Datos>(`/medicamentos/ingresos/${i.id}`, { method: "DELETE" }));
    } catch (err) {
      avisar(mensajeError(err, "No se quitó"));
    }
  }

  if (!datos) return <p className="muted">{error || "Cargando el libro de medicamentos…"}</p>;
  const visibles = datos.ingresos.filter((i) => verAgotados || i.estado !== "AGOTADO");
  const agotados = datos.ingresos.length - datos.ingresos.filter((i) => i.estado !== "AGOTADO").length;
  const setF = (k: keyof typeof INGRESO_VACIO) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm({ ...form, [k]: valorCampo(e as React.ChangeEvent<HTMLInputElement>) });
  const tratamientosDe = (m: string) => datos.tratamientos.filter((t) => t.medicamento === m);

  return (
    <>
      <PageHeader
        titulo="Libro de medicamentos"
        descripcion="Lo que entra al almacén de la granja y en qué se usa: lote del fabricante, vencimiento, existencias y el lote de pollos que lo recibió."
        acciones={<button className="btn primario" type="button" onClick={() => { setForm({ ...INGRESO_VACIO, medicamento: datos.medicamentos[0], fecha_ingreso: hoyLocal() }); setErrorForm(""); setNuevo(true); }}><Icon name="mas" /> Registrar ingreso</button>}
      />

      {(datos.resumen.vencidos > 0 || datos.resumen.por_vencer > 0) && (
        <div className={datos.resumen.vencidos ? "aviso riesgo" : "aviso alerta"}>
          <Icon name="aviso" />
          <span>
            {datos.resumen.vencidos > 0 && <><b>{datos.resumen.vencidos} lote(s) vencido(s)</b> con existencias: retíralos y regístralos como descarte. </>}
            {datos.resumen.por_vencer > 0 && <><b>{datos.resumen.por_vencer}</b> vence(n) en menos de {datos.dias_aviso} días: úsalos primero.</>}
          </span>
        </div>
      )}

      <Panel
        sinPadding
        acciones={agotados > 0 && <button className="btn small secondary" type="button" onClick={() => setVerAgotados(!verAgotados)}>{verAgotados ? "Ocultar agotados" : `Ver agotados (${agotados})`}</button>}
        titulo="Almacén"
        descripcion="Ordenado por vencimiento: lo que vence primero, arriba."
      >
        {visibles.length === 0 ? (
          <Vacio icono="sanidad" titulo="Sin medicamentos en el almacén" texto="Registra cada producto que llega con su lote y vencimiento, tal como figura en el envase." />
        ) : (
          <div className="tabla-wrap">
            <table>
              <thead><tr><th>Medicamento</th><th>Lote del fabricante</th><th>Vence</th><th className="num">Existencias</th><th>Estado</th><th /></tr></thead>
              <tbody>
                {visibles.map((i) => (
                  <tr key={i.id} className="clicable" onClick={() => setDetalle(i)}>
                    <td className="celda-principal"><strong>{i.medicamento}</strong><small>{i.antibiotico ? `${i.antibiotico.grupo} · AMEG ${i.antibiotico.ameg}` : "No es antibiótico"}{i.proveedor ? ` · ${i.proveedor}` : ""}</small></td>
                    <td className="celda-principal"><strong>{i.lote_fabricante}</strong>{i.registro_senasa && <small>Reg. SENASA {i.registro_senasa}</small>}</td>
                    <td className="celda-principal"><strong>{fecha(i.vencimiento)}</strong><small>{i.dias_para_vencer < 0 ? `hace ${-i.dias_para_vencer} días` : `en ${i.dias_para_vencer} días`}</small></td>
                    <td className="num">{num(i.existencias, 2)} {i.unidad}<small className="muted"> de {num(i.cantidad, 2)}</small></td>
                    <td><Estado valor={ESTADO[i.estado].valor} texto={ESTADO[i.estado].texto} /></td>
                    <td style={{ whiteSpace: "nowrap", textAlign: "right" }} onClick={(e) => e.stopPropagation()}>
                      {i.existencias > 0 && (
                        <button className="btn small secondary" type="button" onClick={() => {
                          setSalida({ fecha: hoyLocal(), cantidad: "", tratamiento_id: String(tratamientosDe(i.medicamento)[0]?.id ?? ""), motivo: i.estado === "VENCIDO" ? "Descarte por vencimiento" : "" });
                          setErrorForm("");
                          setUsando(i);
                        }}>{i.estado === "VENCIDO" ? "Descartar" : "Registrar uso"}</button>
                      )}{" "}
                      {esGestor && i.salidas.length === 0 && <button className="btn small secondary" type="button" onClick={() => quitar(i)}>Quitar</button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      <DrawerForm
        abierto={nuevo}
        titulo="Registrar ingreso al almacén"
        descripcion="Copia los datos del envase y de la guía o factura."
        onCerrar={() => setNuevo(false)}
        onGuardar={() => guardar(api<Datos>("/medicamentos/ingresos", { method: "POST", body: JSON.stringify({ ...form, cantidad: Number(form.cantidad) }) }), "Ingreso registrado en el libro.", () => setNuevo(false))}
        guardando={guardando}
        textoGuardar="Registrar ingreso"
        error={errorForm}
      >
        <Seccion titulo="Producto">
          <Campo label="Medicamento" ancho>
            <select value={form.medicamento} onChange={setF("medicamento")}>{datos.medicamentos.map((m) => <option key={m}>{m}</option>)}</select>
          </Campo>
          <Campo label="Lote del fabricante"><input value={form.lote_fabricante} maxLength={60} required onChange={setF("lote_fabricante")} placeholder="Como figura en el envase" /></Campo>
          <Campo label="Vencimiento"><input type="date" value={form.vencimiento} min={form.fecha_ingreso} required onChange={setF("vencimiento")} /></Campo>
          <Campo label="Cantidad"><input type="number" min="0.01" step="0.01" value={form.cantidad} required onChange={setF("cantidad")} /></Campo>
          <Campo label="Unidad">
            <select value={form.unidad} onChange={setF("unidad")}>{datos.unidades.map((u) => <option key={u}>{u}</option>)}</select>
          </Campo>
          <Campo label="Registro SENASA (opcional)"><input value={form.registro_senasa} maxLength={40} onChange={setF("registro_senasa")} placeholder="Ej. F.05.20.N.0123" /></Campo>
        </Seccion>
        <Seccion titulo="Compra">
          <Campo label="Fecha de ingreso"><input type="date" value={form.fecha_ingreso} max={hoyLocal()} required onChange={setF("fecha_ingreso")} /></Campo>
          <Campo label="Guía o factura (opcional)"><input value={form.documento} maxLength={40} onChange={setF("documento")} /></Campo>
          <Campo label="Proveedor (opcional)" ancho><input value={form.proveedor} maxLength={120} onChange={setF("proveedor")} /></Campo>
        </Seccion>
      </DrawerForm>

      <DrawerForm
        abierto={usando !== null}
        titulo={usando?.estado === "VENCIDO" ? "Descartar producto vencido" : "Registrar uso"}
        descripcion={usando ? `${usando.medicamento} · lote ${usando.lote_fabricante} · quedan ${num(usando.existencias, 2)} ${usando.unidad}` : undefined}
        onCerrar={() => setUsando(null)}
        onGuardar={() => usando && guardar(api<Datos>(`/medicamentos/ingresos/${usando.id}/salidas`, {
          method: "POST",
          body: JSON.stringify({ fecha: salida.fecha, cantidad: Number(salida.cantidad), tratamiento_id: salida.tratamiento_id ? Number(salida.tratamiento_id) : null, motivo: salida.motivo }),
        }), "Salida registrada.", () => setUsando(null))}
        guardando={guardando}
        textoGuardar="Guardar"
        error={errorForm}
      >
        <Seccion titulo="Salida">
          <Campo label="Fecha"><input type="date" value={salida.fecha} min={usando?.fecha_ingreso} max={hoyLocal()} onChange={(e) => setSalida({ ...salida, fecha: e.target.value })} required /></Campo>
          <Campo label={`Cantidad (${usando?.unidad ?? ""})`}><input type="number" min="0.01" step="0.01" max={usando?.existencias} value={salida.cantidad} onChange={(e) => setSalida({ ...salida, cantidad: e.target.value })} required /></Campo>
          {usando && usando.estado !== "VENCIDO" && (
            <Campo label="Tratamiento" ancho ayuda="Liga el uso a un tratamiento para saber qué lote del fármaco recibió cada lote de pollos.">
              <select value={salida.tratamiento_id} onChange={(e) => setSalida({ ...salida, tratamiento_id: e.target.value })}>
                <option value="">Sin tratamiento (descarte, devolución…)</option>
                {tratamientosDe(usando.medicamento).map((t) => <option key={t.id} value={t.id}>{t.galpon} · desde el {fecha(t.inicio)}</option>)}
              </select>
            </Campo>
          )}
          {!salida.tratamiento_id && (
            <Campo label="Motivo" ancho><input value={salida.motivo} maxLength={200} onChange={(e) => setSalida({ ...salida, motivo: e.target.value })} placeholder="Ej. Descarte por rotura del frasco" required /></Campo>
          )}
        </Seccion>
      </DrawerForm>

      <Drawer abierto={detalle !== null} titulo={detalle ? `${detalle.medicamento} · ${detalle.lote_fabricante}` : ""} descripcion={detalle ? `Ingresó el ${fecha(detalle.fecha_ingreso)}${detalle.documento ? ` (${detalle.documento})` : ""} · vence el ${fecha(detalle.vencimiento)}` : undefined} onCerrar={() => setDetalle(null)}>
        {detalle && (
          <div className="visita-detalle">
            <div className="prediccion">
              <div><span>Ingresó</span><strong>{num(detalle.cantidad, 2)} {detalle.unidad}</strong><small>{detalle.proveedor || "—"}</small></div>
              <div><span>Quedan</span><strong>{num(detalle.existencias, 2)} {detalle.unidad}</strong><small>{ESTADO[detalle.estado].texto}</small></div>
            </div>
            <h3>Movimientos</h3>
            {detalle.salidas.length === 0 ? <p className="muted">Todavía no se usó.</p> : (
              <table>
                <thead><tr><th>Fecha</th><th className="num">Cantidad</th><th>Destino</th></tr></thead>
                <tbody>
                  {detalle.salidas.map((s) => (
                    <tr key={s.id}>
                      <td>{fecha(s.fecha)}</td>
                      <td className="num">{num(s.cantidad, 2)} {detalle.unidad}</td>
                      <td>{s.tratamiento ? `Tratamiento · ${s.tratamiento.galpon} desde el ${fecha(s.tratamiento.inicio)}` : s.motivo}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        )}
      </Drawer>
    </>
  );
}
