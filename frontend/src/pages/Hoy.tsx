import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, num, type Panel as DatosPanel } from "../api";
import { aFecha, agruparPorDia, diaRelativo, fechaLarga, MESES, NOMBRE_CATEGORIA, type DatosHoy, type LoteHoy, type Tarea } from "../agenda";
import { useAuth } from "../auth";
import PrimerosPasos from "../components/PrimerosPasos";
import { Icon, Panel, Vacio, mensajeError, type IconName } from "../components/ui";
import { useLote } from "../lote";

type DiaClima = { fecha: string; codigo: number; maxima: number; minima: number; lluvia_pct: number | null };
type Clima =
  | { disponible: false; motivo: string }
  | { disponible: true; granja: string; ubicacion: string; temperatura: number; humedad: number; viento_kmh: number; codigo: number; de_dia: boolean;
      hora: string; horas?: HoraClima[]; dias: DiaClima[] };
type HoraClima = { hora: number; temperatura: number };
type Noticia = { titulo: string; fuente: string; fecha: string; enlace: string };

/**
 * Primera pantalla del productor y del operario: portada con la granja y el día de crianza, lo que hay que
 * hacer hoy y lo que viene; al costado, el clima de la zona con su pronóstico y las noticias del sector.
 */
export default function Hoy() {
  const { usuario } = useAuth();
  const { loteId, elegir, resumen } = useLote();
  const navegar = useNavigate();
  const [datos, setDatos] = useState<DatosHoy | null>(null);
  const [panel, setPanel] = useState<DatosPanel | null>(null);
  const [error, setError] = useState("");
  // Sin lotes y con la guía a medias, la guía ya dice qué hacer: no hace falta otro aviso.
  const [guiaCompleta, setGuiaCompleta] = useState(true);
  const productor = usuario?.rol === "PRODUCTOR";

  useEffect(() => {
    const cargar = () => api<DatosHoy>("/hoy").then(setDatos).catch((err) => setError(mensajeError(err)));
    cargar();
    window.addEventListener("avismart:cambios", cargar);
    return () => window.removeEventListener("avismart:cambios", cargar);
  }, []);

  // El lote que se mira arriba: el elegido si está activo; si no, el primero activo.
  const lote = datos?.lotes.find((l) => l.id === loteId) ?? datos?.lotes[0] ?? null;

  useEffect(() => {
    if (!productor || !lote) return setPanel(null);
    api<DatosPanel>(`/lotes/${lote.id}/panel`).then(setPanel).catch(() => setPanel(null));
  }, [productor, lote?.id]);

  if (!datos) return <p className="muted">{error || "Cargando…"}</p>;

  const ir = (t: { lote_id: number | null; enlace: string }) => {
    if (t.lote_id) elegir(t.lote_id);
    navegar(t.enlace);
  };

  // Para el operario, el registro del día va primero y grande: es lo que hace todos los días.
  const registro = !productor ? datos.tareas.find((t) => t.id.startsWith("registro-")) : undefined;
  const resto = datos.tareas.filter((t) => t !== registro);
  const varios = datos.lotes.length > 1;
  const granja = lote?.granja ?? resumen?.granja?.nombre ?? "Tu granja avícola";
  const fecha = `${fechaLarga(datos.fecha)} de ${aFecha(datos.fecha).getFullYear()}`.replace(/^./, (c) => c.toUpperCase());

  return (
    <div className="hoy-tablero">
      <div className="hoy-principal">
        <section className="hoy-portada" aria-label="Tu granja hoy">
          <div className="hoy-portada-imagen">
            <img src="/images/avismart-hero-broiler.webp" alt="" />
            <div className="hoy-portada-texto">
              <p className="hoy-portada-dia">{lote && !varios ? <>Hoy · <b>Día {lote.dia_vida} de crianza</b></> : varios ? `Hoy · ${datos.lotes.length} lotes activos` : "Hoy"}</p>
              <h1>{granja}</h1>
              <span>{fecha}</span>
            </div>
            {lote && !varios && <b className="hoy-galpon"><Icon name="granjas" size={16} />{lote.galpon}</b>}
          </div>
          {datos.lotes.length > 0 && (
            <div className="hoy-portada-pie">
              {(varios ? datos.lotes : [lote!]).map((l) => (
                <div key={l.id}>
                  {/* Con un lote, el galpón va arriba en la foto y aquí la etiqueta de la saca; con varios, cada fila dice su galpón. */}
                  {varios ? (
                    <b className="hoy-galpon"><Icon name="granjas" size={16} />{`${l.galpon} · día ${l.dia_vida}`}</b>
                  ) : l.dias_para_saca >= 0 && (
                    <b className="hoy-saca">
                      <Icon name="calendario" size={16} />
                      {l.dias_para_saca === 0 ? "Saca hoy" : `Saca en ${l.dias_para_saca} día${l.dias_para_saca === 1 ? "" : "s"}`}
                    </b>
                  )}
                  <span>{textoSaca(l)}</span>
                </div>
              ))}
            </div>
          )}
        </section>

        {productor && <PrimerosPasos siempre={datos.lotes.length === 0} onEstado={setGuiaCompleta} />}

        {datos.lotes.length === 0 && (!productor || guiaCompleta) && (
          <Panel>
            <Vacio
              icono="lotes"
              titulo="No hay lotes activos"
              texto={productor ? "Abre un lote para empezar a recibir las tareas del día." : "Cuando el productor abra un lote, tus tareas aparecerán aquí."}
              accion={productor && <Link className="btn" to="/lotes">Abrir lote</Link>}
            />
          </Panel>
        )}

        {productor && panel && <IndicadoresHoy panel={panel} />}

        {registro && (
          <section className="hoy-primero">
            <span className="hoy-primero-etiqueta">Primero</span>
            <h2>{registro.titulo}</h2>
            <p>{registro.detalle}</p>
            <button type="button" className="btn grande" onClick={() => ir(registro)}>{registro.accion}</button>
          </section>
        )}

        {datos.lotes.length > 0 && (
          <div className="hoy-columnas">
            <Panel
              titulo={registro ? "También hoy" : "Para hoy"}
              descripcion={resto.length ? "Cada pendiente lleva a la pantalla donde se resuelve." : undefined}
            >
              {resto.length === 0 ? (
                <p className="muted bandeja-al-dia"><Icon name="check" size={16} /> Al día: no hay nada pendiente.</p>
              ) : (
                <ul className="hoy-tareas">
                  {resto.map((t) => <FilaTarea key={t.id} tarea={t} onIr={() => ir(t)} />)}
                </ul>
              )}
            </Panel>

            <Panel titulo="Próximos días" acciones={<Link className="btn small secondary" to="/calendario">Ver calendario</Link>}>
              {datos.proximos.length === 0 ? (
                <p className="muted">Nada programado en los próximos 7 días.</p>
              ) : (
                <ul className="hoy-proximos">
                  {agruparPorDia(datos.proximos).map(([dia, eventos]) => (
                    <li key={dia}>
                      <b>{diaRelativo(dia, datos.fecha)}</b>
                      <div>
                        {eventos.map((e) => (
                          <button type="button" key={e.id} className={`evento ${e.categoria.toLowerCase()}`} onClick={() => ir(e)} title={e.detalle}>
                            <small>{NOMBRE_CATEGORIA[e.categoria]}</small> {e.titulo}
                          </button>
                        ))}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>
        )}
      </div>

      <aside className="hoy-lateral">
        <TarjetaClima loteId={lote?.id ?? null} />
        <Noticias />
      </aside>
    </div>
  );
}

const SEXOS: Record<string, string> = { MIXTO: "mixto", MACHOS: "machos", HEMBRAS: "hembras" };

/** Ilustraciones de las tarjetas (adorno: el dato está en el texto). */
const DIBUJOS = {
  aves: "/images/ilustracion-pollo.svg",
  tipo: "/images/ilustracion-tipo-ave.svg",
};

function Dibujo({ src }: { src: string }) {
  return <img className="kpi-ilustracion" src={src} alt="" aria-hidden="true" loading="lazy" decoding="async" />;
}

type Sofoco = "calor" | "frio" | null;

/** La tarjeta se «aviva» unos segundos al aparecer la alerta y otra vez al pasar el mouse; luego queda quieta. */
function useAvivar(activo: boolean) {
  const [vuelta, setVuelta] = useState(0);
  const [animando, setAnimando] = useState(false);
  useEffect(() => {
    if (!activo) { setAnimando(false); return; }
    setAnimando(true);
    const t = window.setTimeout(() => setAnimando(false), 10000);
    return () => window.clearTimeout(t);
  }, [activo, vuelta]);
  return { animando, avivar: () => { if (activo && !animando) setVuelta((v) => v + 1); } };
}

/** Galpón dibujado en la página (no como imagen) para animar sus partes: con calor suben ondas, el aire vibra y el
    termómetro late; con frío cae escarcha. Fuera de la alerta es el mismo dibujo, quieto. */
function GalponVivo({ clima }: { clima: Sofoco }) {
  return (
    <svg className={`kpi-ilustracion galpon-vivo${clima ? ` ${clima}` : ""}`} viewBox="0 0 128 100" preserveAspectRatio="xMaxYMax meet"
      aria-hidden="true" fill="none" stroke="#17211d" strokeWidth={3.2} strokeLinecap="round" strokeLinejoin="round">
      <defs>
        <filter id="aire-caliente" x="-5%" y="-10%" width="110%" height="120%">
          <feTurbulence type="fractalNoise" baseFrequency="0.015 0.09" numOctaves={1} seed={3}>
            <animate attributeName="baseFrequency" dur="2.6s" values="0.015 0.09;0.015 0.14;0.015 0.09" repeatCount="indefinite" />
          </feTurbulence>
          <feDisplacementMap in="SourceGraphic" scale={2.6} />
        </filter>
      </defs>
      <g className="galpon-edificio">
        <path fill="#17211d" d="M22 26 L86 26 L100 46 L34 46 Z" />
        <path d="M40 30 L50 43 M54 30 L64 43 M68 30 L78 43" stroke="#fff" strokeWidth={2} />
        <path fill="#fff" d="M10 46 L22 26 L34 46 L34 84 L10 84 Z" />
        <rect x="15" y="60" width="13" height="24" fill="#17211d" stroke="none" />
        <rect x="34" y="46" width="64" height="38" fill="#fff" />
        <rect x="39" y="52" width="54" height="14" fill="#f2c230" />
        <path d="M57 52 L57 66 M75 52 L75 66" />
        <path d="M39 75 L48 75 M53 75 L62 75 M67 75 L76 75 M81 75 L90 75" strokeWidth={2.2} />
      </g>
      <rect x="107" y="22" width="9" height="56" rx="4.5" fill="#fff" />
      <path className="termo-liquido" d="M111.5 46 L111.5 80" stroke="#d93a2b" strokeWidth={3.6} />
      <circle className="termo-bulbo" cx="111.5" cy="83" r="6.5" fill="#d93a2b" />
      <path d="M107 32 L103 32 M107 40 L103 40 M107 48 L103 48 M107 56 L103 56" strokeWidth={2} />
      <path d="M4 90 L104 90" />
      {clima === "calor" && (
        <g className="ondas" stroke="#e0662f" strokeWidth={2.6}>
          <path d="M44 22 c-3 -3 3 -6 0 -9 c-3 -3 3 -6 0 -9" />
          <path d="M58 22 c-3 -3 3 -6 0 -9 c-3 -3 3 -6 0 -9" />
          <path d="M72 22 c-3 -3 3 -6 0 -9 c-3 -3 3 -6 0 -9" />
        </g>
      )}
      {clima === "frio" && (
        <g className="copos" stroke="#3b7fc4" strokeWidth={2}>
          <path d="M42 10 v8 M38 14 h8 M39.2 11.2 l5.6 5.6 M44.8 11.2 l-5.6 5.6" />
          <path d="M60 4 v8 M56 8 h8 M57.2 5.2 l5.6 5.6 M62.8 5.2 l-5.6 5.6" />
          <path d="M78 12 v8 M74 16 h8 M75.2 13.2 l5.6 5.6 M80.8 13.2 l-5.6 5.6" />
        </g>
      )}
    </svg>
  );
}

type NivelBodega = "lleno" | "medio" | "poco" | "critico";

/** Cuánto alimento queda según los días que alcanza: «poco» bajo el aviso (ámbar) y «crítico» con 2 días o menos (rojo). */
function nivelBodega(alcanza: number | null | undefined, aviso: number): NivelBodega | null {
  if (alcanza == null) return null;
  if (alcanza <= 2) return "critico";
  if (alcanza < aviso) return "poco";
  if (alcanza < aviso * 2) return "medio";
  return "lleno";
}

/** La pila de sacos dibujada según lo que queda: completa, a la mitad o un solo saco sobre la parihuela. */
const PILAS: Record<NivelBodega, [number, number][]> = {
  lleno: [[16, 64], [50, 64], [84, 64], [33, 47], [67, 47], [50, 30]],
  medio: [[33, 64], [67, 64], [50, 47]],
  poco: [[33, 64], [67, 64]],
  critico: [[50, 64]],
};

function Saco({ x, y, ultimo }: { x: number; y: number; ultimo?: boolean }) {
  const w = 32, h = 15;
  return (
    <g className={ultimo ? "saco-ultimo" : undefined}>
      <path fill="#fff" d={`M${x + 3} ${y + 2} Q${x + w / 2} ${y - 1.5} ${x + w - 3} ${y + 2} Q${x + w + 1} ${y + h / 2} ${x + w - 3} ${y + h - 2} Q${x + w / 2} ${y + h + 1.5} ${x + 3} ${y + h - 2} Q${x - 1} ${y + h / 2} ${x + 3} ${y + 2} Z`} />
      <path d={`M${x + 3} ${y + 2} L${x} ${y - 1} M${x + w - 3} ${y + 2} L${x + w} ${y - 1} M${x + 3} ${y + h - 2} L${x} ${y + h + 1} M${x + w - 3} ${y + h - 2} L${x + w} ${y + h + 1}`} strokeWidth={2.2} />
      <path d={`M${x + w / 2 - 2} ${y + 0.5} L${x + w / 2 - 2} ${y + h - 0.5}`} stroke="#d93a2b" strokeWidth={3.4} />
    </g>
  );
}

/** Sacos dibujados en la página: con poco alimento el último saco se desinfla y se le escapan granos. */
function SacosVivos({ nivel }: { nivel: NivelBodega | null }) {
  const pila = PILAS[nivel ?? "medio"];
  const escaso = nivel === "poco" || nivel === "critico";
  const gx = pila[pila.length - 1][0] + 32; // borde derecho del último saco: de ahí se escapan los granos
  return (
    <svg className="kpi-ilustracion sacos-vivos" viewBox="0 0 128 100" preserveAspectRatio="xMaxYMax meet"
      aria-hidden="true" fill="none" stroke="#17211d" strokeWidth={3.2} strokeLinecap="round" strokeLinejoin="round">
      {pila.map(([x, y], i) => <Saco key={`${x}-${y}`} x={x} y={y} ultimo={escaso && i === pila.length - 1} />)}
      <rect x="12" y="81" width="108" height="5" rx="1" fill="#17211d" stroke="none" />
      <path d="M18 86 L18 91 M66 86 L66 91 M114 86 L114 91" strokeWidth={4.5} />
      {escaso ? (
        <g fill="#a8650a" stroke="none">
          <g className="granos">
            <circle cx={gx} cy="73" r="2.1" />
            <circle cx={gx + 2.5} cy="71" r="1.8" />
            <circle cx={gx - 1} cy="69" r="1.7" />
          </g>
          <circle cx={gx + 5} cy="78.6" r="2.2" />
          <circle cx={gx + 9.5} cy="78.8" r="2" />
          <circle cx={gx + 14} cy="79" r="1.8" />
          <circle cx={gx + 7.5} cy="75.4" r="1.9" />
          <circle cx={gx + 11.8} cy="75.8" r="1.6" />
        </g>
      ) : nivel === "lleno" && (
        <path d="M26 26 L31 31 M20 36 L27 37 M33 18 L34 24" />
      )}
    </svg>
  );
}

/** «Hoy» no repite el Panel del lote: muestra cómo amaneció el galpón y qué vigilar en el día. */
function IndicadoresHoy({ panel }: { panel: DatosPanel }) {
  const { lectura, inventario: bodega } = panel;
  const fueraDeRango = !!lectura && (lectura.temperatura < panel.temp_min || lectura.temperatura > panel.temp_max);
  const clima: Sofoco = !lectura ? null : lectura.temperatura > panel.temp_max ? "calor" : lectura.temperatura < panel.temp_min ? "frio" : null;
  const { animando, avivar } = useAvivar(clima !== null);
  const nivel = bodega ? nivelBodega(bodega.alcanza_dias, bodega.dias_aviso) : null;
  const bodegaViva = useAvivar(nivel === "poco" || nivel === "critico");
  const sexo = panel.lote.sexo ? SEXOS[panel.lote.sexo] : null;
  return (
    <div className="kpis">
      <article className="kpi kpi-dibujo tono-verde">
        <Dibujo src={DIBUJOS.aves} />
        <div><span>Aves vivas</span><strong>{num(panel.aves_vivas)}</strong><em>de {num(panel.lote.poblacion_inicial)} alojadas</em></div>
      </article>
      <article className="kpi kpi-dibujo tono-durazno">
        <Dibujo src={DIBUJOS.tipo} />
        <div><span>Tipo de ave</span><strong>{panel.lote.linea}</strong><em>Pollo de engorde{sexo ? ` · ${sexo}` : ""}</em></div>
      </article>
      {/* Toda la tarjeta es un enlace: con alerta abre la alerta lista para atender; si no, el panel del lote. */}
      <Link
        className={`kpi kpi-dibujo kpi-enlace tono-azul${clima ? ` riesgo ${clima}` : ""}${animando ? " animando" : ""}`}
        to={clima ? `/alertas?tipo=AMBIENTE&lote=${panel.lote.id}` : "/panel"}
        aria-label={clima ? `Ambiente del galpón: ${clima === "calor" ? "hace calor" : "hace frío"}, atender la alerta` : "Ambiente del galpón: ver el panel del lote"}
        onMouseEnter={avivar}
        onFocus={avivar}
      >
        <GalponVivo clima={clima} />
        <div>
          <span>Ambiente del galpón</span>
          {lectura ? (
            <>
              <strong>{num(lectura.temperatura, 1)} °C · {num(lectura.humedad)} %</strong>
              <em>{fueraDeRango ? "Fuera" : "Dentro"} del rango {num(panel.temp_min)}–{num(panel.temp_max)} °C · {cuandoLectura(lectura.fecha_hora)}</em>
            </>
          ) : (
            <><strong>Sin lectura</strong><em>Rango para su edad: {num(panel.temp_min)}–{num(panel.temp_max)} °C</em></>
          )}
          {clima && <b className="kpi-accion">Atender ahora →</b>}
        </div>
      </Link>
      <article
        className={`kpi kpi-dibujo tono-trigo${nivel === "critico" ? " riesgo critico" : nivel === "poco" ? " ambar" : ""}${bodegaViva.animando ? " animando" : ""}`}
        onMouseEnter={bodegaViva.avivar}
      >
        <SacosVivos nivel={nivel} />
        <div>
          <span>Alimento en bodega</span>
          {bodega && bodega.alcanza_dias != null ? (
            <>
              <strong>{num(bodega.alcanza_dias, 1)} días</strong>
              <em>{bodega.sacos != null ? `${num(bodega.sacos, 1)} sacos` : `${num(bodega.existencias_kg)} kg`} en {bodega.bodega.nombre}</em>
            </>
          ) : (
            <><strong>Sin datos</strong><em>Anota el alimento que tienes en la bodega</em></>
          )}
        </div>
      </article>
    </div>
  );
}

/** «hoy 07:30», «ayer 18:00» o «08/12». */
function cuandoLectura(iso: string) {
  const d = new Date(iso);
  const hoy = new Date();
  const dias = Math.round((new Date(hoy.toDateString()).getTime() - new Date(d.toDateString()).getTime()) / 86400000);
  const hora = d.toLocaleTimeString("es-PE", { hour: "2-digit", minute: "2-digit" });
  if (dias === 0) return `hoy ${hora}`;
  if (dias === 1) return `ayer ${hora}`;
  return d.toLocaleDateString("es-PE", { day: "2-digit", month: "2-digit" });
}

/** «Saca prevista el martes 15 de diciembre (en 2 días)». */
function textoSaca(l: LoteHoy) {
  if (l.dias_para_saca === 0) return "Saca prevista hoy";
  if (l.dias_para_saca > 0) return `Saca prevista el ${fechaLarga(l.fecha_saca)} (en ${l.dias_para_saca} día${l.dias_para_saca === 1 ? "" : "s"})`;
  return `La saca estaba prevista el ${fechaLarga(l.fecha_saca)} (hace ${-l.dias_para_saca} día${l.dias_para_saca === -1 ? "" : "s"})`;
}

type Cae = "llovizna" | "lluvia" | "fuerte" | "nieve" | "granizo";
type Tiempo = { texto: string; icono: IconName; tono: string; cae?: Cae; rayo?: boolean };

/** Código del tiempo (WMO, el que usa Open-Meteo) en palabras, con su ícono y cómo se dibuja el cielo:
    el tono del cielo, qué cae (llovizna, lluvia, lluvia fuerte, nieve o granizo) y si hay rayos. */
function tiempo(codigo: number, deDia = true): Tiempo {
  const T = (texto: string, icono: IconName, tono: string, cae?: Cae, rayo?: boolean): Tiempo => ({ texto, icono, tono, cae, rayo });
  switch (codigo) {
    case 0: return T("Despejado", deDia ? "sol" : "luna", deDia ? "despejado" : "noche");
    case 1: return T("Mayormente despejado", deDia ? "solNube" : "luna", deDia ? "parcial" : "noche-parcial");
    case 2: return T("Parcialmente nublado", deDia ? "solNube" : "nube", deDia ? "parcial" : "noche-parcial");
    case 3: return T("Nublado", "nube", "nublado");
    case 45: return T("Neblina", "niebla", "neblina");
    case 48: return T("Neblina con escarcha", "niebla", "neblina");
    case 51: return T("Llovizna ligera", "llovizna", "llovizna", "llovizna");
    case 53: return T("Llovizna", "llovizna", "llovizna", "llovizna");
    case 55: return T("Llovizna intensa", "llovizna", "llovizna", "llovizna");
    case 56: case 57: return T("Llovizna helada", "llovizna", "llovizna", "llovizna");
    case 61: return T("Lluvia ligera", "lluvia", "lluvia", "lluvia");
    case 63: return T("Lluvia", "lluvia", "lluvia", "lluvia");
    case 65: return T("Lluvia fuerte", "lluviaFuerte", "lluvia", "fuerte");
    case 66: case 67: return T("Lluvia helada", "lluvia", "lluvia", "lluvia");
    case 71: return T("Nevada ligera", "nieve", "nieve", "nieve");
    case 73: return T("Nevada", "nieve", "nieve", "nieve");
    case 75: return T("Nevada fuerte", "nieve", "nieve", "nieve");
    case 77: return T("Nieve granulada", "nieve", "nieve", "nieve");
    case 80: return T("Chubascos ligeros", "lluvia", "lluvia", "lluvia");
    case 81: return T("Chubascos", "lluvia", "lluvia", "lluvia");
    case 82: return T("Chubascos fuertes", "lluviaFuerte", "lluvia", "fuerte");
    case 85: case 86: return T("Chubascos de nieve", "nieve", "nieve", "nieve");
    case 95: return T("Tormenta eléctrica", "tormenta", "tormenta", "lluvia", true);
    case 96: case 99: return T("Tormenta con granizo", "granizo", "tormenta", "granizo", true);
    default: return T("Variable", "nube", "nublado");
  }
}

const DIAS_CORTOS = ["Domingo", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado"];
const grados = (n: number) => `${Math.round(n)}°`;

/** Nubes del cielo según el tiempo: cuántas, de qué color y qué tan densas (despejado no lleva ninguna). */
type NubeCielo = { x: number; y: number; ancho: number; opacidad: number; color: string };
const nubes = (color: string, opacidad: number, n: 2 | 3): NubeCielo[] =>
  [{ x: -8, y: 2, ancho: 118, opacidad, color }, { x: 42, y: 12, ancho: 128, opacidad, color }, { x: 76, y: -4, ancho: 90, opacidad: opacidad * .8, color }].slice(3 - n);
const NUBES: Record<string, NubeCielo[]> = {
  despejado: [],
  noche: [],
  parcial: [{ x: 56, y: 10, ancho: 96, opacidad: .95, color: "#fff" }, { x: 80, y: 34, ancho: 56, opacidad: .8, color: "#fff" }],
  "noche-parcial": [{ x: 44, y: 22, ancho: 96, opacidad: .3, color: "#c9d3e6" }, { x: 74, y: 40, ancho: 56, opacidad: .25, color: "#c9d3e6" }],
  nublado: nubes("#eef2f6", .9, 3),
  neblina: nubes("#f1f4f7", .45, 2),
  llovizna: nubes("#e3e9f0", .85, 3),
  lluvia: nubes("#c9d3de", .9, 3),
  tormenta: nubes("#8e9bab", .95, 3),
  nieve: nubes("#f4f7fa", .9, 3),
};

function Nube({ x, y, ancho, opacidad, color }: NubeCielo) {
  return (
    <svg className="clima-nube" viewBox="0 0 120 60" style={{ left: `${x}%`, top: y, width: ancho, opacity: opacidad }} aria-hidden="true">
      <path d="M30 54 C12 54 6 38 18 31 C15 16 34 9 45 18 C51 3 78 3 84 20 C100 15 113 30 104 41 C114 48 106 58 94 54 Z" fill={color} />
    </svg>
  );
}

/** Lo que cae del cielo, dibujado como un patrón: la llovizna son gotitas cortas y ralas; la lluvia, trazos más largos;
    la lluvia fuerte, trazos largos y tupidos; la nieve, copos; el granizo, bolitas con lluvia. */
function Precipitacion({ cae }: { cae: Cae }) {
  const trazo = (largo: number, ancho: number, opacidad: number, puntos: [number, number][]) =>
    puntos.map(([x, y], i) => <line key={i} x1={x} y1={y} x2={x - largo * .25} y2={y + largo} stroke="#fff" strokeWidth={ancho} strokeOpacity={opacidad} strokeLinecap="round" />);
  const bolitas = (r: number, relleno: string, borde: string | null, puntos: [number, number][]) =>
    puntos.map(([x, y], i) => <circle key={i} cx={x} cy={y} r={r + (i % 2) * .5} fill={relleno} stroke={borde ?? "none"} strokeWidth={.8} />);
  const patron: Record<Cae, { w: number; h: number; dibujo: React.ReactNode }> = {
    llovizna: { w: 30, h: 26, dibujo: trazo(3, 1.1, .7, [[4, 3], [18, 9], [9, 16], [24, 20], [28, 2]]) },
    lluvia: { w: 40, h: 46, dibujo: trazo(10, 1.3, .6, [[6, 2], [26, 12], [16, 26], [36, 32]]) },
    fuerte: { w: 18, h: 30, dibujo: trazo(16, 1.8, .85, [[5, 1], [14, 9], [9, 17], [17, 21]]) },
    nieve: { w: 34, h: 34, dibujo: bolitas(1.8, "rgba(255,255,255,.95)", null, [[5, 5], [21, 11], [12, 21], [29, 26], [3, 30]]) },
    granizo: {
      w: 40, h: 40,
      dibujo: <>{trazo(10, 1.2, .5, [[8, 2], [30, 16], [4, 26]])}{bolitas(2.4, "#f4f7fa", "rgba(110,130,150,.7)", [[20, 8], [14, 30]])}</>,
    },
  };
  const { w, h, dibujo } = patron[cae];
  return (
    <svg className="clima-cae" aria-hidden="true">
      <defs><pattern id={`clima-cae-${cae}`} width={w} height={h} patternUnits="userSpaceOnUse">{dibujo}</pattern></defs>
      <rect width="100%" height="100%" fill={`url(#clima-cae-${cae})`} />
    </svg>
  );
}

/** Rayo bajo las nubes cuando hay tormenta eléctrica. */
function Rayo() {
  return (
    <svg className="clima-rayo" viewBox="0 0 24 40" aria-hidden="true">
      <path d="M15 0 L3 22 H11 L7 40 L22 14 H13 L18 0 Z" fill="#ffe066" />
    </svg>
  );
}

/** Une los puntos con una curva suave (Catmull-Rom pasada a Bézier). */
function curvaSuave(p: [number, number][]) {
  const r = (n: number) => Math.round(n * 100) / 100;
  let d = `M${r(p[0][0])} ${r(p[0][1])}`;
  for (let i = 0; i < p.length - 1; i++) {
    const p0 = p[i - 1] ?? p[i], p1 = p[i], p2 = p[i + 1], p3 = p[i + 2] ?? p2;
    d += ` C${r(p1[0] + (p2[0] - p0[0]) / 6)} ${r(p1[1] + (p2[1] - p0[1]) / 6)} ${r(p2[0] - (p3[0] - p1[0]) / 6)} ${r(p2[1] - (p3[1] - p1[1]) / 6)} ${r(p2[0])} ${r(p2[1])}`;
  }
  return d;
}

/** Temperatura de hoy hora por hora: la curva, la máxima y la mínima marcadas, y un punto en la hora actual.
    Al pasar el mouse dice la temperatura de cada hora. */
function CurvaDelDia({ horas, horaActual }: { horas: HoraClima[]; horaActual: number }) {
  const [sobre, setSobre] = useState<HoraClima | null>(null);
  if (horas.length < 2) return null;
  const temps = horas.map((h) => h.temperatura);
  const min = Math.min(...temps), max = Math.max(...temps);
  const X = (h: number) => (h / 23) * 100;
  const Y = (t: number) => 30 + (1 - (t - min) / (max - min || 1)) * 50;
  const puntos = horas.map((h) => [X(h.hora), Y(h.temperatura)] as [number, number]);
  const linea = curvaSuave(puntos);
  const alta = horas[temps.indexOf(max)], baja = horas[temps.indexOf(min)];
  const tempEn = (h: number) => {
    const a = [...horas].reverse().find((x) => x.hora <= h) ?? horas[0];
    const b = horas.find((x) => x.hora >= h) ?? horas[horas.length - 1];
    return a.hora === b.hora ? a.temperatura : a.temperatura + ((b.temperatura - a.temperatura) * (h - a.hora)) / (b.hora - a.hora);
  };
  const enHora = (e: React.MouseEvent<HTMLDivElement>) => {
    const caja = e.currentTarget.getBoundingClientRect();
    const h = Math.round(((e.clientX - caja.left) / caja.width) * 23);
    setSobre(horas.find((x) => x.hora === h) ?? null);
  };
  const hh = (h: number) => `${String(h).padStart(2, "0")}:00`;
  return (
    <div className="clima-curva" onMouseMove={enHora} onMouseLeave={() => setSobre(null)}
      role="img" aria-label={`Temperatura de hoy: mínima ${grados(min)} a las ${hh(baja.hora)}, máxima ${grados(max)} a las ${hh(alta.hora)}`}>
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        <defs>
          <linearGradient id="clima-curva-relleno" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#ffd34d" stopOpacity=".8" />
            <stop offset="1" stopColor="#ffd34d" stopOpacity=".28" />
          </linearGradient>
        </defs>
        <path className="clima-curva-area" d={`${linea} L100 100 L0 100 Z`} fill="url(#clima-curva-relleno)" />
        <path className="clima-curva-linea" d={linea} vectorEffect="non-scaling-stroke" />
      </svg>
      <span className="clima-curva-etiqueta" style={{ left: `${X(alta.hora)}%`, top: `${Y(max)}%` }}>{grados(max)}</span>
      <span className="clima-curva-etiqueta baja" style={{ left: `${Math.max(6, X(baja.hora))}%`, top: `${Y(min)}%` }}>{grados(min)}</span>
      {!sobre && <span className="clima-curva-punto" style={{ left: `${X(horaActual)}%`, top: `${Y(tempEn(horaActual))}%` }} />}
      {sobre && (
        <>
          <span className="clima-curva-punto" style={{ left: `${X(sobre.hora)}%`, top: `${Y(sobre.temperatura)}%` }} />
          <span className="clima-curva-dato" style={{ left: `${Math.min(84, Math.max(16, X(sobre.hora)))}%` }}>
            {hh(sobre.hora)} · {grados(sobre.temperatura)}
          </span>
        </>
      )}
    </div>
  );
}

/** Clima de la zona: un cielo según el tiempo, la temperatura y la curva del día; debajo, los 3 días siguientes. */
function TarjetaClima({ loteId }: { loteId: number | null }) {
  const [clima, setClima] = useState<Clima | null>(null);

  useEffect(() => {
    api<Clima>(loteId ? `/hoy/clima?lote_id=${loteId}` : "/hoy/clima")
      .then(setClima)
      .catch(() => setClima({ disponible: false, motivo: "No se pudo consultar el clima de la zona en este momento." }));
  }, [loteId]);

  const actual = clima?.disponible ? tiempo(clima.codigo, clima.de_dia) : null;
  const tono = actual?.tono ?? "nublado";
  const horaActual = clima?.disponible ? Number(clima.hora.slice(11, 13)) + Number(clima.hora.slice(14, 16)) / 60 : 0;

  return (
    <section className="clima-tarjeta" aria-label="Clima de la zona">
      {/* De noche, si no está despejado, el cielo se oscurece con un velo. */}
      <div className={`clima-cielo ${tono}${clima?.disponible && !clima.de_dia && !tono.startsWith("noche") ? " de-noche" : ""}`}>
        {tono === "neblina" && <div className="clima-niebla" aria-hidden="true"><span /><span /><span /></div>}
        {actual?.cae && <Precipitacion cae={actual.cae} />}
        {(NUBES[tono] ?? NUBES.nublado).map((n, i) => <Nube key={i} {...n} />)}
        {actual?.rayo && <Rayo />}
        <div className="clima-banda">
          {clima?.disponible && actual ? (
            <>
              <div className="clima-ahora">
                <strong>{grados(clima.temperatura)}<sup>C</sup></strong>
                <span>{actual.texto}{clima.ubicacion ? ` · ${clima.ubicacion.split(",")[0]}` : ""}</span>
              </div>
              {clima.horas && <CurvaDelDia horas={clima.horas} horaActual={horaActual} />}
            </>
          ) : (
            <p className="clima-estado">{clima ? (clima as { motivo: string }).motivo : "Consultando el clima…"}</p>
          )}
        </div>
      </div>
      {clima?.disponible && (
        <ul className="clima-dias">
          {clima.dias.slice(1).map((d) => {
            const t = tiempo(d.codigo);
            return (
              <li key={d.fecha}>
                <span>{DIAS_CORTOS[aFecha(d.fecha).getDay()]}</span>
                <span className="clima-dia-icono" title={t.texto}><Icon name={t.icono} size={18} />{d.lluvia_pct ? <small>{d.lluvia_pct} %</small> : null}</span>
                <b>{grados(d.maxima)}</b>
                <em>{grados(d.minima)}</em>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

/** Noticias recientes del sector avícola peruano; cada una se abre en su medio, en otra pestaña. */
function Noticias() {
  const [datos, setDatos] = useState<{ noticias: Noticia[]; mas: string } | null>(null);
  const [fallo, setFallo] = useState(false);

  useEffect(() => {
    api<{ noticias: Noticia[]; mas: string }>("/hoy/noticias").then(setDatos).catch(() => setFallo(true));
  }, []);

  return (
    <Panel titulo="Noticias del sector">
      {!datos && !fallo && <p className="muted">Cargando…</p>}
      {(fallo || datos?.noticias.length === 0) && <p className="muted">No se pudieron cargar las noticias. Revisa la conexión a Internet.</p>}
      {datos && datos.noticias.length > 0 && (
        <ul className="noticias">
          {datos.noticias.map((n) => (
            <li key={n.enlace}>
              <small>{n.fuente} · {aFecha(n.fecha).getDate()} {MESES[aFecha(n.fecha).getMonth()].slice(0, 3)}</small>
              <a href={n.enlace} target="_blank" rel="noopener noreferrer">{n.titulo}</a>
            </li>
          ))}
        </ul>
      )}
      {datos && <a className="noticias-mas" href={datos.mas} target="_blank" rel="noopener noreferrer">Ver más noticias</a>}
    </Panel>
  );
}

function FilaTarea({ tarea, onIr }: { tarea: Tarea; onIr: () => void }) {
  return (
    // Toda la fila responde al clic (el botón sigue siendo el que se usa con teclado: su clic llega a la fila).
    <li className={`hoy-tarea ${tarea.prioridad.toLowerCase()}`} onClick={onIr}>
      <span className="hoy-punto" aria-hidden="true" />
      <div>
        <b>{tarea.titulo}</b>
        <span>{tarea.detalle}</span>
      </div>
      <button type="button" className="btn small secondary">{tarea.accion}</button>
    </li>
  );
}
