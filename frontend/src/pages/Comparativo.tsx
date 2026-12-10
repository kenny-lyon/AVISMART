import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { api, fecha, num } from "../api";
import { Ayuda, Estado, PageHeader, Panel, Tabs, Vacio, mensajeError } from "../components/ui";
import { ExportarTodo } from "../components/Descargas";

type Campana = {
  lote_id: number; granja: string; galpon: string; linea: string; fecha_ingreso: string; fecha_cierre: string | null; en_curso: boolean;
  dias: number; aves_iniciales: number; mortalidad_pct: number; fcr_ajustado: number | null; fcr: number | null; epef: number | null; peso_venta_g: number;
  uniformidad_pct: number | null; aves_vendidas: number | null; ingreso: number | null; costos: number | null; margen: number | null;
  costo_kg: number | null; margen_ave: number | null; rendimiento_canal_pct: number | null; ti100: number;
};
type Grupo = { grupo: string; campanas: number; margen_total: number } & Record<Metrica, number | null>;
/** economia = false para el veterinario: ve lo productivo y sanitario, sin costos ni márgenes. */
type Datos = { campanas: Campana[]; por_galpon: Grupo[]; por_linea: Grupo[]; mejor_es_mayor: Record<Metrica, boolean>; economia: boolean };
const ECONOMICAS: Metrica[] = ["margen_ave", "costo_kg"];
type Metrica = "margen_ave" | "epef" | "fcr_ajustado" | "fcr" | "mortalidad_pct" | "peso_venta_g" | "costo_kg" | "uniformidad_pct" | "rendimiento_canal_pct" | "ti100";

const METRICAS: { id: Metrica; label: string; formato: (v: number) => string; ayuda: string }[] = [
  { id: "margen_ave", label: "Margen por ave", formato: (v) => `S/ ${num(v, 2)}`, ayuda: "Ganancia de la campaña dividida entre las aves vendidas." },
  { id: "epef", label: "EPEF", formato: (v) => num(v, 0), ayuda: "Índice europeo de eficiencia: junta viabilidad, peso, edad y conversión. Sobre 350 es bueno en altura." },
  { id: "fcr_ajustado", label: "Conversión (FCR)", formato: (v) => num(v, 2), ayuda: "Kilos de alimento por kilo de peso ganado, ajustado por mortalidad: cuenta también lo que habían ganado las aves que murieron. Mide cuánto aprovechan el alimento las aves. Menos es mejor." },
  { id: "fcr", label: "FCR común", formato: (v) => num(v, 2), ayuda: "Kilos de alimento por kilo de peso ganado por las aves vivas, sin ajustar: el alimento de las aves que murieron cuenta como perdido. Es el que usa el EPEF. Menos es mejor." },
  { id: "mortalidad_pct", label: "Mortalidad", formato: (v) => `${num(v, 2)} %`, ayuda: "Bajas de toda la campaña sobre las aves que entraron. Menos es mejor." },
  { id: "peso_venta_g", label: "Peso de venta", formato: (v) => `${num(v)} g`, ayuda: "Peso promedio por ave vendida (o el último pesaje si la campaña sigue en curso)." },
  { id: "costo_kg", label: "Costo por kg", formato: (v) => `S/ ${num(v, 2)}`, ayuda: "Costos totales sobre los kilos vendidos. Menos es mejor." },
  { id: "ti100", label: "Antibióticos", formato: (v) => `${num(v, 2)} %`, ayuda: "Incidencia de tratamiento (TI100): porcentaje del tiempo de crianza en que un ave estuvo bajo antibiótico. Menos es mejor." },
];

function nombre(c: Campana) {
  const inicio = new Date(c.fecha_ingreso + "T00:00:00").toLocaleDateString("es-PE", { month: "short", year: "numeric" });
  return `${c.galpon} · ${c.linea} · ${inicio}`;
}

