import { useEffect, useState } from "react";
import { api } from "../api";
import { Estado, Icon, Panel, mensajeError, useToast } from "./ui";

type Preferencias = {
  activo: boolean;
  tipos: string[];
  correo: string;
  envio_activo: boolean;
  disponibles: { tipo: string; nombre: string }[];
};

/** Cada persona elige qué alertas le llegan a su correo. Las que nacen juntas llegan en un solo correo. */
export default function AlertasCorreo() {
  const avisar = useToast();
  const [prefs, setPrefs] = useState<Preferencias | null>(null);
  const [activo, setActivo] = useState(false);
  const [tipos, setTipos] = useState<string[]>([]);
  const [guardando, setGuardando] = useState(false);

  function cargar(p: Preferencias) {
    setPrefs(p);
    setActivo(p.activo);
    setTipos(p.tipos);
  }

  useEffect(() => {
    api<Preferencias>("/mi-cuenta/alertas-correo").then(cargar).catch((err) => avisar(mensajeError(err), "riesgo"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function guardar() {
    setGuardando(true);
    try {
      const p = await api<Preferencias>("/mi-cuenta/alertas-correo", { method: "PUT", body: JSON.stringify({ activo, tipos }) });
      cargar(p);
      avisar(p.activo ? "Listo. Estas alertas llegarán a tu correo." : "Ya no recibirás alertas por correo.");
    } catch (err) {
      avisar(mensajeError(err, "No se guardó"), "riesgo");
    } finally {
      setGuardando(false);
    }
  }

  if (!prefs) return <p className="muted">Cargando…</p>;
  const cambiado = activo !== prefs.activo || tipos.slice().sort().join() !== prefs.tipos.slice().sort().join();

  return (
    <Panel
      titulo="Alertas por correo"
      descripcion="Elige qué alertas quieres recibir en tu correo. Si se generan varias a la vez, te llegan juntas en un solo mensaje."
      acciones={<Estado valor={prefs.activo ? "ACTIVO" : "INACTIVO"} texto={prefs.activo ? "Activadas" : "Desactivadas"} />}
    >
      {!prefs.envio_activo && (
        <div className="aviso info" style={{ marginBottom: 14 }}>
          <Icon name="aviso" />
          <span>El envío de alertas por correo aún no está activo para tu cuenta. Puedes dejar tus preferencias listas; escríbenos desde Soporte y lo activamos.</span>
        </div>
      )}
      <label className="correo-interruptor">
        <input type="checkbox" checked={activo} onChange={(e) => setActivo(e.target.checked)} />
        <span>Recibir alertas en <b>{prefs.correo}</b></span>
      </label>
      <div className={`correo-tipos${activo ? "" : " apagado"}`}>
        {prefs.disponibles.map((d) => {
          const marcado = tipos.includes(d.tipo);
          return (
            <label key={d.tipo} className={marcado && activo ? "hecho" : ""}>
              <input
                type="checkbox"
                disabled={!activo}
                checked={marcado}
                onChange={() => setTipos((t) => (t.includes(d.tipo) ? t.filter((x) => x !== d.tipo) : [...t, d.tipo]))}
              />
              <span>{d.nombre}</span>
            </label>
          );
        })}
      </div>
      {activo && tipos.length === 0 && <p className="muted" style={{ marginTop: 10 }}>Marca al menos un tipo de alerta.</p>}
      <div className="actions" style={{ marginTop: 16 }}>
        <button className="btn" type="button" disabled={guardando || !cambiado || (activo && tipos.length === 0)} onClick={guardar}>
          {guardando ? "Guardando…" : "Guardar preferencias"}
        </button>
      </div>
    </Panel>
  );
}
