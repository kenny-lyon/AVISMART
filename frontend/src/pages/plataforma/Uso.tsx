import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, fecha, hoyLocal, num } from "../../api";
import { Ayuda, Estado, Icon, PageHeader, Panel, Tabs, Vacio, mensajeError, useToast } from "../../components/ui";

type Dia = { fecha: string; registros: number; clientes: number; ingresos: number };
type Cliente = {
  id: number;
  nombre: string;
  estado: "AL_DIA" | "IRREGULAR" | "SIN_USO" | "SIN_LOTE" | "SUSPENDIDA";
  lotes_activos: number;
  cobertura_pct: number | null;
  dias_con_registro: number;
  dias_esperados: number;
  dias_sin_registrar: number | null;
  registros_periodo: number;
  ultimo_registro: string | null;
  ingresos_periodo: number;
  personas_periodo: number;
  personas_total: number;
  ultimo_ingreso: string | null;
};
type Uso = {
  periodo: { dias: number; desde: string; hasta: string };
  umbrales: { al_dia_pct: number; dias_sin_uso: number };
  resumen: { clientes: number; en_campana: number; al_dia: number; irregulares: number; sin_uso: number; registros: number; ingresos: number; personas: number; personas_total: number };
  serie: Dia[];
  clientes: Cliente[];
};

const ESTADOS: Record<Cliente["estado"], string> = {
  AL_DIA: "Al día",
  IRREGULAR: "Irregular",
  SIN_USO: "Sin registrar",
  SIN_LOTE: "Sin lote",
  SUSPENDIDA: "Suspendido",
};
const DIAS_SEMANA = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];

function hace(iso: string | null) {
  if (!iso) return "Nunca";
  const dias = Math.round((Date.parse(hoyLocal()) - Date.parse(iso.slice(0, 10))) / 86_400_000);
  return dias <= 0 ? "Hoy" : dias === 1 ? "Ayer" : `Hace ${dias} días`;
}