export default function Comparativo() {
  const productor = useAuth().usuario?.rol === "PRODUCTOR";
  const [datos, setDatos] = useState<Datos | null>(null);
  const [error, setError] = useState("");
  const [metricaElegida, setMetrica] = useState<Metrica>("margen_ave");
  const [agrupar, setAgrupar] = useState<"por_galpon" | "por_linea">("por_galpon");

  useEffect(() => {
    api<Datos>("/comparativo").then(setDatos).catch((err) => setError(mensajeError(err)));
  }, []);

  if (!datos) return <p className="muted">{error || "Cargando campañas…"}</p>;
  const eco = datos.economia !== false;
  const metricas = eco ? METRICAS : METRICAS.filter((x) => !ECONOMICAS.includes(x.id));
  const metrica = metricas.some((x) => x.id === metricaElegida) ? metricaElegida : "epef";
  const m = metricas.find((x) => x.id === metrica)!;
  const mayorEsMejor = datos.mejor_es_mayor[metrica];
  const conValor = datos.campanas.filter((c) => c[metrica] != null);
  const valores = conValor.map((c) => c[metrica] as number);
  const tope = Math.max(...valores.map(Math.abs), 0) || 1;
  const cerradas = conValor.filter((c) => !c.en_curso);
  const mejor = cerradas.length > 1
    ? cerradas.reduce((a, b) => ((mayorEsMejor ? (b[metrica] as number) > (a[metrica] as number) : (b[metrica] as number) < (a[metrica] as number)) ? b : a))
    : null;
  const celda = (v: number | null, f: (n: number) => string) => (v == null ? <span className="muted">—</span> : f(v));

  return (
    <>
      <PageHeader
        titulo="Comparativo de campañas"
        descripcion="Cada lote lado a lado para ver qué galpón y qué línea genética rinden mejor. Los promedios usan solo campañas cerradas."
        acciones={datos.campanas.length > 0 && <ExportarTodo />}
      />

      {datos.campanas.length === 0 ? (
        <Panel><Vacio icono="grafico" titulo="Todavía no hay campañas" texto="Cada lote es una campaña. Al abrir el primero aparece aquí en curso; al cerrarlo con su venta, se compara con las siguientes."
          accion={productor && <Link className="btn" to="/lotes">Ir a Lotes</Link>} /></Panel>
      ) : (
        <>
          <Panel
            titulo={<>{m.label} por campaña <Ayuda titulo={m.label}>{m.ayuda}</Ayuda></>}
            descripcion={`${mayorEsMejor ? "Más es mejor" : "Menos es mejor"} · ${conValor.length} campaña(s) con dato`}
          >
            <Tabs items={metricas.map((x) => ({ id: x.id, label: x.label }))} valor={metrica} onCambio={(id) => setMetrica(id as Metrica)} />
            {conValor.length === 0 ? (
              <p className="muted" style={{ margin: "16px 0 0" }}>Ninguna campaña tiene este dato todavía: se obtiene al cerrar el lote.</p>
            ) : (
              <div className="barras" role="list">
                {conValor.map((c) => {
                  const v = c[metrica] as number;
                  return (
                    <div key={c.lote_id} className={`barra-fila${c.en_curso ? " en-curso" : ""}`} role="listitem"
                      title={`${nombre(c)}\n${m.label}: ${m.formato(v)}${c.en_curso ? " (en curso)" : ""}`}>
                      <span className="barra-nombre">
                        {nombre(c)}
                        {c.en_curso && <small> · en curso</small>}
                        {mejor?.lote_id === c.lote_id && <small className="barra-mejor"> · mejor</small>}
                      </span>
                      <span className="barra-pista"><i style={{ width: `${(Math.abs(v) / tope) * 100}%` }} className={v < 0 ? "negativo" : ""} /></span>
                      <b className="barra-valor">{m.formato(v)}</b>
                    </div>
                  );
                })}
              </div>
            )}
          </Panel>

          <Panel titulo="Todas las campañas" descripcion="Ordenadas de la más reciente a la más antigua." sinPadding>
            <div className="tabla-wrap">
              <table>
                <thead>
                  <tr>
                    <th style={{ minWidth: 230 }}>Campaña</th><th>Estado</th><th className="num">Días</th><th className="num">Mortalidad</th><th className="num" title="Ajustado por mortalidad">FCR</th>
                    <th className="num" title="Sin ajustar">FCR común</th><th className="num">EPEF</th><th className="num">Peso (g)</th><th className="num">Uniformidad</th>
                    {eco && <><th className="num">Costo/kg</th><th className="num">Margen</th><th className="num">Margen/ave</th></>}
                    <th className="num">Canal</th><th className="num">Antibióticos</th>
                  </tr>
                </thead>
                <tbody>
                  {datos.campanas.map((c) => (
                    <tr key={c.lote_id}>
                      <td className="celda-principal"><strong>{c.galpon} · {c.linea}</strong><small>{c.granja} · {fecha(c.fecha_ingreso)}{c.fecha_cierre ? ` al ${fecha(c.fecha_cierre)}` : ""}</small></td>
                      <td>{c.en_curso ? <Estado valor="ACTIVO" texto="En curso" /> : <Estado valor="CERRADO" texto="Cerrada" />}</td>
                      <td className="num">{c.dias}</td>
                      <td className="num">{num(c.mortalidad_pct, 2)} %</td>
                      <td className="num">{celda(c.fcr_ajustado, (v) => num(v, 2))}</td>
                      <td className="num">{celda(c.fcr, (v) => num(v, 2))}</td>
                      <td className="num">{celda(c.epef, (v) => num(v, 0))}</td>
                      <td className="num">{num(c.peso_venta_g)}</td>
                      <td className="num">{celda(c.uniformidad_pct, (v) => `${num(v)} %`)}</td>
                      {eco && (
                        <>
                          <td className="num">{celda(c.costo_kg, (v) => num(v, 2))}</td>
                          <td className="num">
                            {c.margen == null ? <span className="muted">—</span> : c.margen < 0 ? <b style={{ color: "var(--riesgo)" }}>{num(c.margen, 0)}</b> : num(c.margen, 0)}
                          </td>
                          <td className="num">{celda(c.margen_ave, (v) => num(v, 2))}</td>
                        </>
                      )}
                      <td className="num">{celda(c.rendimiento_canal_pct, (v) => `${num(v, 1)} %`)}</td>
                      <td className="num">{num(c.ti100, 2)} %</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>

          <Panel
            titulo="Promedios"
            descripcion={eco ? "Promedio de las campañas cerradas de cada grupo. Montos en soles." : "Promedio de las campañas cerradas de cada grupo."}
            acciones={<Tabs items={[{ id: "por_galpon", label: "Por galpón" }, { id: "por_linea", label: "Por línea" }]} valor={agrupar} onCambio={(id) => setAgrupar(id as typeof agrupar)} />}
            sinPadding
          >
            {datos[agrupar].length === 0 ? (
              <Vacio icono="grafico" titulo="Sin campañas cerradas" texto="Los promedios aparecen cuando cierres el primer lote." />
            ) : (
              <div className="tabla-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>{agrupar === "por_galpon" ? "Galpón" : "Línea"}</th><th className="num">Campañas</th><th className="num">Mortalidad</th>
                      <th className="num" title="Ajustado por mortalidad">FCR</th><th className="num" title="Sin ajustar">FCR común</th><th className="num">EPEF</th><th className="num">Peso (g)</th>
                      {eco ? <><th className="num">Costo/kg</th><th className="num">Margen/ave</th><th className="num">Margen total</th></> : <th className="num">Antibióticos</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {datos[agrupar].map((g) => (
                      <tr key={g.grupo}>
                        <td><strong>{g.grupo}</strong></td>
                        <td className="num">{g.campanas}</td>
                        <td className="num">{celda(g.mortalidad_pct, (v) => `${num(v, 2)} %`)}</td>
                        <td className="num">{celda(g.fcr_ajustado, (v) => num(v, 2))}</td>
                        <td className="num">{celda(g.fcr, (v) => num(v, 2))}</td>
                        <td className="num">{celda(g.epef, (v) => num(v, 0))}</td>
                        <td className="num">{celda(g.peso_venta_g, (v) => num(v))}</td>
                        {eco ? (
                          <>
                            <td className="num">{celda(g.costo_kg, (v) => num(v, 2))}</td>
                            <td className="num">{celda(g.margen_ave, (v) => num(v, 2))}</td>
                            <td className="num">{num(g.margen_total, 0)}</td>
                          </>
                        ) : (
                          <td className="num">{celda(g.ti100, (v) => `${num(v, 2)} %`)}</td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>
        </>
      )}
    </>
  );
}
