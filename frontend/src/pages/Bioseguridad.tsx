import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fecha, hoyLocal, num } from "../api";
import { useAuth } from "../auth";
import { Ayuda, Campo, Drawer, DrawerForm, Estado, Icon, PageHeader, Panel, Seccion, Vacio, mensajeError, useToast } from "../components/ui";

type EstadoGalpon = { id: number; nombre: string; estado: string; texto: string; dias_vacio?: number; salida?: string; limpieza_id?: number | null };
type Inspeccion = { id: number; granja_id: number; fecha: string; puntaje: number; observaciones: string; usuario: string; respuestas: Record<string, string>; a_corregir: string[] };
type Limpieza = { id: number; galpon_id: number; pasos: Record<string, string>; desinfectante: string; observaciones: string; usuario: string; creada_en: string };
type Datos = {
  puntos: Record<string, string[]>; pasos: Record<string, string>; obligatorios: string[]; dias_vacio: number; dias_inspeccion: number;
  granjas: { id: number; nombre: string; inspeccion_atrasada: boolean; galpones: EstadoGalpon[] }[];
  inspecciones: Inspeccion[]; limpiezas: Limpieza[];
};

// Tono del chip según la situación del galpón.
export const ESTADO_GALPON: Record<string, { valor: string; texto: string }> = {
  OCUPADO: { valor: "PROGRAMADA", texto: "Con lote" },
  NUEVO: { valor: "VALIDADA", texto: "Nuevo" },
  SIN_LIMPIEZA: { valor: "FALLIDA", texto: "Sin limpieza" },
  INCOMPLETA: { valor: "PENDIENTE", texto: "Limpieza incompleta" },
  EN_VACIO: { valor: "PENDIENTE", texto: "En vacío" },
  LISTO: { valor: "VALIDADA", texto: "Listo" },
};
const RESPUESTAS = [{ id: "SI", texto: "Sí" }, { id: "NO", texto: "No" }, { id: "NA", texto: "No aplica" }];

function nivel(puntaje: number) {
  return puntaje >= 90 ? "bueno" : puntaje >= 75 ? "aceptable" : "a mejorar";
}

