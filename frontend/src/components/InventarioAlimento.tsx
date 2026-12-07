import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, num, type InventarioResumen } from "../api";
import { Icon, Panel, Vacio, mensajeError } from "./ui";

/** Resumen de la bodega de la que saca el galpón del lote. Los ingresos y conteos se hacen en «Bodega de alimento». */
export default function InventarioAlimento({ loteId, faseActual }: { loteId: number; faseActual?: string }) {
  const [r, setR] = useState<InventarioResumen | null | undefined>(undefined);
  const [error, setError] = useState("");

  useEffect(() => {
    api<{ resumen: InventarioResumen | null }>(`/lotes/${loteId}/inventario`).then((d) => setR(d.resumen)).catch((err) => setError(mensajeError(err)));
  }, [loteId]);

  if (r === undefined) return error ? <p className="muted">{error}</p> : null;
  const poco = r?.alcanza_dias != null && r.alcanza_dias < r.dias_aviso;

  return (
    <Panel
      titulo={r ? `Alimento en ${r.bodega.nombre}` : "Alimento en bodega"}
      descripcion="El galpón saca de esta bodega. Lo que se anota cada día en el registro se descuenta solo."
      acciones={<Link className="btn small secondary" to="/bodega"><Icon name="bodega" size={15} /> Ir a la bodega</Link>}
    >
      {!r ? (
        <Vacio icono="alimento" titulo="La granja no tiene bodega" texto="Crea una bodega en «Bodega de alimento» para llevar el inventario." />
      ) : !r.con_movimientos ? (
        <Vacio icono="alimento" titulo="Sin ingresos registrados" texto="Registra en la bodega cada llegada de alimento: así sabrás cuántos días te alcanza y cuándo pedir." />
      ) : (
        <>
          {poco && (
            <div className="aviso riesgo" style={{ marginBottom: 12 }}>
              <Icon name="aviso" />
              <span>{r.existencias_kg <= 0 ? "Según el sistema, el alimento está agotado: registra el ingreso que falta o haz el pedido." : <>Alcanza para <b>{num(r.alcanza_dias!, 1)} días</b>. Haz el pedido de alimento.</>}</span>
            </div>
          )}
          <div className="prediccion">
            <div className={poco ? "bajo" : "bien"}>
              <span>Quedan</span>
              <strong>{r.sacos != null ? `${num(r.sacos, 1)} sacos` : `${num(r.existencias_kg)} kg`}</strong>
              <small>{num(r.existencias_kg)} kg en total</small>
            </div>
            <div className={poco ? "bajo" : ""}>
              <span>Alcanza para</span>
              <strong>{r.alcanza_dias != null ? `${num(r.alcanza_dias, 1)} días` : "—"}</strong>
              <small>{r.consumo_diario_kg ? `al ritmo de ${num(r.consumo_diario_kg)} kg por día` : "falta un registro del día"}</small>
            </div>
            {r.por_fase.filter((f) => f.fase === faseActual).map((f) => (
              <div key={f.fase} className={f.existencias_kg <= 0 ? "bajo" : ""}>
                <span>De {f.fase} (el de hoy)</span>
                <strong>{f.sacos != null ? `${num(f.sacos, 1)} sacos` : `${num(f.existencias_kg)} kg`}</strong>
                <small>{num(f.existencias_kg)} kg</small>
              </div>
            ))}
          </div>
        </>
      )}
    </Panel>
  );
}
