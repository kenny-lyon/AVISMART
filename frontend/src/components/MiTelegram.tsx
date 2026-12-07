import { useEffect, useRef, useState } from "react";
import { api, fecha } from "../api";
import { Estado, Icon, Panel, mensajeError, useToast } from "./ui";

type EstadoMiTelegram = {
  bot_configurado: boolean;
  bot_usuario: string | null;
  vinculado: boolean;
  vinculado_en: string | null;
  puede_registrar: boolean;
  ve_costos: boolean;
};
type Codigo = { codigo: string; minutos: number; bot_usuario: string | null; enlace: string | null };

const REVISAR_CADA_MS = 4000;

/** El Telegram personal de cada persona: registra el día y consulta sus lotes desde el chat con el bot. */
export default function MiTelegram() {
  const avisar = useToast();
  const [estado, setEstado] = useState<EstadoMiTelegram | null>(null);
  const [codigo, setCodigo] = useState<Codigo | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const revisando = useRef(false);

  useEffect(() => {
    api<EstadoMiTelegram>("/mi-telegram").then(setEstado).catch((err) => avisar(mensajeError(err), "riesgo"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Mientras el código está a la vista, revisa solo si la persona ya lo envió desde Telegram.
  useEffect(() => {
    if (!codigo) return;
    const vence = Date.now() + codigo.minutos * 60_000;
    const id = window.setInterval(async () => {
      if (revisando.current) return;
      if (Date.now() > vence) {
        setCodigo(null);
        return;
      }
      revisando.current = true;
      try {
        setEstado(await api<EstadoMiTelegram>("/mi-telegram/verificar", { method: "POST" }));
        setCodigo(null);
        avisar("Telegram vinculado. Ya puedes escribirle al bot.");
      } catch {
        // Todavía no llega el código: se vuelve a revisar.
      } finally {
        revisando.current = false;
      }
    }, REVISAR_CADA_MS);
    return () => window.clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [codigo]);

  async function accion(fn: () => Promise<void>) {
    setOcupado(true);
    try {
      await fn();
    } catch (err) {
      avisar(mensajeError(err), "riesgo");
    } finally {
      setOcupado(false);
    }
  }

  const generar = () => accion(async () => setCodigo(await api<Codigo>("/mi-telegram/vincular", { method: "POST" })));
  const verificar = () =>
    accion(async () => {
      setEstado(await api<EstadoMiTelegram>("/mi-telegram/verificar", { method: "POST" }));
      setCodigo(null);
      avisar("Telegram vinculado. Ya puedes escribirle al bot.");
    });
  const desvincular = () =>
    accion(async () => {
      if (!window.confirm("El bot dejará de atenderte en ese chat. ¿Desvincular?")) return;
      setEstado(await api<EstadoMiTelegram>("/mi-telegram", { method: "DELETE" }));
      avisar("Telegram desvinculado.");
    });

  if (!estado) return <p className="muted">Cargando…</p>;

  const usos = [
    ...(estado.puede_registrar ? ["anotar el registro del día (te pregunta dato por dato, o le mandas «muertas 3 sacos 4.5 agua 380»)"] : []),
    "ver el estado de los lotes, el peso frente a la curva, la bodega de alimento y las alertas",
    ...(estado.ve_costos ? ["consultar el costo del lote y por kilo vivo"] : []),
  ];

  return (
    <Panel
      titulo="Mi Telegram"
      descripcion="Tu chat personal con el asistente de AviSmart. Responde solo a ti y con los permisos de tu cuenta."
      acciones={<Estado valor={estado.vinculado ? "ACTIVO" : "INACTIVO"} texto={estado.vinculado ? "Vinculado" : "Sin vincular"} />}
    >
      {!estado.bot_configurado ? (
        <div className="aviso info"><Icon name="aviso" /><span>El asistente por Telegram aún no está activo para tu cuenta. Escríbenos desde Soporte y lo activamos.</span></div>
      ) : (
        <>
          <p style={{ margin: "0 0 8px" }}>Desde el chat con el bot puedes:</p>
          <ul className="lista-simple" style={{ margin: "0 0 16px" }}>
            {usos.map((u) => <li key={u}>{u}</li>)}
          </ul>
          {estado.vinculado ? (
            <>
              <dl className="ficha">
                <dt>Bot</dt><dd>{estado.bot_usuario ? <a href={`https://t.me/${estado.bot_usuario}`} target="_blank" rel="noreferrer">@{estado.bot_usuario}</a> : "AviSmart"}</dd>
                <dt>Vinculado</dt><dd>{estado.vinculado_en ? fecha(estado.vinculado_en) : "—"}</dd>
              </dl>
              <div className="actions" style={{ marginTop: 16 }}>
                <button className="btn secondary" type="button" disabled={ocupado} onClick={generar}>Cambiar de Telegram</button>
                <button className="link-button riesgo" type="button" disabled={ocupado} onClick={desvincular}>Desvincular</button>
              </div>
            </>
          ) : !codigo ? (
            <button className="btn" type="button" disabled={ocupado} onClick={generar}><Icon name="mas" /> Vincular mi Telegram</button>
          ) : null}
        </>
      )}

      {codigo && (
        <div className="telegram-pasos">
          <ol>
            <li>
              {codigo.enlace ? (
                <>Abre <a href={codigo.enlace} target="_blank" rel="noreferrer">este enlace</a> en el celular o la computadora donde usas Telegram y pulsa <b>Iniciar</b>.</>
              ) : (
                <>Abre el bot de AviSmart en Telegram.</>
              )}
            </li>
            <li>
              Si no se envía solo, escríbele este código: <code className="codigo-telegram">{codigo.codigo}</code>
            </li>
            <li>Esta pantalla se actualiza sola cuando el bot te responde. El código vence en {codigo.minutos} minutos.</li>
          </ol>
          <div className="actions">
            <button className="btn" type="button" disabled={ocupado} onClick={verificar}>{ocupado ? "Verificando…" : "Ya lo envié"}</button>
            <button className="btn secondary" type="button" onClick={() => setCodigo(null)}>Cancelar</button>
          </div>
        </div>
      )}
    </Panel>
  );
}
