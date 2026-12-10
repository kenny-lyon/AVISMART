import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { Icon, Panel } from "./ui";

type Paso = { id: string; titulo: string; detalle: string; hecho: boolean; enlace: string; accion: string; quien: string; opcional: boolean };
type Datos = { pasos: Paso[]; hechos: number; total: number; completo: boolean };

const claveOculta = (id: number) => `avismart_primeros_pasos_${id}`;

/**
 * Guía para empezar: los pasos en orden, con los ya hechos marcados (salen de los datos, no se marcan a mano).
 * Desaparece sola al completar los obligatorios. Se puede ocultar, salvo con `siempre` (cliente sin lotes).
 */
export default function PrimerosPasos({ siempre = false, onEstado }: { siempre?: boolean; onEstado?: (completo: boolean) => void }) {
  const { usuario } = useAuth();
  const navegar = useNavigate();
  const [datos, setDatos] = useState<Datos | null>(null);
  const [oculta, setOculta] = useState(() => {
    try { return usuario ? localStorage.getItem(claveOculta(usuario.id)) === "1" : false; } catch { return false; }
  });

  useEffect(() => {
    api<Datos>("/primeros-pasos").then((d) => { setDatos(d); onEstado?.(d.completo || d.total === 0); }).catch(() => setDatos(null));
    // onEstado solo avisa al cargar.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (!usuario || !datos || datos.total === 0 || datos.completo || (oculta && !siempre)) return null;

  const siguiente = datos.pasos.find((p) => !p.hecho && !p.opcional) ?? datos.pasos.find((p) => !p.hecho);
  const ocultar = () => {
    try { localStorage.setItem(claveOculta(usuario.id), "1"); } catch { /* sin almacenamiento local */ }
    setOculta(true);
  };

  return (
    <Panel
      className="primeros-pasos"
      titulo="Primeros pasos"
      descripcion={`${datos.hechos} de ${datos.total} listos. Se marcan solos a medida que cargas los datos.`}
      acciones={!siempre && <button type="button" className="link-button" onClick={ocultar}>Ocultar por ahora</button>}
    >
      <div className="pasos-progreso" role="progressbar" aria-label="Avance" aria-valuemin={0} aria-valuemax={datos.total} aria-valuenow={datos.hechos}>
        <span style={{ width: `${(datos.hechos / datos.total) * 100}%` }} />
      </div>
      <ol className="pasos-tarjetas">
        {datos.pasos.map((p, i) => (
          <li key={p.id} className={p.hecho ? "hecho" : p === siguiente ? "siguiente" : ""}>
            <span className="paso-num" aria-hidden="true">{p.hecho ? <Icon name="check" size={16} /> : i + 1}</span>
            <div>
              <b>{p.titulo}</b>
              <span>{p.detalle}</span>
              {(p.quien || p.opcional) && (
                <small>{[p.quien && `Lo hace: ${p.quien}`, p.opcional && "Opcional"].filter(Boolean).join(" · ")}</small>
              )}
            </div>
            <button type="button" className={p === siguiente ? "btn small" : "btn small secondary"} onClick={() => navegar(p.enlace)}>
              {p.hecho ? "Ver" : p.accion}
            </button>
            <span className="sr-only">{p.hecho ? "Hecho" : "Pendiente"}</span>
          </li>
        ))}
      </ol>
    </Panel>
  );
}