export default function Bioseguridad() {
  const { usuario } = useAuth();
  const avisar = useToast();
  const [datos, setDatos] = useState<Datos | null>(null);
  const [error, setError] = useState("");
  const [limpiando, setLimpiando] = useState<EstadoGalpon | null>(null);
  const [pasos, setPasos] = useState<Record<string, string>>({});
  const [extra, setExtra] = useState({ desinfectante: "", observaciones: "" });
  const [inspeccionando, setInspeccionando] = useState(false);
  const [ins, setIns] = useState({ granja_id: 0, fecha: "", observaciones: "" });
  const [respuestas, setRespuestas] = useState<Record<string, string>>({});
  const [detalle, setDetalle] = useState<Inspeccion | null>(null);
  const [guardando, setGuardando] = useState(false);
  const [errorForm, setErrorForm] = useState("");

  const puedeInspeccionar = ["VETERINARIO", "PRODUCTOR"].includes(usuario?.rol ?? "");
  const puedeLimpiar = ["PRODUCTOR", "OPERARIO"].includes(usuario?.rol ?? "");

  useEffect(() => {
    api<Datos>("/bioseguridad").then(setDatos).catch((err) => setError(mensajeError(err)));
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

  if (!datos) return <p className="muted">{error || "Cargando bioseguridad…"}</p>;
  const nombreGranja = (id: number) => datos.granjas.find((g) => g.id === id)?.nombre ?? "";
  const sinResponder = Object.values(datos.puntos).flat().filter((p) => !respuestas[p]).length;

  function abrirLimpieza(g: EstadoGalpon) {
    const actual = datos!.limpiezas.find((l) => l.id === g.limpieza_id);
    setPasos(actual?.pasos ?? {});
    setExtra({ desinfectante: actual?.desinfectante ?? "", observaciones: "" });
    setErrorForm("");
    setLimpiando(g);
  }

  function abrirInspeccion() {
    setIns({ granja_id: datos!.granjas[0]?.id ?? 0, fecha: hoyLocal(), observaciones: "" });
    setRespuestas({});
    setErrorForm("");
    setInspeccionando(true);
  }

  return (
    <>
      <PageHeader
        titulo="Bioseguridad"
        descripcion="Inspección periódica de la granja y vacío sanitario de cada galpón entre lotes: las dos barreras para que una enfermedad no entre ni pase de una campaña a la siguiente."
        acciones={puedeInspeccionar && datos.granjas.length > 0 && <button className="btn primario" type="button" onClick={abrirInspeccion}><Icon name="mas" /> Nueva inspección</button>}
      />

      {datos.granjas.length === 0 ? (
        <Panel><Vacio icono="granjas" titulo="Todavía no hay granjas" texto={usuario?.rol === "PRODUCTOR" ? "Registra tu granja con sus galpones: aquí llevarás las inspecciones y el vacío sanitario de cada galpón." : "Cuando el productor registre su granja, aquí verás las inspecciones y el vacío sanitario."}
          accion={usuario?.rol === "PRODUCTOR" && <Link className="btn" to="/instalaciones">Registrar granja</Link>} /></Panel>
      ) : (
        <>
          <Panel
            titulo={<>Vacío sanitario <Ayuda titulo="Qué es">Entre un lote y el siguiente, el galpón se vacía, se limpia y se desinfecta. Se considera <b>listo</b> con el retiro de cama, el lavado, la desinfección y la cama nueva hechos, y al menos <b>{datos.dias_vacio} días</b> de vacío desde la salida del lote anterior.</Ayuda></>}
            descripcion="Estado de cada galpón. Al abrir un lote en un galpón que no está listo, el sistema avisa."
            sinPadding
          >
            <div className="tabla-wrap">
              <table>
                <thead><tr><th>Galpón</th><th>Situación</th><th>Detalle</th><th /></tr></thead>
                <tbody>
                  {datos.granjas.flatMap((g) => g.galpones.map((gp) => (
                    <tr key={gp.id}>
                      <td className="celda-principal"><strong>{gp.nombre}</strong>{datos.granjas.length > 1 && <small>{g.nombre}</small>}</td>
                      <td><Estado valor={ESTADO_GALPON[gp.estado]?.valor ?? "PENDIENTE"} texto={ESTADO_GALPON[gp.estado]?.texto ?? gp.estado} /></td>
                      <td>{gp.texto}{gp.salida ? <small className="muted"> · salida del lote anterior: {fecha(gp.salida)}</small> : null}</td>
                      <td style={{ textAlign: "right" }}>
                        {puedeLimpiar && !["OCUPADO", "NUEVO"].includes(gp.estado) && (
                          <button className="btn small secondary" type="button" onClick={() => abrirLimpieza(gp)}>{gp.limpieza_id ? "Completar limpieza" : "Registrar limpieza"}</button>
                        )}
                      </td>
                    </tr>
                  )))}
                </tbody>
              </table>
            </div>
          </Panel>

          <Panel
            className="panel-separado"
            titulo="Inspecciones de bioseguridad"
            descripcion={`Se recomienda una al mes por granja.${datos.granjas.some((g) => g.inspeccion_atrasada) ? ` Atrasada en: ${datos.granjas.filter((g) => g.inspeccion_atrasada).map((g) => g.nombre).join(", ")}.` : ""}`}
            sinPadding
          >
            {datos.inspecciones.length === 0 ? (
              <Vacio icono="check" titulo="Sin inspecciones" texto="La primera inspección marca el punto de partida de la granja." />
            ) : (
              <div className="tabla-wrap">
                <table>
                  <thead><tr><th>Fecha</th><th>Granja</th><th className="num">Puntaje</th><th>A corregir</th><th /></tr></thead>
                  <tbody>
                    {datos.inspecciones.map((i) => (
                      <tr key={i.id} className="clicable" onClick={() => setDetalle(i)}>
                        <td className="celda-principal"><strong>{fecha(i.fecha)}</strong><small>{i.usuario}</small></td>
                        <td>{nombreGranja(i.granja_id)}</td>
                        <td className="num"><b style={{ color: i.puntaje < 75 ? "var(--riesgo)" : undefined }}>{num(i.puntaje, 0)} %</b> <small className="muted">{nivel(i.puntaje)}</small></td>
                        <td>{i.a_corregir.length ? `${i.a_corregir.length} punto(s): ${i.a_corregir.slice(0, 2).join("; ")}${i.a_corregir.length > 2 ? "…" : ""}` : <span className="muted">Nada</span>}</td>
                        <td style={{ textAlign: "right" }}><button className="btn small secondary" type="button">Ver</button></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>
        </>
      )}

      <DrawerForm
        abierto={limpiando !== null}
        titulo={`Limpieza · ${limpiando?.nombre ?? ""}`}
        descripcion={limpiando?.salida ? `Vacío desde el ${fecha(limpiando.salida)}. Marca cada paso con la fecha en que se hizo; puedes completarlo después.` : undefined}
        onCerrar={() => setLimpiando(null)}
        onGuardar={() => limpiando && guardar(api<Datos>("/bioseguridad/limpiezas", { method: "POST", body: JSON.stringify({ galpon_id: limpiando.id, pasos, ...extra }) }), "Limpieza registrada.", () => setLimpiando(null))}
        guardando={guardando}
        textoGuardar="Guardar"
        error={errorForm}
      >
        <Seccion titulo="Pasos">
          <div className="bio-pasos">
            {Object.entries(datos.pasos).map(([clave, nombre]) => (
              <label key={clave} className={pasos[clave] ? "hecho" : ""}>
                <input type="checkbox" checked={!!pasos[clave]} onChange={(e) => {
                  const nuevo = { ...pasos };
                  if (e.target.checked) nuevo[clave] = hoyLocal(); else delete nuevo[clave];
                  setPasos(nuevo);
                }} />
                <span>{nombre}{datos.obligatorios.includes(clave) && <b className="muted"> · obligatorio</b>}</span>
                {pasos[clave] && <input type="date" value={pasos[clave]} min={limpiando?.salida} max={hoyLocal()} onChange={(e) => setPasos({ ...pasos, [clave]: e.target.value })} aria-label={`Fecha de ${nombre}`} />}
              </label>
            ))}
          </div>
        </Seccion>
        <Seccion titulo="Detalle">
          <Campo label="Desinfectante usado"><input value={extra.desinfectante} maxLength={120} onChange={(e) => setExtra({ ...extra, desinfectante: e.target.value })} placeholder="Ej. Amonio cuaternario 1:200" /></Campo>
          <Campo label="Observaciones" ancho><textarea rows={2} maxLength={1000} value={extra.observaciones} onChange={(e) => setExtra({ ...extra, observaciones: e.target.value })} /></Campo>
        </Seccion>
      </DrawerForm>

      <DrawerForm
        abierto={inspeccionando}
        titulo="Inspección de bioseguridad"
        descripcion={sinResponder ? `Faltan ${sinResponder} punto(s) por responder.` : "Todos los puntos respondidos."}
        onCerrar={() => setInspeccionando(false)}
        onGuardar={() => guardar(api<Datos>("/bioseguridad/inspecciones", { method: "POST", body: JSON.stringify({ ...ins, respuestas }) }), "Inspección guardada.", () => setInspeccionando(false))}
        guardando={guardando}
        textoGuardar="Guardar inspección"
        error={errorForm}
        ancho="amplio"
      >
        <Seccion titulo="Inspección">
          <Campo label="Granja">
            <select value={ins.granja_id} onChange={(e) => setIns({ ...ins, granja_id: Number(e.target.value) })}>
              {datos.granjas.map((g) => <option key={g.id} value={g.id}>{g.nombre}</option>)}
            </select>
          </Campo>
          <Campo label="Fecha"><input type="date" value={ins.fecha} max={hoyLocal()} onChange={(e) => setIns({ ...ins, fecha: e.target.value })} required /></Campo>
        </Seccion>
        {Object.entries(datos.puntos).map(([grupo, lista]) => (
          <Seccion key={grupo} titulo={grupo}>
            <div className="bio-puntos">
              {lista.map((p) => (
                <div key={p} className={respuestas[p] === "NO" ? "no" : ""}>
                  <span>{p}</span>
                  <div className="bio-opciones" role="radiogroup" aria-label={p}>
                    {RESPUESTAS.map((r) => (
                      <button key={r.id} type="button" role="radio" aria-checked={respuestas[p] === r.id} className={respuestas[p] === r.id ? `activo ${r.id.toLowerCase()}` : ""}
                        onClick={() => setRespuestas((actual) => ({ ...actual, [p]: r.id }))}>{r.texto}</button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </Seccion>
        ))}
        <Seccion titulo="Observaciones">
          <Campo label="Observaciones (opcional)" ancho><textarea rows={3} maxLength={2000} value={ins.observaciones} onChange={(e) => setIns({ ...ins, observaciones: e.target.value })} placeholder="Qué corregir primero y para cuándo" /></Campo>
        </Seccion>
      </DrawerForm>

      <Drawer abierto={detalle !== null} titulo={detalle ? `Inspección del ${fecha(detalle.fecha)}` : ""} descripcion={detalle ? `${nombreGranja(detalle.granja_id)} · ${detalle.usuario}` : undefined} onCerrar={() => setDetalle(null)}>
        {detalle && (
          <div className="visita-detalle">
            <div className={detalle.puntaje < 75 ? "aviso riesgo" : "aviso ok"}>
              <Icon name={detalle.puntaje < 75 ? "aviso" : "check"} /><span>Puntaje <b>{num(detalle.puntaje, 0)} %</b> · {nivel(detalle.puntaje)}</span>
            </div>
            <h3>A corregir</h3>
            {detalle.a_corregir.length ? <ul>{detalle.a_corregir.map((p) => <li key={p}>{p}</li>)}</ul> : <p className="muted">Se cumplen todos los puntos que aplican.</p>}
            {detalle.observaciones && (<><h3>Observaciones</h3><p className="visita-texto">{detalle.observaciones}</p></>)}
          </div>
        )}
      </Drawer>
    </>
  );
}
