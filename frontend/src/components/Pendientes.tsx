import { useEffect, useState } from "react";
import { fecha } from "../api";
import { useAuth } from "../auth";
import { useLote } from "../lote";
import { EVENTO, descartarPendiente, enviarPendientes, pendientes, reintentarPendiente } from "../offline";
import { Icon, useToast } from "./ui";

/** Aviso de "sin conexión" y de registros guardados en el equipo. Los envía solos cuando vuelve la señal. */
export default function Pendientes() {
  const { usuario } = useAuth();
  const { recargar } = useLote();
  const avisar = useToast();
  const [lista, setLista] = useState(() => pendientes(usuario?.id));
  const [enLinea, setEnLinea] = useState(() => navigator.onLine);
  const [enviando, setEnviando] = useState(false);

  async function enviar(manual = false) {
    if (!usuario) return;
    setEnviando(true);
    try {
      const n = await enviarPendientes(usuario.id);
      if (n) {
        avisar(n === 1 ? "Se envió el registro que estaba guardado en el equipo." : `Se enviaron ${n} registros guardados en el equipo.`);
        recargar().catch(() => undefined);
      } else if (manual && pendientes(usuario.id).some((p) => !p.error)) {
        avisar("Todavía no hay conexión. Se enviarán solos cuando vuelva la señal.", "riesgo");
      }
    } finally {
      setEnviando(false);
    }
  }

  useEffect(() => {
    const ver = () => setLista(pendientes(usuario?.id));
    const conectado = () => { setEnLinea(true); enviar(); };
    const desconectado = () => setEnLinea(false);
    window.addEventListener(EVENTO, ver);
    window.addEventListener("storage", ver);
    window.addEventListener("online", conectado);
    window.addEventListener("offline", desconectado);
    // Al abrir y cada minuto: el evento "online" no siempre llega (señal débil, datos sin saldo).
    enviar();
    const reloj = window.setInterval(() => { if (pendientes(usuario?.id).some((p) => !p.error)) enviar(); }, 60_000);
    return () => {
      window.removeEventListener(EVENTO, ver);
      window.removeEventListener("storage", ver);
      window.removeEventListener("online", conectado);
      window.removeEventListener("offline", desconectado);
      window.clearInterval(reloj);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [usuario?.id]);

  const esperando = lista.filter((p) => !p.error);
  const rechazados = lista.filter((p) => p.error);
  if (enLinea && !lista.length) return null;

  return (
    <div className="pendientes">
      {!enLinea && (
        <div className="aviso alerta">
          <Icon name="aviso" />
          <span><b>Sin conexión.</b> Puedes seguir con el registro del día: se guarda en este equipo y se envía al volver la señal.</span>
        </div>
      )}
      {esperando.length > 0 && (
        <div className="aviso info pendientes-fila">
          <Icon name="aviso" />
          <span>
            <b>{esperando.length === 1 ? "1 registro espera señal" : `${esperando.length} registros esperan señal`}:</b>{" "}
            {esperando.map((p) => `${p.lote}, ${fecha(p.fecha)}`).join(" · ")}. No cierres sesión hasta que se envíen.
          </span>
          <button className="btn small" type="button" disabled={enviando} onClick={() => enviar(true)}>
            {enviando ? "Enviando…" : "Enviar ahora"}
          </button>
        </div>
      )}
      {rechazados.map((p) => (
        <div className="aviso riesgo pendientes-fila" key={p.id}>
          <Icon name="aviso" />
          <span><b>No se pudo guardar el registro del {fecha(p.fecha)} ({p.lote}):</b> {p.error}</span>
          <span className="pendientes-acciones">
            <button className="btn small secondary" type="button" onClick={() => reintentarPendiente(p.id)}>Reintentar</button>
            <button className="link-button riesgo" type="button" onClick={() => {
              if (window.confirm(`Se borrará del equipo el registro del ${fecha(p.fecha)}. ¿Descartarlo?`)) descartarPendiente(p.id);
            }}>Descartar</button>
          </span>
        </div>
      ))}
    </div>
  );
}
