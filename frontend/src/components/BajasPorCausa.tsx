import { Link } from "react-router-dom";
import { num, type PorCausa } from "../api";
import { Ayuda, Panel as Caja } from "./ui";

/** Aves muertas del lote por causa: la confirmada por el veterinario o, mientras espera las pruebas, la probable. */
export default function BajasPorCausa({ datos, enlace = false }: { datos: PorCausa; enlace?: boolean }) {
  if (datos.total === 0) return null;
  return (
    <Caja
      className="panel-separado"
      titulo={
        <>
          Bajas por causa
          <Ayuda titulo="¿De dónde sale la causa?">
            El operario o el productor envía las bajas al veterinario con lo que vio en las aves. El veterinario anota la
            <b> causa probable</b> y la <b>confirma</b>: por las fotos y el reporte (en el mismo momento), con el resultado del
            <b> laboratorio</b> o con el informe de su <b>visita</b> al galpón. Mientras espera esas pruebas, la causa cuenta como probable.
          </Ayuda>
        </>
      }
      descripcion={`${num(datos.total)} bajas en el lote${datos.sin_dictamen ? ` · ${num(datos.sin_dictamen)} sin dictamen todavía` : ""}`}
      acciones={enlace ? <Link className="btn small secondary" to="/bajas">Ver revisión de bajas</Link> : undefined}
    >
      {datos.causas.length === 0 ? (
        <p className="muted" style={{ margin: 0 }}>El veterinario todavía no dictaminó ninguna baja de este lote.</p>
      ) : (
        <div className="tabla-wrap">
          <table className="estandar-tabla">
            <thead>
              <tr><th>Causa</th><th className="num">Aves</th><th className="num">% de las bajas</th><th className="num">Confirmadas</th><th className="num">Probables</th></tr>
            </thead>
            <tbody>
              {datos.causas.map((c) => (
                <tr key={c.causa}>
                  <td><b>{c.causa}</b><small>{c.dias} día(s)</small></td>
                  <td className="num">{num(c.aves)}</td>
                  <td className="num">{num(c.pct, 1)} %</td>
                  <td className="num">{num(c.confirmadas)}</td>
                  <td className="num">{c.probables ? num(c.probables) : "—"}</td>
                </tr>
              ))}
              {datos.sin_dictamen > 0 && (
                <tr>
                  <td><b>Sin dictamen</b><small>esperan la revisión del veterinario</small></td>
                  <td className="num">{num(datos.sin_dictamen)}</td>
                  <td className="num">{num((datos.sin_dictamen / datos.total) * 100, 1)} %</td>
                  <td className="num">—</td>
                  <td className="num">—</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </Caja>
  );
}