/** Uso del sistema por cliente: solo actividad (ingresos y días con registro), nunca datos productivos. */
export default function UsoSistema() {
  const avisar = useToast();
  const [dias, setDias] = useState("30");
  const [datos, setDatos] = useState<Uso | null>(null);
  const [cargando, setCargando] = useState(true);

  useEffect(() => {
    setCargando(true);
    api<Uso>(`/plataforma/uso?dias=${dias}`)
      .then(setDatos)
      .catch((err) => avisar(mensajeError(err), "riesgo"))
      .finally(() => setCargando(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dias]);

  const r = datos?.resumen;
  return (
    <>
      <PageHeader
        eyebrow="Plataforma"
        titulo="Uso del sistema"
        descripcion="Qué clientes llevan su registro diario al día y quiénes necesitan una llamada. Solo actividad: no muestra datos de las granjas."
      />
      <div className="uso-filtro">
        <Tabs items={[{ id: "7", label: "7 días" }, { id: "30", label: "30 días" }, { id: "90", label: "90 días" }]} valor={dias} onCambio={setDias} />
      </div>
      {!datos || !r ? (
        <p className="muted">Cargando…</p>
      ) : (
        // Al cambiar el periodo se mantiene lo anterior, atenuado, hasta que llegan los datos nuevos.
        <div className={cargando ? "uso-cuerpo actualizando" : "uso-cuerpo"} aria-busy={cargando}>
          <div className="kpis">
            <article className="kpi">
              <span className="kpi-icono"><Icon name="check" /></span>
              <div>
                <span>
                  Clientes al día
                  <Ayuda titulo="Clientes al día">
                    Clientes con un lote en campaña que registraron al menos el <b>{datos.umbrales.al_dia_pct} %</b> de los días del periodo
                    (hasta ayer: el registro de hoy puede estar por hacerse).
                  </Ayuda>
                </span>
                <strong>{num(r.al_dia)} de {num(r.en_campana)}</strong>
                <em>con lote en campaña</em>
              </div>
            </article>
            <article className={r.sin_uso ? "kpi riesgo" : "kpi"}>
              <span className="kpi-icono"><Icon name="aviso" /></span>
              <div>
                <span>Sin registrar</span>
                <strong>{num(r.sin_uso)}</strong>
                <em>{datos.umbrales.dias_sin_uso} días o más sin registro{r.irregulares ? ` · ${num(r.irregulares)} irregular${r.irregulares === 1 ? "" : "es"}` : ""}</em>
              </div>
            </article>
            <article className="kpi">
              <span className="kpi-icono"><Icon name="registro" /></span>
              <div>
                <span>Registros recibidos</span>
                <strong>{num(r.registros)}</strong>
                <em>en los últimos {datos.periodo.dias} días</em>
              </div>
            </article>
            <article className="kpi">
              <span className="kpi-icono"><Icon name="cuentas" /></span>
              <div>
                <span>Personas que entraron</span>
                <strong>{num(r.personas)} de {num(r.personas_total)}</strong>
                <em>{num(r.ingresos)} inicio{r.ingresos === 1 ? "" : "s"} de sesión</em>
              </div>
            </article>
          </div>

          <Panel titulo="Registros diarios recibidos" descripcion={`Del ${fecha(datos.periodo.desde)} al ${fecha(datos.periodo.hasta)}, de todos los clientes. Hoy sigue en curso.`}>
            <GraficoRegistros serie={datos.serie} />
            <details className="uso-tabla-grafico">
              <summary>Ver los datos del gráfico</summary>
              <div className="tabla-wrap">
                <table>
                  <thead><tr><th>Fecha</th><th className="num">Registros</th><th className="num">Clientes que registraron</th><th className="num">Inicios de sesión</th></tr></thead>
                  <tbody>
                    {[...datos.serie].reverse().map((d) => (
                      <tr key={d.fecha}><td>{fecha(d.fecha)}</td><td className="num">{num(d.registros)}</td><td className="num">{num(d.clientes)}</td><td className="num">{num(d.ingresos)}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          </Panel>

          <Panel titulo="Clientes" descripcion="Primero los que necesitan atención. La cobertura cuenta los días con lote en campaña hasta ayer.">
            {datos.clientes.length === 0 ? (
              <Vacio icono="clientes" titulo="Todavía no hay clientes" />
            ) : (
              <div className="tabla-wrap">
                <table className="uso-clientes">
                  <thead>
                    <tr>
                      <th>Cliente</th>
                      <th>Uso</th>
                      <th>Cobertura del registro</th>
                      <th>Último registro</th>
                      <th className="num">Inicios de sesión</th>
                      <th>Último ingreso</th>
                    </tr>
                  </thead>
                  <tbody>
                    {datos.clientes.map((c) => (
                      <tr key={c.id}>
                        <td>
                          <Link to={`/plataforma/clientes/${c.id}`}>{c.nombre}</Link>
                          <small className="muted bloque">{c.lotes_activos ? `${c.lotes_activos} lote${c.lotes_activos === 1 ? "" : "s"} en campaña` : "Sin lote en campaña"}</small>
                        </td>
                        {/* Suspendido va en gris: lo urgente es «Sin registrar». */}
                        <td><Estado valor={c.estado === "SUSPENDIDA" ? "INACTIVO" : c.estado} texto={ESTADOS[c.estado]} /></td>
                        <td>
                          {c.cobertura_pct === null ? (
                            <span className="muted">—</span>
                          ) : (
                            <div className="cobertura">
                              <span className="cobertura-barra" aria-hidden="true"><span style={{ width: `${c.cobertura_pct}%` }} /></span>
                              <span><b>{num(c.cobertura_pct)} %</b> <small className="muted">{num(c.dias_con_registro)} de {num(c.dias_esperados)} días</small></span>
                            </div>
                          )}
                        </td>
                        <td>
                          {hace(c.ultimo_registro)}
                          {c.ultimo_registro && <small className="muted bloque">{fecha(c.ultimo_registro)}</small>}
                        </td>
                        <td className="num">
                          {num(c.ingresos_periodo)}
                          <small className="muted bloque">{num(c.personas_periodo)} de {num(c.personas_total)} persona{c.personas_total === 1 ? "" : "s"}</small>
                        </td>
                        <td>
                          {hace(c.ultimo_ingreso)}
                          {c.ultimo_ingreso && <small className="muted bloque">{fecha(c.ultimo_ingreso)} {c.ultimo_ingreso.slice(11, 16)}</small>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <p className="muted uso-leyenda">
              <b>Al día:</b> registró al menos el {datos.umbrales.al_dia_pct} % de los días. <b>Irregular:</b> registra, pero salta días.{" "}
              <b>Sin registrar:</b> {datos.umbrales.dias_sin_uso} días o más sin registro con un lote en campaña. <b>Sin lote:</b> no tiene lotes en campaña.
            </p>
          </Panel>
        </div>
      )}
    </>
  );
}

const ALTO = 180; // alto del área de barras
const EJE_X = 26; // franja de las fechas, dentro del alto total (nada queda cortado)
const IZQ = 34; // franja de los valores del eje y

/** Máximo «redondo» del eje, con la mitad también entera (las marcas nunca muestran 2,5 como «3»). */
function techo(max: number) {
  if (max <= 10) return Math.max(2, Math.ceil(max / 2) * 2);
  const base = 10 ** Math.floor(Math.log10(max));
  return [2, 4, 6, 10].map((m) => m * base).find((v) => v >= max) ?? 20 * base;
}

/** Barras finas por día, una sola serie (sin leyenda: el título la nombra). Tooltip al pasar o con las flechas. */
function GraficoRegistros({ serie }: { serie: Dia[] }) {
  const caja = useRef<HTMLDivElement>(null);
  const [ancho, setAncho] = useState(640);
  const [activo, setActivo] = useState<number | null>(null);

  useEffect(() => {
    if (!caja.current) return;
    const ro = new ResizeObserver(([e]) => setAncho(Math.max(280, Math.floor(e.contentRect.width))));
    ro.observe(caja.current);
    return () => ro.disconnect();
  }, []);

  const max = techo(Math.max(...serie.map((d) => d.registros), 0));
  const banda = (ancho - IZQ) / serie.length;
  // Barras finas: como mucho 24 px y el 60 % de la banda; el resto es aire (al menos 2 px entre barras).
  const barra = Math.max(1.5, Math.min(24, banda * 0.6, banda - 2));
  const y = (v: number) => ALTO - (v / max) * ALTO;
  const marcas = [0, max / 2, max];
  const hoy = serie.length - 1;
  // Fechas del eje: las que caben (una cada ~64 px), siempre «Hoy» al final y ninguna pegada a ella.
  const caben = Math.max(2, Math.min(7, Math.floor((ancho - IZQ) / 64)));
  const paso = Math.max(1, Math.ceil(serie.length / caben));
  const conFecha = new Set(serie.map((_, i) => i).filter((i) => i === hoy || (i % paso === 0 && hoy - i >= paso / 2)));
  const d = activo !== null ? serie[activo] : null;
  const total = serie.reduce((t, x) => t + x.registros, 0);

  function tecla(e: React.KeyboardEvent) {
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      e.preventDefault();
      setActivo((a) => Math.min(hoy, Math.max(0, (a ?? hoy) + (e.key === "ArrowLeft" ? -1 : 1))));
    }
  }

  return (
    <div className="uso-grafico" ref={caja}>
      <svg
        width={ancho}
        height={ALTO + EJE_X + 8}
        role="img"
        aria-label={`Registros diarios recibidos: ${num(total)} en ${serie.length} días. Usa las flechas para recorrer los días.`}
        tabIndex={0}
        onKeyDown={tecla}
        onFocus={() => setActivo((a) => a ?? hoy)}
        onBlur={() => setActivo(null)}
        onMouseLeave={() => setActivo(null)}
      >
        <g transform="translate(0, 8)">
          {marcas.map((m) => (
            <g key={m}>
              <line x1={IZQ} x2={ancho} y1={y(m)} y2={y(m)} className="uso-grilla" />
              <text x={IZQ - 8} y={y(m)} dy="0.32em" textAnchor="end" className="uso-eje">{num(m)}</text>
            </g>
          ))}
          {serie.map((dia, i) => {
            const x = IZQ + i * banda + (banda - barra) / 2;
            const alto = dia.registros ? Math.max(2, ALTO - y(dia.registros)) : 0;
            const r = Math.min(4, barra / 2, alto);
            const top = ALTO - alto;
            return (
              <g key={dia.fecha}>
                {activo === i && <rect x={IZQ + i * banda} y={0} width={banda} height={ALTO} className="uso-foco" />}
                {alto > 0 && (
                  // Extremo de datos redondeado (4 px), base recta sobre el eje.
                  <path
                    className={i === hoy ? "uso-barra hoy" : "uso-barra"}
                    d={`M${x},${ALTO} V${top + r} Q${x},${top} ${x + r},${top} H${x + barra - r} Q${x + barra},${top} ${x + barra},${top + r} V${ALTO} Z`}
                  />
                )}
                {conFecha.has(i) && (
                  <text x={IZQ + i * banda + banda / 2} y={ALTO + 18} textAnchor={i === 0 ? "start" : i === hoy ? "end" : "middle"} className="uso-eje">
                    {i === hoy ? "Hoy" : dia.fecha.slice(8, 10) + "/" + dia.fecha.slice(5, 7)}
                  </text>
                )}
                {/* Zona de puntero más ancha que la barra: toda la banda del día. */}
                <rect x={IZQ + i * banda} y={0} width={banda} height={ALTO} fill="transparent" onMouseEnter={() => setActivo(i)} />
              </g>
            );
          })}
          <line x1={IZQ} x2={ancho} y1={ALTO} y2={ALTO} className="uso-base" />
        </g>
      </svg>
      {d && activo !== null && (
        <div
          className="uso-tooltip"
          role="status"
          style={{ left: Math.min(Math.max(IZQ + activo * banda + banda / 2, 90), ancho - 90), top: Math.max(0, y(d.registros) - 8) }}
        >
          <strong>{DIAS_SEMANA[new Date(d.fecha + "T12:00").getDay()]} {fecha(d.fecha)}{activo === hoy ? " · en curso" : ""}</strong>
          <span><b>{num(d.registros)}</b> registro{d.registros === 1 ? "" : "s"}</span>
          <span><b>{num(d.clientes)}</b> cliente{d.clientes === 1 ? "" : "s"} registraron</span>
          <span><b>{num(d.ingresos)}</b> inicio{d.ingresos === 1 ? "" : "s"} de sesión</span>
        </div>
      )}
    </div>
  );
}
