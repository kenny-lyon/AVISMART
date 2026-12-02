import { useEffect, useState } from "react";
import { api, fecha, num } from "../api";
import { Estado, Icon, Panel, mensajeError, useToast } from "./ui";

type Copia = { archivo: string; fecha: string; tipo: string; tamano_kb: number };
type Datos = { copias: Copia[]; dias_guardados: number; automaticas: boolean; ultima: string | null; espacio_libre_gb: number };

const TIPOS: Record<string, string> = { diario: "Automática", manual: "Manual", antes: "Antes de restaurar" };

/** Copias de seguridad de AviSmart: una automática por día y las que se pidan a mano. Solo la plataforma. */
export default function CopiasSeguridad() {
  const avisar = useToast();
  const [datos, setDatos] = useState<Datos | null>(null);
  const [creando, setCreando] = useState(false);

  useEffect(() => {
    api<Datos>("/plataforma/respaldos").then(setDatos).catch((err) => avisar(mensajeError(err), "riesgo"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function crear() {
    setCreando(true);
    try {
      setDatos(await api<Datos>("/plataforma/respaldos", { method: "POST" }));
      avisar("Copia de seguridad creada.");
    } catch (err) {
      avisar(mensajeError(err, "No se pudo crear la copia"), "riesgo");
    } finally {
      setCreando(false);
    }
  }

  if (!datos) return null;
  const hoy = new Date().toLocaleDateString("sv");
  const alDia = !!datos.ultima && datos.ultima.slice(0, 10) === hoy;
  return (
    <Panel
      titulo="Copias de seguridad"
      descripcion={`Cada día se guarda una copia de la base y de las evidencias (guías y fotos del registro); se conservan las últimas ${datos.dias_guardados}.`}
      acciones={<Estado valor={alDia ? "ACTIVO" : "INACTIVO"} texto={alDia ? "Al día" : "Sin copia de hoy"} />}
    >
      {!datos.automaticas && (
        <div className="aviso alerta" style={{ marginBottom: 12 }}><Icon name="aviso" /><span>Las copias automáticas están desactivadas.</span></div>
      )}
      <dl className="ficha">
        <dt>Última copia</dt><dd>{datos.ultima ? `${fecha(datos.ultima)} ${datos.ultima.slice(11, 16)}` : "Todavía ninguna"}</dd>
        <dt>Espacio libre</dt><dd>{num(datos.espacio_libre_gb, 1)} GB</dd>
      </dl>
      {datos.copias.length > 0 && (
        <div className="tabla-wrap" style={{ marginTop: 12 }}>
          <table>
            <thead><tr><th>Fecha</th><th>Tipo</th><th className="num">Tamaño</th></tr></thead>
            <tbody>
              {datos.copias.slice(0, 8).map((c) => (
                <tr key={c.archivo}>
                  <td>{fecha(c.fecha)} {c.fecha.slice(11, 16)}</td>
                  <td>{TIPOS[c.tipo] ?? c.tipo}</td>
                  <td className="num">{c.tamano_kb >= 1024 ? `${num(c.tamano_kb / 1024, 1)} MB` : `${num(c.tamano_kb)} KB`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="actions" style={{ marginTop: 16 }}>
        <button className="btn" type="button" disabled={creando} onClick={crear}>{creando ? "Creando copia…" : "Crear copia ahora"}</button>
      </div>
      <p className="muted" style={{ marginTop: 12, marginBottom: 0 }}>
        Crea una copia antes de un cambio importante. Para volver a una copia, el sistema se apaga y se restaura con el procedimiento del documento técnico.
      </p>
    </Panel>
  );
}
