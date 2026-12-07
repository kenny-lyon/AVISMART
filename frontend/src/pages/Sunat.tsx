import { useEffect, useState } from "react";
import { api, descargar, fecha, hoyLocal, num } from "../api";
import { Campo, DrawerForm, Icon, PageHeader, Panel, Seccion, Tabs, Vacio, mensajeError, useToast } from "../components/ui";
import { useLote } from "../lote";

type Comprobante = {
  id: number; tipo: string; tipo_nombre: string; serie: string; numero: string; fecha_emision: string;
  doc_tipo: string; doc_numero: string; razon_social: string; igv: string; igv_nombre: string;
};
type Operacion = {
  origen: string; origen_id: number; clase: string; fecha: string; fecha_registro: string; lugar: string; contraparte: string;
  concepto: string; total: number; base: number | null; igv: number | null; no_gravado: number | null; comprobante: Comprobante | null;
};
type Totales = { operaciones: number; con_comprobante: number; total: number; base: number; igv: number; no_gravado: number; sin_comprobante: number };
type Datos = {
  mes: string; meses: string[]; empresa: string; ruc: string | null; compras: Operacion[]; ventas: Operacion[];
  totales: { compras: Totales; ventas: Totales }; tipos: Record<string, string>; tipos_venta: string[]; igv: Record<string, string>; tasa_igv: number;
};

const ORIGENES: Record<string, string> = { POLLITOS: "Pollitos", ALIMENTO: "Alimento", GASTO: "Gasto del lote", VENTA: "Venta" };
const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
const nombreMes = (m: string) => `${MESES[Number(m.slice(5, 7)) - 1]} ${m.slice(0, 4)}`;
const soles = (v: number | null | undefined) => (v == null ? "—" : `S/ ${num(v, 2)}`);
const VACIO = { tipo: "01", serie: "", numero: "", fecha_emision: "", doc_numero: "", razon_social: "", igv: "GRAVADO" };

