import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, hoyLocal } from "../api";
import {
  aFecha, agruparPorDia, aIso, CATEGORIAS, DIAS_CORTOS, diaRelativo, fechaLarga, MESES, NOMBRE_CATEGORIA, sumarDias,
  type Categoria, type Evento,
} from "../agenda";
import { Icon, PageHeader, Panel, mensajeError } from "../components/ui";
import { useLote } from "../lote";

const MAX_EN_CELDA = 3;

/** Primer lunes visible del mes (la grilla empieza en lunes). */
function inicioGrilla(mes: Date) {
  const primero = new Date(mes.getFullYear(), mes.getMonth(), 1);
  return sumarDias(primero, -((primero.getDay() + 6) % 7));
}

export default function Calendario() {
  const hoy = hoyLocal();
  const { elegir } = useLote();
  const navegar = useNavigate();
  const [mes, setMes] = useState(() => { const d = aFecha(hoy); return new Date(d.getFullYear(), d.getMonth(), 1); });
  const [vista, setVista] = useState<"mes" | "agenda">(() => (window.matchMedia?.("(max-width: 700px)").matches ? "agenda" : "mes"));
  const [eventos, setEventos] = useState<Evento[] | null>(null);
  const [error, setError] = useState("");
  const [ocultas, setOcultas] = useState<Categoria[]>([]);
  const [galpon, setGalpon] = useState("");
  const [elegido, setElegido] = useState(hoy);

  const desde = inicioGrilla(mes);
  const hasta = sumarDias(desde, 41);

  useEffect(() => {
    setEventos(null);
    api<{ eventos: Evento[] }>(`/agenda?desde=${aIso(desde)}&hasta=${aIso(hasta)}`)
      .then((d) => { setEventos(d.eventos); setError(""); })
      .catch((err) => setError(mensajeError(err)));
    // desde y hasta salen del mes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mes]);

  const galpones = useMemo(() => [...new Set((eventos ?? []).map((e) => e.galpon).filter(Boolean) as string[])].sort(), [eventos]);
  const visibles = (eventos ?? []).filter((e) => !ocultas.includes(e.categoria) && (!galpon || !e.galpon || e.galpon === galpon));
  const porDia = new Map(agruparPorDia(visibles));

  // Con un solo galpón, repetir su nombre en cada casilla no aporta: se quita para que quepa el resto.
  const corto = (e: Evento) => (galpones.length <= 1 && e.galpon ? e.titulo.replace(` · ${e.galpon}`, "") : e.titulo);
  const moverMes = (n: number) => setMes((m) => new Date(m.getFullYear(), m.getMonth() + n, 1));
  const irHoy = () => { const d = aFecha(hoy); setMes(new Date(d.getFullYear(), d.getMonth(), 1)); setElegido(hoy); };
  const abrir = (e: Evento) => { if (e.lote_id) elegir(e.lote_id); navegar(e.enlace); };
  const alternar = (c: Categoria) => setOcultas((o) => (o.includes(c) ? o.filter((x) => x !== c) : [...o, c]));

  const delMes = visibles.filter((e) => aFecha(e.fecha).getMonth() === mes.getMonth());
  const delDia = porDia.get(elegido) ?? [];

  return (
    <>
      <PageHeader
        titulo="Calendario"
        descripcion="Vacunas, visitas, laboratorio, carencias, cambios de alimento, saca y vacío sanitario. Salen solos de los datos de cada lote."
      />

      <div className="cal-barra">
        <div className="cal-navegar">
          <button type="button" className="icon-btn" aria-label="Mes anterior" onClick={() => moverMes(-1)}>‹</button>
          <h2>{MESES[mes.getMonth()].replace(/^./, (c) => c.toUpperCase())} {mes.getFullYear()}</h2>
          <button type="button" className="icon-btn" aria-label="Mes siguiente" onClick={() => moverMes(1)}>›</button>
          <button type="button" className="btn small secondary" onClick={irHoy}>Hoy</button>
        </div>
        <div className="cal-vistas" role="group" aria-label="Vista">
          <button type="button" className={vista === "mes" ? "activo" : ""} aria-pressed={vista === "mes"} onClick={() => setVista("mes")}>Mes</button>
          <button type="button" className={vista === "agenda" ? "activo" : ""} aria-pressed={vista === "agenda"} onClick={() => setVista("agenda")}>Agenda</button>
        </div>
      </div>

      <div className="cal-filtros">
        <span className="muted">Mostrar:</span>
        {CATEGORIAS.map((c) => (
          <label key={c.id} className={`cal-chip ${c.id.toLowerCase()}`}>
            <input type="checkbox" checked={!ocultas.includes(c.id)} onChange={() => alternar(c.id)} /> {c.nombre}
          </label>
        ))}
        {galpones.length > 1 && (
          <label className="cal-galpon">
            Galpón
            <select value={galpon} onChange={(e) => setGalpon(e.target.value)}>
              <option value="">Todos</option>
              {galpones.map((g) => <option key={g}>{g}</option>)}
            </select>
          </label>
        )}
      </div>

      {error && <div className="aviso riesgo"><Icon name="aviso" /><span>{error}</span></div>}
      {!eventos && !error && <p className="muted">Cargando…</p>}
      {eventos?.length === 0 && (
        <div className="aviso info">
          <Icon name="calendario" />
          <span>No hay fechas en estas semanas. Aparecen solas al abrir un lote: vacunas, cambios de alimento, saca y vacío sanitario.</span>
        </div>
      )}

      {eventos && vista === "mes" && (
        <div className="cal-mes">
          <div className="cal-grilla-marco">
            <div className="cal-grilla" role="grid" aria-label="Días del mes">
              {DIAS_CORTOS.map((d) => <div key={d} className="cal-cabeza" role="columnheader">{d}</div>)}
              {Array.from({ length: 42 }, (_, i) => {
                const dia = sumarDias(desde, i);
                const iso = aIso(dia);
                const lista = porDia.get(iso) ?? [];
                const clases = ["cal-celda", dia.getMonth() !== mes.getMonth() && "fuera", iso === hoy && "hoy", iso === elegido && "elegido"].filter(Boolean).join(" ");
                return (
                  <button type="button" key={iso} className={clases} role="gridcell" aria-label={`${fechaLarga(iso)}: ${lista.length} evento(s)`} onClick={() => setElegido(iso)}>
                    <span className="cal-num">{dia.getDate()}</span>
                    {lista.slice(0, MAX_EN_CELDA).map((e) => (
                      <span key={e.id} className={`evento ${e.categoria.toLowerCase()}`}>{corto(e)}</span>
                    ))}
                    {lista.length > MAX_EN_CELDA && <span className="cal-mas">+{lista.length - MAX_EN_CELDA} más</span>}
                  </button>
                );
              })}
            </div>
          </div>

          <Panel className="cal-detalle" titulo={diaRelativo(elegido, hoy) === "Hoy" ? `Hoy · ${fechaLarga(elegido)}` : fechaLarga(elegido).replace(/^./, (c) => c.toUpperCase())}>
            {delDia.length === 0 ? (
              <p className="muted">Nada programado este día.</p>
            ) : (
              <ul className="cal-eventos">
                {delDia.map((e) => <FilaEvento key={e.id} evento={e} onAbrir={() => abrir(e)} />)}
              </ul>
            )}
          </Panel>
        </div>
      )}

      {eventos && vista === "agenda" && (
        <Panel>
          {delMes.length === 0 ? (
            <p className="muted">Nada programado en {MESES[mes.getMonth()]}.</p>
          ) : (
            <div className="cal-agenda">
              {agruparPorDia(delMes).map(([dia, lista]) => (
                <section key={dia} className={dia === hoy ? "hoy" : dia < hoy ? "pasado" : ""}>
                  <h3>{diaRelativo(dia, hoy)}{["Hoy", "Mañana", "Ayer"].includes(diaRelativo(dia, hoy)) ? ` · ${fechaLarga(dia)}` : ""}</h3>
                  <ul className="cal-eventos">
                    {lista.map((e) => <FilaEvento key={e.id} evento={e} onAbrir={() => abrir(e)} />)}
                  </ul>
                </section>
              ))}
            </div>
          )}
        </Panel>
      )}
    </>
  );
}

function FilaEvento({ evento: e, onAbrir }: { evento: Evento; onAbrir: () => void }) {
  return (
    <li className={`cal-evento ${e.categoria.toLowerCase()}`}>
      <small>{NOMBRE_CATEGORIA[e.categoria]}{e.galpon ? ` · ${e.galpon}` : e.granja ? ` · ${e.granja}` : ""}</small>
      <b>{e.titulo}</b>
      {e.detalle && <span>{e.detalle}</span>}
      <button type="button" className="link-button" onClick={onAbrir}>Abrir <Icon name="flecha" size={13} /></button>
    </li>
  );
}
