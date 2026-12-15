import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { api, avisarCambios, fecha, type Alerta } from "../api";
import { useAuth } from "../auth";
import { Campo, Drawer, Estado, PageHeader, Panel, Tabs, Vacio, mensajeError, useToast } from "../components/ui";

const ESTADO_CORREO: Record<string, string> = {
  PENDIENTE: "pendiente", EN_ENVIO: "enviando", ENVIADO: "enviado", FALLIDO: "no se pudo enviar",
  NO_CONFIGURADO: "envío no activo", SIN_DESTINATARIO: "nadie la pidió por correo",
};
const TIPOS: Record<string, string> = { SALUD: "Salud", RECORDATORIO: "Vacuna", AMBIENTE: "Ambiente", CRECIMIENTO: "Crecimiento", VISITA: "Visita", ALIMENTO: "Alimento" };

export default function Alertas() {
  const { usuario } = useAuth();
  const avisar = useToast();
  const [alertas, setAlertas] = useState<Alerta[]>([]);
  const [vista, setVista] = useState("ABIERTAS");
  const [tipo, setTipo] = useState("TODOS");
  const [detalle, setDetalle] = useState<Alerta | null>(null);
  const [nota, setNota] = useState("");
  const [error, setError] = useState("");
  const [guardando, setGuardando] = useState(false);
  const { search } = useLocation();

  async function cargar() {
    const lista = await api<Alerta[]>("/alertas");
    setAlertas(lista);
    return lista;
  }

  useEffect(() => {
    // Desde una tarjeta de Hoy (?tipo=AMBIENTE&lote=3): filtra ese tipo y abre la alerta abierta de ese lote.
    const pedido = new URLSearchParams(search);
    const tipoPedido = pedido.get("tipo");
    const lotePedido = Number(pedido.get("lote")) || null;
    cargar()
      .then((lista) => {
        if (!tipoPedido || !TIPOS[tipoPedido]) return;
        setTipo(tipoPedido);
        const abierta = lista.find((a) => a.tipo === tipoPedido && a.estado !== "ATENDIDA" && (!lotePedido || a.lote_id === lotePedido));
        if (abierta) setDetalle(abierta);
      })
      .catch((err) => avisar(mensajeError(err), "riesgo"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search]);

  function puede(alerta: Alerta) {
    if (alerta.estado === "ATENDIDA") return false;
    if (alerta.requiere_veterinario) return usuario?.rol === "VETERINARIO";
    return usuario?.rol === "PRODUCTOR";
  }

  async function atender() {
    if (!detalle) return;
    setError("");
    setGuardando(true);
    try {
      await api(`/alertas/${detalle.id}/atender`, { method: "POST", body: JSON.stringify({ decision: "ATENDIDA", observacion: nota }) });
      setDetalle(null);
      avisarCambios();
      avisar("Alerta atendida.");
      await cargar();
    } catch (err) {
      setError(mensajeError(err, "No se pudo atender"));
    } finally {
      setGuardando(false);
    }
  }

  const abiertas = alertas.filter((a) => a.estado !== "ATENDIDA");
  const porVista = vista === "ABIERTAS" ? abiertas : vista === "ATENDIDAS" ? alertas.filter((a) => a.estado === "ATENDIDA") : alertas;
  const visibles = tipo === "TODOS" ? porVista : porVista.filter((a) => a.tipo === tipo);
  const mias = abiertas.filter(puede).length;

  return (
    <>
      <PageHeader
        titulo="Alertas"
        descripcion="Salud y fechas de vacuna por aprobar las atiende el veterinario. Ambiente, crecimiento y vacunas por aplicar, el productor."
      />
      {mias > 0 && <div className="aviso info">Tienes {mias} alerta(s) abiertas que te corresponde atender.</div>}

      <Panel sinPadding>
        <div className="barra-lista">
          <Tabs
            valor={vista}
            onCambio={setVista}
            items={[
              { id: "ABIERTAS", label: "Abiertas", cantidad: abiertas.length },
              { id: "ATENDIDAS", label: "Atendidas", cantidad: alertas.length - abiertas.length },
              { id: "TODAS", label: "Todas", cantidad: alertas.length },
            ]}
          />
          <select value={tipo} onChange={(e) => setTipo(e.target.value)} style={{ width: "auto" }} aria-label="Filtrar por tipo">
            <option value="TODOS">Todos los tipos</option>
            {Object.entries(TIPOS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </div>
        {visibles.length === 0 ? (
          <Vacio icono="alertas" titulo={vista === "ABIERTAS" ? "No hay alertas abiertas" : "No hay alertas en esta vista"} texto={vista === "ABIERTAS" ? "El lote está dentro de los rangos configurados." : undefined} />
        ) : (
          <div className="tabla-wrap">
            <table>
              <thead>
                <tr><th>Tipo</th><th>Detalle</th><th>Fecha</th><th>Atiende</th><th>Estado</th><th /></tr>
              </thead>
              <tbody>
                {visibles.map((a) => (
                  <tr key={a.id} className={`clicable ${a.estado === "ATENDIDA" ? "" : a.tipo === "SALUD" ? "fila-riesgo" : a.tipo === "RECORDATORIO" || a.tipo === "VISITA" || a.tipo === "ALIMENTO" ? "fila-alerta" : "fila-info"}`} onClick={() => { setError(""); setNota(""); setDetalle(a); }}>
                    <td><Estado valor={a.tipo} texto={TIPOS[a.tipo] ?? a.tipo} /></td>
                    <td className="celda-principal">
                      <strong>{a.mensaje}</strong>
                      <small>{a.lote}</small>
                    </td>
                    <td>{fecha(a.fecha_ref ?? a.creada_en)}</td>
                    <td>{a.requiere_veterinario ? "Veterinario" : "Productor"}</td>
                    <td><Estado valor={a.estado} /></td>
                    <td className="acciones">
                      <button className="link-button" type="button">{puede(a) ? "Atender" : "Ver"}</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      <Drawer
        abierto={detalle !== null}
        titulo={detalle ? `Alerta de ${(TIPOS[detalle.tipo] ?? detalle.tipo).toLowerCase()}` : ""}
        descripcion={detalle?.lote}
        onCerrar={() => setDetalle(null)}
        pie={
          detalle && puede(detalle) ? (
            <>
              <button className="btn secondary" type="button" onClick={() => setDetalle(null)}>Cancelar</button>
              <button className="btn" type="button" disabled={guardando} onClick={atender}>{guardando ? "Guardando…" : "Marcar atendida"}</button>
            </>
          ) : (
            <button className="btn secondary" type="button" onClick={() => setDetalle(null)}>Cerrar</button>
          )
        }
      >
        {detalle && (
          <>
            {error && <div className="aviso riesgo">{error}</div>}
            <p className="cita">{detalle.mensaje}</p>
            <dl className="ficha" style={{ marginTop: 18 }}>
              <dt>Estado</dt><dd><Estado valor={detalle.estado} /></dd>
              {detalle.fecha_ref && detalle.fecha_ref !== detalle.creada_en.slice(0, 10) && (<><dt>Del día</dt><dd>{fecha(detalle.fecha_ref)}</dd></>)}
              <dt>Creada</dt><dd>{fecha(detalle.creada_en)} {detalle.creada_en.slice(11, 16)}</dd>
              <dt>La atiende</dt><dd>{detalle.requiere_veterinario ? "Médico veterinario" : "Productor"}</dd>
              <dt>Telegram</dt><dd>{detalle.notificacion_estado.toLowerCase().replace("_", " ")}</dd>
              <dt>Correo</dt><dd>{ESTADO_CORREO[detalle.correo_estado] ?? "pendiente"}</dd>
              {detalle.observacion && (<><dt>Qué se hizo</dt><dd>{detalle.observacion}</dd></>)}
            </dl>
            {puede(detalle) && (
              <Campo label="Qué se hizo" ayuda="Queda registrado junto a la alerta.">
                <textarea rows={4} value={nota} onChange={(e) => setNota(e.target.value)} placeholder="Ej. Revisión de campo, se ajustó la ventilación" />
              </Campo>
            )}
            {!puede(detalle) && detalle.estado !== "ATENDIDA" && (
              <p className="muted">Esta alerta la atiende {detalle.requiere_veterinario ? "el médico veterinario" : "el productor"}.</p>
            )}
          </>
        )}
      </Drawer>
    </>
  );
}