/** Comprobantes de compras y ventas y reporte mensual para SUNAT: solo el productor. */
export default function Sunat() {
  const { recargar } = useLote();
  const avisar = useToast();
  const [mes, setMes] = useState(hoyLocal().slice(0, 7));
  const [datos, setDatos] = useState<Datos | null>(null);
  const [error, setError] = useState("");
  const [vista, setVista] = useState("COMPRAS");
  const [ruc, setRuc] = useState("");
  const [editandoRuc, setEditandoRuc] = useState(false);
  const [operacion, setOperacion] = useState<Operacion | null>(null);
  const [form, setForm] = useState(VACIO);
  const [errorForm, setErrorForm] = useState("");
  const [guardando, setGuardando] = useState(false);
  const [bajando, setBajando] = useState(false);

  async function cargar(m = mes) {
    try {
      const d = await api<Datos>(`/sunat?mes=${m}`);
      setDatos(d);
      setRuc(d.ruc ?? "");
      setError("");
    } catch (err) {
      setError(mensajeError(err, "No se pudieron cargar las operaciones"));
    }
  }
  useEffect(() => { cargar(mes); }, [mes]); // eslint-disable-line react-hooks/exhaustive-deps

  async function guardarRuc() {
    try {
      await api("/organizacion/ruc", { method: "PUT", body: JSON.stringify({ ruc }) });
      setEditandoRuc(false);
      avisar(ruc ? "RUC guardado." : "RUC quitado.");
      await Promise.all([cargar(), recargar()]);
    } catch (err) {
      avisar(mensajeError(err, "No se guardó el RUC"), "riesgo");
    }
  }

  function abrir(op: Operacion) {
    const c = op.comprobante;
    setForm(c ? { tipo: c.tipo, serie: c.serie, numero: c.numero, fecha_emision: c.fecha_emision, doc_numero: c.doc_numero, razon_social: c.razon_social, igv: c.igv }
      : { ...VACIO, fecha_emision: op.fecha, razon_social: op.contraparte });
    setErrorForm("");
    setOperacion(op);
  }

  async function guardar() {
    if (!operacion) return;
    setGuardando(true);
    setErrorForm("");
    try {
      await api("/sunat/comprobantes", { method: "PUT", body: JSON.stringify({ origen: operacion.origen, origen_id: operacion.origen_id, ...form }) });
      setOperacion(null);
      avisar("Comprobante anotado.");
      await cargar();
    } catch (err) {
      setErrorForm(mensajeError(err, "No se guardó el comprobante"));
    } finally {
      setGuardando(false);
    }
  }

  async function quitar() {
    if (!operacion?.comprobante || !window.confirm("Se quitará el comprobante de esta operación. ¿Continuar?")) return;
    try {
      await api(`/sunat/comprobantes/${operacion.comprobante.id}`, { method: "DELETE" });
      setOperacion(null);
      avisar("Comprobante quitado.");
      await cargar();
    } catch (err) {
      setErrorForm(mensajeError(err, "No se quitó el comprobante"));
    }
  }

  async function bajarReporte() {
    setBajando(true);
    try {
      await descargar(`/sunat/reporte.xlsx?mes=${mes}`, `avismart-sunat-${mes}.xlsx`);
    } catch (err) {
      avisar(mensajeError(err, "No se pudo descargar el reporte"), "riesgo");
    } finally {
      setBajando(false);
    }
  }

  if (!datos) return <p className="muted">{error || "Cargando compras y ventas…"}</p>;
  const lista = vista === "COMPRAS" ? datos.compras : datos.ventas;
  const t = vista === "COMPRAS" ? datos.totales.compras : datos.totales.ventas;
  const esVenta = operacion?.origen === "VENTA";
  const tipos = Object.entries(datos.tipos).filter(([codigo]) => !esVenta || datos.tipos_venta.includes(codigo));
  const total = operacion?.total ?? 0;
  const gravado = form.igv === "GRAVADO" && form.tipo !== "02";
  const base = gravado ? Math.round((total / (1 + datos.tasa_igv)) * 100) / 100 : total;
  const set = (k: keyof typeof VACIO) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm({ ...form, [k]: e.target.value });

  return (
    <>
      <PageHeader
        titulo="Compras y ventas (SUNAT)"
        descripcion="Anota el comprobante de cada compra y venta del lote; el reporte del mes queda listo para tu contador, en soles."
        acciones={
          <>
            <select aria-label="Mes" value={mes} onChange={(e) => setMes(e.target.value)}>
              {datos.meses.map((m) => <option key={m} value={m}>{nombreMes(m)}</option>)}
            </select>
            <button className="btn primario" type="button" onClick={bajarReporte} disabled={bajando}>
              <Icon name="descarga" /> {bajando ? "Preparando…" : "Reporte del mes (Excel)"}
            </button>
          </>
        }
      />

      <Panel titulo="Datos de la empresa" descripcion={datos.empresa}>
        {editandoRuc || !datos.ruc ? (
          <div className="fila-ruc">
            <Campo label="RUC de la empresa" ayuda="11 dígitos. Sale en el reporte para SUNAT y en el registro sanitario para SENASA.">
              <input value={ruc} inputMode="numeric" maxLength={11} onChange={(e) => setRuc(e.target.value.replace(/\D/g, ""))} placeholder="20xxxxxxxxx" />
            </Campo>
            <button className="btn" type="button" onClick={guardarRuc} disabled={ruc.length !== 11 && ruc !== ""}>Guardar RUC</button>
          </div>
        ) : (
          <p>RUC <strong>{datos.ruc}</strong> · <button className="link-button" type="button" onClick={() => setEditandoRuc(true)}>Cambiar</button></p>
        )}
      </Panel>

      <div className="kpis">
        {[
          ["Base imponible", t.base], ["IGV", t.igv], ["Exonerado o inafecto", t.no_gravado], ["Sin comprobante", t.sin_comprobante],
        ].map(([titulo, valor]) => (
          <article className="kpi" key={titulo as string}>
            <div>
              <span>{titulo} · {vista === "COMPRAS" ? "compras" : "ventas"}</span>
              <strong>{soles(valor as number)}</strong>
              {titulo === "Sin comprobante" && <em>{t.operaciones - t.con_comprobante} de {t.operaciones} operaciones</em>}
            </div>
          </article>
        ))}
      </div>

      <Panel sinPadding>
        <div className="barra-lista">
          <Tabs
            valor={vista}
            onCambio={setVista}
            items={[
              { id: "COMPRAS", label: "Compras", cantidad: datos.compras.length },
              { id: "VENTAS", label: "Ventas", cantidad: datos.ventas.length },
            ]}
          />
        </div>
        {lista.length === 0 ? (
          <Vacio icono="dinero" titulo={`Sin ${vista === "COMPRAS" ? "compras" : "ventas"} en ${nombreMes(mes)}`}
            texto={vista === "COMPRAS" ? "Las compras salen del precio del pollito, los ingresos de alimento a la bodega y los gastos del lote." : "Las ventas salen del cierre de cada lote."} />
        ) : (
          <div className="tabla-wrap">
            <table>
              <thead>
                <tr><th>Fecha</th><th>Operación</th><th>Comprobante</th><th>Base</th><th>IGV</th><th>Total</th><th /></tr>
              </thead>
              <tbody>
                {lista.map((o) => (
                  <tr key={`${o.origen}-${o.origen_id}`}>
                    <td>{fecha(o.fecha_registro)}</td>
                    <td className="celda-principal">
                      <strong>{o.concepto}</strong>
                      <small>{ORIGENES[o.origen]} · {o.lugar}</small>
                    </td>
                    <td className="celda-principal">
                      {o.comprobante ? (
                        <>
                          <strong>{o.comprobante.tipo_nombre} {o.comprobante.serie}-{o.comprobante.numero}</strong>
                          <small>{o.comprobante.razon_social || "Sin nombre"}{o.comprobante.doc_numero ? ` · ${o.comprobante.doc_numero}` : ""} · {o.comprobante.igv_nombre}</small>
                        </>
                      ) : <span className="causa-estado probable">Falta comprobante</span>}
                    </td>
                    <td className="num">{soles(o.base)}</td>
                    <td className="num">{soles(o.igv)}</td>
                    <td className="num">{soles(o.total)}</td>
                    <td className="acciones">
                      <button className="link-button" type="button" onClick={() => abrir(o)}>{o.comprobante ? "Editar" : "Anotar comprobante"}</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
      <p className="muted nota-pie">
        El reporte es un apoyo para el contador: no emite comprobantes electrónicos ni reemplaza los registros electrónicos ni la declaración ante SUNAT.
        Si una venta o compra está exonerada del IGV, confírmalo con tu contador.
      </p>

      <DrawerForm
        abierto={operacion !== null}
        titulo={operacion?.comprobante ? "Editar comprobante" : "Anotar comprobante"}
        descripcion={operacion && `${operacion.concepto} · ${soles(operacion.total)}`}
        onCerrar={() => setOperacion(null)}
        onGuardar={guardar}
        guardando={guardando}
        textoGuardar="Guardar comprobante"
        error={errorForm}
      >
        <Seccion titulo="Comprobante">
          <Campo label="Tipo">
            <select value={form.tipo} onChange={set("tipo")}>
              {tipos.map(([codigo, nombre]) => <option key={codigo} value={codigo}>{nombre}</option>)}
            </select>
          </Campo>
          <Campo label="Fecha de emisión">
            <input type="date" value={form.fecha_emision} max={hoyLocal()} onChange={set("fecha_emision")} required />
          </Campo>
          <Campo label="Serie" ayuda="4 caracteres, como F001, B001 o E001.">
            <input value={form.serie} maxLength={4} onChange={(e) => setForm({ ...form, serie: e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, "") })} placeholder="F001" required />
          </Campo>
          <Campo label="Número">
            <input value={form.numero} inputMode="numeric" maxLength={8} onChange={(e) => setForm({ ...form, numero: e.target.value.replace(/\D/g, "") })} placeholder="123" required />
          </Campo>
        </Seccion>
        <Seccion titulo={esVenta ? "Cliente" : "Proveedor"}>
          <Campo label={form.tipo === "01" || form.tipo === "02" ? "RUC" : "RUC o DNI (opcional)"} ayuda={form.tipo === "01" || form.tipo === "02" ? "11 dígitos." : "RUC de 11 dígitos o DNI de 8."}>
            <input value={form.doc_numero} inputMode="numeric" maxLength={11} onChange={(e) => setForm({ ...form, doc_numero: e.target.value.replace(/\D/g, "") })} />
          </Campo>
          <Campo label="Nombre o razón social">
            <input value={form.razon_social} maxLength={160} onChange={set("razon_social")} />
          </Campo>
        </Seccion>
        <Seccion titulo="IGV">
          <Campo
            label="La operación está"
            ancho
            info={<>Gravada: el monto anotado ya incluye el IGV de {Math.round(datos.tasa_igv * 100)} %. Si la operación está exonerada o inafecta, confírmalo con tu contador. El recibo por honorarios no lleva IGV.</>}
          >
            <select value={form.tipo === "02" ? "INAFECTO" : form.igv} onChange={set("igv")} disabled={form.tipo === "02"}>
              {Object.entries(datos.igv).map(([codigo, nombre]) => <option key={codigo} value={codigo}>{nombre}</option>)}
            </select>
          </Campo>
          <p className="muted">
            Total {soles(total)} = base {soles(gravado ? base : 0)} + IGV {soles(gravado ? Math.round((total - base) * 100) / 100 : 0)}
            {gravado ? "" : ` + exonerado o inafecto ${soles(total)}`}.
          </p>
        </Seccion>
        {operacion?.comprobante && (
          <button className="link-button riesgo" type="button" onClick={quitar}>Quitar el comprobante</button>
        )}
      </DrawerForm>
    </>
  );
}
