import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fecha, haceCuanto, num, type ClimaExterior, type CostosLote, type Panel, type RegistroDia } from "../api";
import CostosResumen from "../components/CostosResumen";
import CorregirRegistro, { dentroDelPlazo, puedeCorregir } from "../components/CorregirRegistro";
import { useAuth } from "../auth";
import { Ayuda, Campo, DrawerForm, Icon, PageHeader, Panel as Caja, Seccion, Vacio, mensajeError, useToast } from "../components/ui";
import BajasPorCausa from "../components/BajasPorCausa";
import { DescargasLote } from "../components/Descargas";
import { useLote } from "../lote";
import { valorCampo } from "../textos";
import { EstadoSensor } from "../components/SensorGalpon";

const SEGUNDOS_EN_VIVO = 60;

const DICTAMEN: Record<string, string> ={ NORMAL: "Normal", VISITA: "Visita programada", BROTE: "Posible brote" };

/** Fecha y hora local "AAAA-MM-DDTHH:MM" desplazada en días (para los límites del campo de hora). */
function horaLocal(dias: number) {
  const d = new Date(Date.now() + dias * 86_400_000);
  const dos = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}T${dos(d.getHours())}:${dos(d.getMinutes())}`;
}

export default function PanelPage() {
  const { usuario } = useAuth();
  const { loteId } = useLote();
  const avisar = useToast();
  const [panel, setPanel] = useState<Panel | null>(null);
  const [error, setError] = useState("");
  const [clima, setClima] = useState(false);
  const [descargas, setDescargas] = useState(false);
  const [temp, setTemp] = useState("");
  const [humedad, setHumedad] = useState("");
  // Vacío = la lectura es de ahora.
  const [cuando, setCuando] = useState("");
  const [guardando, setGuardando] = useState(false);
  const [exterior, setExterior] = useState<ClimaExterior | null>(null);
  // Solo el productor ve los costos.
  const [costos, setCostos] = useState<CostosLote | null>(null);

  const [actualizado, setActualizado] = useState<Date | null>(null);
  const [corrigiendo, setCorrigiendo] = useState<RegistroDia | null>(null);

  async function cargar() {
    if (!loteId) return;
    setPanel(await api<Panel>(`/lotes/${loteId}/panel`));
    setActualizado(new Date());
  }

  useEffect(() => {
    cargar().catch((err) => setError(mensajeError(err)));
    // El clima de la zona llega aparte: si el servicio externo tarda, el panel no espera.
    setExterior(null);
    if (loteId) api<ClimaExterior>(`/lotes/${loteId}/clima-exterior`).then(setExterior).catch(() => undefined);
    setCostos(null);
    if (loteId && usuario?.rol === "PRODUCTOR") api<CostosLote>(`/lotes/${loteId}/costos`).then(setCostos).catch(() => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loteId]);

  // En vivo: mientras el lote está en campaña y la pestaña se ve, el panel se actualiza solo (el sensor envía una
  // lectura por minuto) y también al volver a la pestaña. Si una actualización falla, queda lo último mostrado.
  const enCampana = panel?.lote.estado === "ACTIVO";
  useEffect(() => {
    if (!loteId || !enCampana) return;
    const refrescar = () => {
      if (document.visibilityState !== "visible") return;
      cargar().catch(() => undefined);
      if (usuario?.rol === "PRODUCTOR") api<CostosLote>(`/lotes/${loteId}/costos`).then(setCostos).catch(() => undefined);
    };
    const reloj = window.setInterval(refrescar, SEGUNDOS_EN_VIVO * 1000);
    document.addEventListener("visibilitychange", refrescar);
    return () => {
      window.clearInterval(reloj);
      document.removeEventListener("visibilitychange", refrescar);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loteId, enCampana]);

  async function guardarClima() {
    if (!loteId) return;
    setError("");
    setGuardando(true);
    try {
      const data = await api<{ alertas: { mensaje: string }[] }>(`/lotes/${loteId}/clima`, {
        method: "POST",
        body: JSON.stringify({ temperatura: Number(temp), humedad: Number(humedad), fecha_hora: cuando || null }),
      });
      setClima(false);
      setTemp("");
      setHumedad("");
      setCuando("");
      avisar(data.alertas.length ? data.alertas[0].mensaje : "Lectura guardada. El galpón sigue dentro del rango.", data.alertas.length ? "riesgo" : "ok");
      await cargar();
    } catch (err) {
      setError(mensajeError(err, "No se guardó la lectura"));
    } finally {
      setGuardando(false);
    }
  }

  if (!panel) return <p className="muted">{error || "Cargando el lote…"}</p>;
  const rol = usuario?.rol ?? "";
  const activo = panel.lote.estado === "ACTIVO";
  const puedeClima = activo && ["PRODUCTOR", "OPERARIO"].includes(rol);
  const puedeRegistrar = activo && ["PRODUCTOR", "OPERARIO"].includes(rol);
  const puedeExportar = ["PRODUCTOR", "VETERINARIO"].includes(rol);
  // El último pesaje se compara con la curva del día en que se pesó, no con la de hoy.
  const pesaje = [...panel.serie].reverse().find((p) => p.peso != null) ?? null;
  const diferencia = pesaje?.peso ? (pesaje.peso / pesaje.esperado - 1) * 100 : 0;
  const pesoBajo = pesaje !== null && diferencia < -10;
  const diasSinPesar = pesaje ? panel.dia_vida - pesaje.dia : null;
  const inv = panel.inventario;
  const pocoAlimento = activo && inv?.alcanza_dias != null && inv.alcanza_dias < inv.dias_aviso;
  const atencion = panel.carencias.length + panel.vacunas_vencidas.length + (pocoAlimento ? 1 : 0);

  return (
    <>
      <PageHeader
        eyebrow={`${panel.lote.galpon} · ${panel.lote.linea}`}
        titulo={`Día ${panel.dia_vida}${activo ? "" : " · lote cerrado"}`}
        descripcion={[
          `${num(panel.lote.poblacion_inicial)} pollitos${panel.lote.sexo ? ` ${panel.lote.sexo.toLowerCase()}` : ""}`,
          `ingreso ${fecha(panel.lote.fecha_ingreso)}`,
          panel.lote.proveedor ? `origen ${panel.lote.proveedor}` : null,
          panel.lote.edad_saca_dias ? `saca prevista día ${panel.lote.edad_saca_dias} (${num(panel.lote.peso_objetivo_g)} g)` : null,
          panel.alimento_hoy ? `alimento: ${panel.alimento_hoy.nombre}` : null,
          activo && actualizado ? `en vivo, actualizado a las ${actualizado.toLocaleTimeString("es-PE", { hour: "2-digit", minute: "2-digit" })}` : null,
        ].filter(Boolean).join(" · ")}
        acciones={
          <>
            {puedeExportar && (
              <button className="btn secondary" type="button" onClick={() => setDescargas(true)}><Icon name="descarga" /> Descargar</button>
            )}
            {puedeRegistrar && (
              <Link className="btn primario" to="/registro"><Icon name="mas" /> Registrar el día</Link>
            )}
          </>
        }
      />
      <DescargasLote lote={descargas ? { ...panel.lote, dia_vida: panel.dia_vida } : null} onCerrar={() => setDescargas(false)} />

      <div className="kpis">
        <article className="kpi">
          <span className="kpi-icono"><Icon name="ave" /></span>
          <div>
            <span>
              Aves vivas
              <Ayuda titulo="Aves vivas">
                Pollitos que ingresaron al galpón menos todas las bajas anotadas en el registro diario.
              </Ayuda>
            </span>
            <strong>{num(panel.aves_vivas)}</strong>
            <em>{num(panel.muertes)} bajas desde el ingreso</em>
          </div>
        </article>
        <article className={panel.mortalidad_acumulada > 4 || (panel.mortalidad?.disponible && panel.mortalidad.diferencia_pp > 0.5) ? "kpi riesgo" : "kpi"}>
          <span className="kpi-icono"><Icon name="aviso" /></span>
          <div>
            <span>
              Mortalidad acumulada
              <Ayuda titulo="Mortalidad acumulada">
                Porcentaje de pollitos que murieron desde el ingreso. En engorde lo habitual es terminar la campaña
                cerca de <b>4–5 %</b>. Además, si en un solo día muere más del <b>{num(panel.umbral_mortalidad_pct, 2)} %</b> de
                las aves vivas (hoy, <b>{panel.umbral_mortalidad} aves</b>), el sistema avisa al veterinario.
              </Ayuda>
            </span>
            <strong>{num(panel.mortalidad_acumulada, 2)}%</strong>
            {panel.mortalidad?.disponible && (
              <em>esperada al día {panel.mortalidad.dia}: {num(panel.mortalidad.esperada_pct, 2)} % ({panel.mortalidad.lotes ? "lotes de la granja" : "meta"})</em>
            )}
            <em>alerta si mueren más de {panel.umbral_mortalidad} en un día ({num(panel.umbral_mortalidad_pct, 2)} %)</em>
          </div>
        </article>
        <article className={pesoBajo ? "kpi riesgo" : "kpi"}>
          <span className="kpi-icono"><Icon name="peso" /></span>
          <div>
            <span>
              Peso promedio por ave
              <Ayuda titulo="Peso promedio por ave">
                Se pesa un grupo de pollos del galpón (por ejemplo 50), se suma su peso y se divide entre la cantidad.
                Ese promedio se compara con lo que debería pesar un pollo <b>{panel.lote.linea}</b> de la misma edad
                según la guía de la línea genética.
              </Ayuda>
            </span>
            <strong>{pesaje ? `${num(pesaje.peso ?? 0)} g` : "—"}</strong>
            <em>
              {pesaje
                ? `día ${pesaje.dia}: esperado ${num(pesaje.esperado)} g (${diferencia >= 0 ? "+" : ""}${num(diferencia)} %)`
                : "todavía no hay pesajes"}
            </em>
          </div>
        </article>
        <article className="kpi acento">
          <span className="kpi-icono"><Icon name="grafico" /></span>
          <div>
            <span>
              Conversión alimenticia
              <Ayuda titulo="Conversión alimenticia (FCR)">
                Cuántos <b>kg de alimento</b> se necesitaron para que el lote gane <b>1 kg de peso</b>, al día del último
                pesaje. Por ejemplo, 1,50 significa 1,5 kg de alimento por cada kilo de pollo. <b>Mientras más bajo, mejor</b>.
                <br /><br />
                El número grande está <b>ajustado por mortalidad</b>: cuenta también lo que habían ganado las aves que
                murieron{panel.kg_aves_muertas > 0 ? <> (unos <b>{num(panel.kg_aves_muertas)} kg</b> hasta ahora)</> : null}, así
                mide cuánto aprovechan el alimento las aves. El <b>común</b> no las cuenta: el alimento que comieron se
                toma como perdido. La diferencia entre los dos es lo que cuesta la mortalidad en conversión.
                <br /><br />
                Con el pesaje diario, la tabla <b>Últimos días</b> muestra la conversión acumulada de cada día. La de
                los <b>últimos 7 días</b> mide solo el alimento y la ganancia de esa semana: muestra si el lote va
                mejorando o empeorando ahora. No se calcula la de un solo día porque unos gramos de diferencia en la
                muestra la cambian demasiado.
              </Ayuda>
            </span>
            <strong>{panel.fcr_ajustado != null ? num(panel.fcr_ajustado, 2) : "—"}</strong>
            {panel.fcr != null && <em>común (sin ajustar): {num(panel.fcr, 2)}</em>}
            {panel.fcr_semana != null && <em>últimos 7 días: {num(panel.fcr_semana, 2)}</em>}
            <em>
              {panel.epef ? (
                <>
                  Eficiencia (EPEF) {num(panel.epef)}
                  <Ayuda titulo="Eficiencia productiva (EPEF)">
                    Un solo número que resume el lote: junta cuántas aves sobreviven, cuánto pesan, su edad y la
                    conversión. <b>Mientras más alto, mejor</b>. Se usa sobre todo al cierre: más de <b>300</b> se
                    considera un buen resultado.
                  </Ayuda>
                </>
              ) : (
                "aparece con los primeros registros"
              )}
            </em>
          </div>
        </article>
      </div>
      {diasSinPesar !== null && diasSinPesar > 1 && activo && (
        <div className="aviso alerta">
          <Icon name="aviso" />
          <span>
            El último pesaje fue hace <b>{diasSinPesar} días</b> (día {pesaje?.dia}). El pesaje es diario: hoy, día
            {" "}{panel.dia_vida}, la curva espera <b>{num(panel.peso_esperado_g)} g</b>. Registra el día para mantener la conversión al día.
          </span>
        </div>
      )}

      {panel.prediccion && <PrediccionLote prediccion={panel.prediccion} uniformidad={panel.uniformidad} />}
      {costos && activo && (
        <Caja
          className="panel-separado"
          titulo="Costos del lote"
          descripcion={costos.faltan.length ? `Incompleto: falta ${costos.faltan[0]}` : "Pollitos, alimento consumido y gastos anotados"}
          acciones={<Link className="btn small secondary" to="/costos"><Icon name="dinero" size={15} /> Ver y anotar gastos</Link>}
        >
          <CostosResumen costos={costos} />
        </Caja>
      )}
      {(panel.pesaje.ganancia || panel.pesaje.ultima_muestra || panel.balanza) && <PesajeLote pesaje={panel.pesaje} balanza={panel.balanza} />}
      {panel.estandar && <EstandarLote estandar={panel.estandar} />}
      {panel.mortalidad?.disponible && <MortalidadPorEdad m={panel.mortalidad} />}
      {panel.bajas_por_causa && <BajasPorCausa datos={panel.bajas_por_causa} enlace />}

      <div className="rejilla dos">
        <Caja
          titulo={
            <>
              Peso del lote frente a lo esperado
              <Ayuda titulo="¿Cómo leer este gráfico?">
                <b>Abajo</b> está la edad del lote en días desde que llegaron los pollitos. <b>A la izquierda</b>, el
                peso promedio de un pollo en gramos. La <b>línea</b> es lo que debería pesar un pollo {panel.lote.linea}
                cada día; cada <b>punto</b> es un pesaje del registro diario. Si los puntos quedan por debajo de la
                línea, el lote va atrasado. Pasa el mouse sobre un día para ver el detalle.
              </Ayuda>
            </>
          }
          descripcion={`Ganancia promedio ${num(panel.ganancia_diaria_g, 1)} g por día`}
          acciones={
            <div className="legend">
              <span><i className="swatch curve" />Esperado ({panel.lote.linea})</span>
              <span><i className="swatch real" />Pesaje registrado</span>
            </div>
          }
        >
          <Chart serie={panel.serie} ingreso={panel.lote.fecha_ingreso} linea={panel.lote.linea} />
        </Caja>

        <div className="rejilla">
          <Caja titulo="Atención" descripcion={atencion ? `${atencion} punto(s) por revisar` : "Sin pendientes sanitarios"}>
            {atencion === 0 ? (
              <p className="muted" style={{ margin: 0 }}>
                No hay carencias activas ni vacunas vencidas.
                {inv?.alcanza_dias != null && activo && <> El alimento alcanza para {num(inv.alcanza_dias, 1)} días.</>}
              </p>
            ) : (
              <div className="lista-avisos">
                {pocoAlimento && (
                  <div className="aviso riesgo">
                    <Icon name="alimento" />
                    <span>
                      {inv!.existencias_kg <= 0 ? <>El alimento de {inv!.bodega.nombre} está <b>agotado</b>.</> : <>{inv!.bodega.nombre}: alimento para <b>{num(inv!.alcanza_dias!, 1)} días</b> ({inv!.sacos != null ? `${num(inv!.sacos, 1)} sacos` : `${num(inv!.existencias_kg)} kg`}).</>}{" "}
                      <Link to="/bodega">Ver bodega</Link>
                    </span>
                  </div>
                )}
                {panel.carencias.map((c) => (
                  <div className="aviso alerta" key={`c${c.id}`}>
                    <Icon name="sanidad" />
                    <span><b>{c.medicamento}</b> en carencia: no faenar hasta el {fecha(c.libre_faena)} ({c.dias_restantes} d).</span>
                  </div>
                ))}
                {panel.vacunas_vencidas.map((v) => (
                  <div className="aviso riesgo" key={`v${v.id}`}>
                    <Icon name="aviso" />
                    <span>
                      <b>{v.nombre}</b> {v.estado === "PENDIENTE" ? "prevista" : "debía aplicarse"} el {fecha(v.fecha_programada)}
                      {v.dias_atraso > 0 ? ` (${v.dias_atraso} d)` : ""}: {v.estado === "PENDIENTE" ? "falta que el veterinario apruebe la fecha." : "no tiene registro de aplicación."}
                    </span>
                  </div>
                ))}
                <Link to="/sanidad">Ir a vacunas y tratamientos</Link>
              </div>
            )}
          </Caja>

          <Caja
            titulo="Clima del galpón"
            descripcion={`Rango de hoy ${num(panel.temp_min)}–${num(panel.temp_max)} °C · humedad 50–70 %`}
            acciones={puedeClima && <button className="btn small secondary" type="button" onClick={() => { setError(""); setClima(true); }}><Icon name="mas" size={15} /> Lectura</button>}
          >
            {panel.lectura ? (
              <>
                <div className="clima-actual">
                  <div><strong>{panel.lectura.temperatura.toFixed(1)} °C</strong><span>temperatura</span></div>
                  <div><strong>{panel.lectura.humedad.toFixed(0)} %</strong><span>humedad</span></div>
                </div>
                <p className="muted" style={{ margin: 0, fontSize: 13 }}>
                  Última lectura: {fecha(panel.lectura.fecha_hora)} {panel.lectura.fecha_hora.slice(11, 16)} · {panel.lectura.origen === "SENSOR" ? "sensor del galpón" : "registro manual"}
                </p>
                {panel.sensor.activo && <p style={{ margin: "6px 0 0" }}><EstadoSensor sensor={panel.sensor} /></p>}
                {(panel.lectura.co2_ppm != null || panel.lectura.nh3_ppm != null) && (
                  <p className="muted" style={{ margin: "6px 0 0", fontSize: 13 }}>
                    Aire: {panel.lectura.co2_ppm != null && `CO₂ ${num(panel.lectura.co2_ppm)} ppm`}
                    {panel.lectura.co2_ppm != null && panel.lectura.nh3_ppm != null && " · "}
                    {panel.lectura.nh3_ppm != null && `amoníaco ${num(panel.lectura.nh3_ppm, 1)} ppm`}
                  </p>
                )}
              </>
            ) : (
              <p className="muted" style={{ margin: 0 }}>Todavía no hay lecturas del galpón.</p>
            )}
            <ClimaZona exterior={exterior} lectura={panel.lectura} tmin={panel.temp_min} tmax={panel.temp_max} />
            {panel.altitud_m != null && <p className="muted clima-zona-nota">Altitud de la granja: {num(panel.altitud_m)} m s. n. m.</p>}
          </Caja>
        </div>
      </div>

      <Caja
        className="panel-separado"
        titulo="Últimos días"
        descripcion={`Alimento acumulado ${num(panel.alimento_kg)} kg · ${panel.alertas_abiertas} alerta(s) abierta(s)`}
        acciones={<Link className="btn small secondary" to="/alertas">Ver alertas</Link>}
        sinPadding
      >
        {panel.registros.length === 0 ? (
          <Vacio icono="registro" titulo="Aún no hay registros diarios" texto="El operario o el productor anota bajas, consumo y peso cada día. Con el primero empiezan los indicadores y las alertas."
            accion={puedeRegistrar && <Link className="btn" to="/registro">Registrar el día</Link>} />
        ) : (
          <div className="tabla-wrap">
            <table>
              <thead>
                <tr><th>Fecha</th><th>Bajas</th><th>Revisión del veterinario</th><th>Alimento (kg)</th><th>Agua (L)</th><th>Peso (g)</th><th title="Conversión acumulada al día, ajustada por mortalidad">FCR</th>{puedeRegistrar && <th><span className="usuario-oculto">Corregir</span></th>}</tr>
              </thead>
              <tbody>
                {panel.registros.map((row) => (
                  <tr key={row.id}>
                    <td>
                      {fecha(row.fecha)}
                      {row.correcciones > 0 && <span className="etiqueta-corregido" title="Tiene correcciones: ábrelo para ver el historial">corregido</span>}
                    </td>
                    <td className="num">{row.mortalidad > panel.umbral_mortalidad ? <b style={{ color: "var(--riesgo)" }}>{row.mortalidad}</b> : row.mortalidad}</td>
                    <td>
                      {row.mortalidad === 0 ? (
                        <span className="muted">—</span>
                      ) : (
                        <Link to="/bajas" className={`dictamen ${(row.revision ?? "pendiente").toLowerCase()}`}>
                          {DICTAMEN[row.revision ?? ""] ?? "Por revisar"}
                        </Link>
                      )}
                    </td>
                    <td className="num">{num(row.alimento_kg, 1)}</td>
                    <td className="num">{num(row.agua_l, 1)}</td>
                    <td className="num">{row.peso_muestra_g ? num(row.peso_muestra_g) : "—"}</td>
                    <td className="num">{row.fcr != null ? num(row.fcr, 2) : "—"}</td>
                    {puedeRegistrar && (
                      <td className="acciones-fila">
                        {puedeCorregir(row, rol) ? (
                          <button className="btn small secondary" type="button" onClick={() => setCorrigiendo(row)}
                            title={dentroDelPlazo(row) ? "Dentro de las 24 h desde que se guardó" : "Pasadas las 24 h: con motivo"}>
                            Corregir
                          </button>
                        ) : (
                          <span className="muted" title="Pasaron 24 horas: la corrección la hace el productor">—</span>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Caja>

      <CorregirRegistro
        registro={corrigiendo}
        onCerrar={() => setCorrigiendo(null)}
        onGuardado={(mensaje, riesgo) => {
          setCorrigiendo(null);
          avisar(mensaje, riesgo ? "riesgo" : "ok");
          cargar().catch(() => undefined);
        }}
      />
      <DrawerForm
        abierto={clima}
        titulo="Registrar lectura del galpón"
        descripcion={`Rango esperado para el día ${panel.dia_vida}: ${num(panel.temp_min)}–${num(panel.temp_max)} °C y 50–70 % de humedad.`}
        onCerrar={() => setClima(false)}
        onGuardar={guardarClima}
        guardando={guardando}
        textoGuardar="Guardar lectura"
        error={error}
      >
        <Seccion titulo="Lectura">
          {exterior?.disponible && (
            <div className="clima-afuera">
              <p>
                Afuera ahora: <b>{num(exterior.temperatura, 1)} °C · {num(exterior.humedad)} %</b>.{" "}
                {comparacionRango(exterior.temperatura, exterior.humedad, panel.temp_min, panel.temp_max)} Se guarda junto a tu lectura.
              </p>
              <button
                type="button"
                className="btn small secondary"
                title="Para cuando el galpón está abierto y adentro se mide lo mismo que afuera"
                onClick={() => { setTemp(String(exterior.temperatura)); setHumedad(String(Math.round(exterior.humedad))); }}
              >
                Usar el clima de afuera
              </button>
            </div>
          )}
          <Campo label="Hora de la lectura" ayuda="Déjala vacía si es de ahora. Si la anotaste antes (por ejemplo, en la madrugada), pon su hora: hasta 7 días atrás.">
            <input type="datetime-local" value={cuando} min={horaLocal(-7)} max={horaLocal(0)} onChange={(e) => setCuando(e.target.value)} />
          </Campo>
          <Campo label="Temperatura (°C)">
            <input type="number" step="0.1" min="-10" max="50" value={temp} onChange={(e) => setTemp(valorCampo(e))} required />
          </Campo>
          <Campo label="Humedad (%)">
            <input type="number" step="1" min="0" max="100" value={humedad} onChange={(e) => setHumedad(valorCampo(e))} required />
          </Campo>
        </Seccion>
        {exterior?.disponible && (
          <Seccion titulo="Clima de la zona">
            <MapaClima clima={exterior} />
          </Seccion>
        )}
      </DrawerForm>
    </>
  );
}

/** Hacia dónde va el lote si sigue como en los últimos días. */
function PrediccionLote({ prediccion: p, uniformidad }: { prediccion: NonNullable<Panel["prediccion"]>; uniformidad: Panel["uniformidad"] }) {
  if (!p.disponible) return <div className="aviso info" style={{ marginBottom: 16 }}>{p.motivo} La predicción ya no aplica: toca planificar la saca.</div>;
  const diferencia = p.diferencia_objetivo_g;
  const c = (pct: number) => (Math.abs(pct) < 0.5 ? "lo mismo" : `${num(Math.abs(pct), 1)} % ${pct > 0 ? "más" : "menos"}`);
  return (
    <Caja
      className="panel-separado"
      titulo={
        <>
          Predicción a la saca
          <Ayuda titulo="Cómo se calcula">
            Toma la <b>curva de la línea</b> y la ajusta por cómo viene el lote en sus últimos {p.dias_usados} registros. La mortalidad proyecta las
            bajas recientes sobre los días que faltan. Es una estimación: mientras más días registrados, más confiable.
          </Ayuda>
        </>
      }
      descripcion={`Si el lote sigue como en los últimos días · faltan ${p.dias_restantes} días para el día ${p.edad_saca} · confianza ${p.confianza}`}
    >
      <div className="prediccion">
        <div>
          <span>Peso a la saca</span>
          <strong>{num(p.peso_g)} g</strong>
          <small>entre {num(p.peso_min_g)} y {num(p.peso_max_g)} g</small>
        </div>
        {p.peso_objetivo_g != null && diferencia != null && (
          <div className={diferencia < 0 ? "bajo" : "bien"}>
            <span>Frente a la meta de {num(p.peso_objetivo_g)} g</span>
            <strong>{diferencia >= 0 ? "+" : "−"}{num(Math.abs(diferencia))} g</strong>
            <small>{diferencia < 0 ? "por debajo de la meta" : "cumple la meta"}</small>
          </div>
        )}
        <div>
          <span>Mortalidad final</span>
          <strong>{p.mortalidad_final_pct != null ? `${num(p.mortalidad_final_pct, 2)} %` : "—"}</strong>
          <small>quedarían {num(p.aves_finales)} aves</small>
        </div>
        {p.conversion && (
          <div className={p.conversion.manual && p.conversion.manual.diferencia_pct > 3 ? "bajo" : undefined}>
            <span>
              Conversión a la saca
              <Ayuda titulo="Cómo se proyecta la conversión">
                Suma el alimento ya dado y el que falta hasta el día {p.edad_saca}. El que falta es el consumo diario del manual
                para cada edad, ajustado por cuánto come el lote en los últimos días (hoy, <b>{c(p.conversion.consumo_vs_manual_pct)}</b> que
                el manual), por las aves que irán quedando. Se divide entre los kilos que habrán ganado con el peso proyectado.
                <br /><br />
                El número grande está <b>ajustado por mortalidad</b>, como el del indicador de arriba; debajo va el común.
                {p.conversion.manual && <> Frente al manual se calcula en su misma base: consumo por ave ÷ peso vivo.</>}
              </Ayuda>
            </span>
            <strong>{num(p.conversion.fcr_ajustado, 2)}</strong>
            <small>
              común {num(p.conversion.fcr, 2)}
              {p.conversion.manual && <> · manual {num(p.conversion.manual.fcr_manual, 2)} ({p.conversion.manual.diferencia_pct > 0 ? "+" : ""}{num(p.conversion.manual.diferencia_pct, 1)} %)</>}
              {" "}· faltan {num(p.conversion.alimento_restante_kg)} kg de alimento
            </small>
          </div>
        )}
        {uniformidad && (
          <div>
            <span>Uniformidad del lote</span>
            <strong>{num(uniformidad.pct)} %</strong>
            <small>{uniformidad.aves} aves pesadas el {fecha(uniformidad.fecha)}</small>
          </div>
        )}
      </div>
    </Caja>
  );
}

/** Peso, ganancia, consumo y conversión del lote frente al manual de su línea, calculados en la misma base que el manual. */
function EstandarLote({ estandar: e }: { estandar: Panel["estandar"] }) {
  if (!e.disponible) return <div className="aviso info panel-separado">{e.motivo}</div>;
  const decimales = (clave: string) => (clave === "fcr" ? 2 : clave === "ganancia" ? 1 : 0);
  const clase = (mejor: "alto" | "bajo" | null, dif: number) => {
    if (!mejor || Math.abs(dif) < 3) return "";
    return (mejor === "alto") === dif > 0 ? "dif-bien" : "dif-bajo";
  };
  return (
    <Caja
      className="panel-separado"
      titulo={
        <>
          Frente al estándar {e.linea}
          <Ayuda titulo="Cómo se compara">
            Cada dato del lote se compara con el <b>manual oficial de la línea</b> en el mismo día de edad. El consumo y la conversión se
            calculan como el manual: <b>por ave viva</b> y con el peso de llegada. Por eso esta conversión puede salir distinta de la de arriba,
            que es la real de la granja e incluye lo que comieron las aves que murieron. Los manuales son objetivos con buen manejo y a baja
            altura: en el altiplano lo habitual es quedar por debajo. La <b>mortalidad</b> no se compara aquí porque los manuales no publican
            un objetivo: se compara con la propia granja en <b>Mortalidad por edad</b>.
          </Ayuda>
        </>
      }
      descripcion={`Manual: ${e.fuente}`}
    >
      {e.filas.length === 0 ? (
        <p className="muted" style={{ margin: 0 }}>La comparación aparece con el primer pesaje y unos días de registro.</p>
      ) : (
        <div className="tabla-wrap">
          <table className="estandar-tabla">
            <thead><tr><th>Indicador</th><th className="num">Lote</th><th className="num">Manual</th><th className="num">Diferencia</th></tr></thead>
            <tbody>
              {e.filas.map((f) => {
                const unidad = f.unidad ? ` ${f.unidad}` : "";
                return (
                  <tr key={f.clave}>
                    <td><b>{f.nombre}</b><small>{f.detalle}</small></td>
                    <td className="num">{num(f.real, decimales(f.clave))}{unidad}</td>
                    <td className="num">{num(f.estandar, decimales(f.clave))}{unidad}</td>
                    <td className={`num ${clase(f.mejor, f.diferencia_pct)}`}>
                      {f.diferencia_pct > 0 ? "+" : f.diferencia_pct < 0 ? "−" : ""}{num(Math.abs(f.diferencia_pct), 1)} %
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {e.avisos.map((a) => <p key={a} className="muted" style={{ margin: "8px 0 0", fontSize: 13 }}>{a}</p>)}
    </Caja>
  );
}

/** Diferencia en puntos: «+0,25 pts» o «−0,10 pts»; en rojo si la real supera lo esperado. */
function Puntos({ real, esperada }: { real: number; esperada: number }) {
  const dif = real - esperada;
  const clase = Math.abs(dif) < 0.05 ? "" : dif > 0 ? "dif-bajo" : "dif-bien";
  return <td className={`num ${clase}`}>{dif > 0 ? "+" : dif < 0 ? "−" : ""}{num(Math.abs(dif), 2)} pts</td>;
}

/** Mortalidad de cada semana de vida frente a la esperada: historial de la granja o, sin él, la meta del veterinario. */
function MortalidadPorEdad({ m }: { m: Extract<Panel["mortalidad"], { disponible: true }> }) {
  return (
    <Caja
      className="panel-separado"
      titulo={
        <>
          Mortalidad por edad
          <Ayuda titulo="¿Con qué se compara?">
            Los manuales de las líneas no publican un objetivo de mortalidad. Por eso se compara con la <b>propia granja</b>: el
            promedio de sus <b>lotes cerrados</b> a la misma edad, que ya refleja la altura y el manejo del lugar.
            <br /><br />
            Mientras la granja no tenga lotes cerrados que lleguen a esa edad, se usa la <b>meta del veterinario</b> ({num(m.meta_pct, 1)} %
            a la saca), repartida como suele pasar en engorde: muchas bajas la primera semana, pocas en el medio y otra subida al final
            (en altura, por ascitis). Todo va en % de los pollitos alojados, así las semanas suman la mortalidad acumulada.
          </Ayuda>
        </>
      }
      descripcion={m.texto_fuente}
    >
      <div className="tabla-wrap">
        <table className="estandar-tabla">
          <thead>
            <tr>
              <th>Semana</th><th className="num">Real</th><th className="num">Esperada</th><th className="num">Diferencia</th>
              <th className="num">Acumulada real</th><th className="num">Acumulada esperada</th>
            </tr>
          </thead>
          <tbody>
            {m.semanas.map((s) => (
              <tr key={s.semana}>
                <td><b>Semana {s.semana}</b><small>días {s.desde}–{s.hasta}{s.lotes ? ` · ${s.lotes} lote(s) de la granja` : " · meta"}</small></td>
                <td className="num">{num(s.real_pct, 2)} %</td>
                <td className="num">{num(s.esperada_pct, 2)} %</td>
                <Puntos real={s.real_pct} esperada={s.esperada_pct} />
                <td className="num">{num(s.real_acum_pct, 2)} %</td>
                <td className="num">{num(s.esperada_acum_pct, 2)} %</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Caja>
  );
}

/** Ganancia diaria frente a la curva y cómo se reparte el peso en la última muestra. */
function PesajeLote({ pesaje, balanza }: { pesaje: Panel["pesaje"]; balanza: Panel["balanza"] }) {
  const g = pesaje.ganancia;
  const m = pesaje.ultima_muestra;
  const individual = m?.tipo === "INDIVIDUAL" ? m : null;
  const mayor = individual ? Math.max(...individual.histograma.map((f) => f.aves), 1) : 1;
  return (
    <Caja
      className="panel-separado"
      titulo={
        <>
          Pesaje del lote
          <Ayuda titulo="Cómo leer el pesaje">
            La <b>ganancia diaria</b> compara cuántos gramos subió cada ave por día con lo que marca la curva de la línea en esos mismos días.
            Por debajo del 90 % el lote se está atrasando. El <b>CV</b> mide qué tan parejo está el lote: 6–8 % es bueno y más de{" "}
            {pesaje.cv_alto} % es un lote disparejo. Las <b>barras</b> muestran cuántas aves de la muestra cayeron en cada rango de peso; las
            verdes están dentro de ±10 % del promedio.
          </Ayuda>
        </>
      }
      descripcion={m
        ? `Última muestra: ${fecha(m.fecha)} · ${m.aves} aves · ${m.tipo === "GRUPO" ? "pesaje en grupo" : m.origen === "BALANZA" ? "balanza automática" : "ave por ave"}`
        : "Ganancia de los últimos días"}
    >
      {balanza && (
        <div className="balanza-hoy">
          <span>
            <b>Balanza automática</b>{" "}
            <span className={`sensor-chip ${balanza.en_linea ? "en-linea" : "sin-senal"}`}>
              {balanza.en_linea ? "En línea" : "Sin señal"}{balanza.ultimo_envio ? ` · ${haceCuanto(balanza.ultimo_envio)}` : ""}
            </span>
          </span>
          <span>
            Hoy: <b>{num(balanza.pesadas)}</b> pesadas, <b>{num(balanza.validas)}</b> válidas
            {balanza.descartadas && balanza.pesadas > balanza.validas &&
              ` (descartadas: ${balanza.descartadas.LIVIANA} de un ave subiendo o bajando, ${balanza.descartadas.DOBLE} de dos aves juntas)`}
            {balanza.estadisticas && <> · promedio <b>{num(balanza.estadisticas.promedio)} g</b> · CV {num(balanza.estadisticas.cv, 1)} %</>}
          </span>
        </div>
      )}
      <div className="prediccion">
        {g && (
          <div className={g.pct < 90 ? "bajo" : "bien"}>
            <span>Ganancia diaria (días {g.desde_dia}–{g.hasta_dia})</span>
            <strong>{num(g.real_g, 1)} g/día</strong>
            <small>la curva espera {num(g.meta_g, 1)} g/día · {num(g.pct)} %</small>
          </div>
        )}
        {individual && (
          <>
            <div className={individual.cv > pesaje.cv_alto ? "bajo" : "bien"}>
              <span>CV de la muestra</span>
              <strong>{num(individual.cv, 1)} %</strong>
              <small>{individual.cv > pesaje.cv_alto ? "lote disparejo" : individual.cv <= 8 ? "lote parejo" : "aceptable"} · uniformidad {num(individual.uniformidad)} %</small>
            </div>
            <div>
              <span>Rango de pesos</span>
              <strong>{num(individual.minimo)}–{num(individual.maximo)} g</strong>
              <small>promedio {num(individual.promedio)} g · desviación {num(individual.de)} g</small>
            </div>
          </>
        )}
        {m?.tipo === "GRUPO" && (
          <div>
            <span>Peso por ave</span>
            <strong>{num(m.promedio)} g</strong>
            <small>{m.grupos.length} pesada(s) en grupo · sin uniformidad</small>
          </div>
        )}
        {individual?.por_sexo &&
          (["machos", "hembras"] as const).map((s) =>
            individual.por_sexo![s] ? (
              <div key={s}>
                <span>{s === "machos" ? "Machos" : "Hembras"}</span>
                <strong>{num(individual.por_sexo![s]!.promedio)} g</strong>
                <small>{individual.por_sexo![s]!.aves} aves · CV {num(individual.por_sexo![s]!.cv, 1)} %</small>
              </div>
            ) : null,
          )}
      </div>
      {individual && (
        <div className="histograma" role="img" aria-label="Cantidad de aves por rango de peso">
          {individual.histograma.map((f) => (
            <div key={f.desde_g} className={f.en_rango ? "en-rango" : ""} title={`${num(f.desde_g)}–${num(f.hasta_g)} g: ${f.aves} ave(s)`}>
              <b>{f.aves || ""}</b>
              <i style={{ height: `calc((100% - 16px) * ${f.aves / mayor})` }} />
              <span>{num(f.desde_g)}</span>
            </div>
          ))}
        </div>
      )}
    </Caja>
  );
}

/** Si el clima de afuera ya está en el rango ideal del día, el galpón puede ventilarse de forma natural. */
function comparacionRango(temp: number, humedad: number, tmin: number, tmax: number) {
  const t = temp < tmin ? "más frío" : temp > tmax ? "más caliente" : "";
  const h = humedad < 50 ? "más seco" : humedad > 70 ? "más húmedo" : "";
  if (!t && !h) return `Está dentro del rango ideal de hoy (${num(tmin)}–${num(tmax)} °C, 50–70 %): con cortinas abiertas el galpón puede quedar igual.`;
  return `Afuera está ${[t, h].filter(Boolean).join(" y ")} que el rango ideal de hoy (${num(tmin)}–${num(tmax)} °C, 50–70 %).`;
}

const CAPAS = [
  { id: "temp", nombre: "Temperatura" },
  { id: "wind", nombre: "Viento" },
  { id: "rh", nombre: "Humedad" },
];

const RUMBOS = ["norte", "noreste", "este", "sureste", "sur", "suroeste", "oeste", "noroeste"];

/** Valor en la granja de la capa que se está viendo en el mapa. */
function valorEnGranja(capa: string, c: Extract<ClimaExterior, { disponible: true }>) {
  if (capa === "wind") return `Viento de ${num(c.viento_kmh, 1)} km/h que viene del ${RUMBOS[Math.round(c.viento_direccion / 45) % 8]}`;
  if (capa === "rh") return `Humedad de ${num(c.humedad)} %`;
  return `Temperatura de ${num(c.temperatura, 1)} °C`;
}

/** Mapa de Windy centrado en la granja: muestra cómo se mueven las masas de aire frío o caliente. */
function MapaClima({ clima }: { clima: Extract<ClimaExterior, { disponible: true }> }) {
  const [capa, setCapa] = useState("temp");
  // Cambiar la clave vuelve a cargar el mapa en las coordenadas de la granja.
  const [vista, setVista] = useState(0);
  const { latitud: lat, longitud: lon } = clima;
  const src =
    "https://embed.windy.com/embed.html?type=map&location=coordinates&metricRain=mm&metricTemp=%C2%B0C&metricWind=km%2Fh" +
    `&zoom=10&overlay=${capa}&product=ecmwf&level=surface&lat=${lat}&lon=${lon}&detailLat=${lat}&detailLon=${lon}&marker=true&message=true`;
  return (
    <div className="mapa-clima">
      <div className="mapa-clima-barra">
        <div className="mapa-clima-capas" role="tablist">
          {CAPAS.map((c) => (
            <button key={c.id} type="button" role="tab" aria-selected={capa === c.id} className={capa === c.id ? "activa" : ""} onClick={() => setCapa(c.id)}>
              {c.nombre}
            </button>
          ))}
        </div>
        <button type="button" className="btn small secondary" onClick={() => setVista((v) => v + 1)}>
          <Icon name="ubicacion" size={15} /> Centrar en la granja
        </button>
      </div>
      <p className="mapa-clima-valor">
        <b>En la granja ahora:</b> {valorEnGranja(capa, clima)}
        <span>{lat.toFixed(5)}, {lon.toFixed(5)}</span>
      </p>
      <iframe key={`${vista}-${capa}`} title="Mapa del clima de la zona" src={src} loading="lazy" />
      <small className="muted">El punto marca la granja. Las líneas animadas muestran hacia dónde se mueve el aire. Fuente: Windy (modelo ECMWF).</small>
    </div>
  );
}

/** Clima de la zona frente al galpón y aviso de noche fría o helada para las próximas 24 horas. */
function ClimaZona({ exterior, lectura, tmin, tmax }: { exterior: ClimaExterior | null; lectura: Panel["lectura"]; tmin: number; tmax: number }) {
  if (!exterior) return <p className="muted clima-zona-nota">Consultando el clima de la zona…</p>;
  if (!exterior.disponible) return <p className="muted clima-zona-nota">{exterior.motivo}</p>;
  const hora = (iso: string) => iso.slice(11, 16);
  // Se compara con el clima que había afuera cuando se tomó la lectura; si no se guardó, con el actual.
  const diferencia = lectura ? lectura.temperatura - (lectura.temp_exterior ?? exterior.temperatura) : null;
  const helada = exterior.minima <= 0;
  const fria = exterior.minima < 5;
  return (
    <div className="clima-zona">
      <div className="clima-zona-fila">
        <span>Afuera ahora{exterior.ubicacion ? ` · ${exterior.ubicacion.split(",")[0]}` : ""}</span>
        <b>{num(exterior.temperatura, 1)} °C · {num(exterior.humedad)} %</b>
      </div>
      {diferencia !== null && (
        <div className="clima-zona-fila">
          <span>Galpón frente a la zona</span>
          <b>{Math.abs(diferencia) < 1 ? "Igual que afuera" : diferencia > 0 ? `${num(diferencia, 1)} °C más cálido` : `${num(-diferencia, 1)} °C más frío`}</b>
        </div>
      )}
      <p className="clima-zona-rango">{comparacionRango(exterior.temperatura, exterior.humedad, tmin, tmax)}</p>
      <p className={`clima-zona-pronostico${fria ? " fria" : ""}`}>
        Próximas 24 h afuera: mínima <b>{num(exterior.minima, 1)} °C</b> a las {hora(exterior.hora_minima)} y máxima {num(exterior.maxima, 1)} °C a las {hora(exterior.hora_maxima)}.
        {helada ? " Helada prevista: revisa criadoras, gas y cortinas antes de la madrugada." : fria ? " Noche fría: revisa criadoras y cortinas antes de la madrugada." : ""}
      </p>
      <small className="muted">Clima de la zona: Open-Meteo</small>
    </div>
  );
}

function sumarDias(iso: string, dias: number) {
  const [y, m, d] = iso.split("-").map(Number);
  const f = new Date(y, m - 1, d + dias);
  return `${String(f.getDate()).padStart(2, "0")}/${String(f.getMonth() + 1).padStart(2, "0")}/${f.getFullYear()}`;
}

function Chart({ serie, ingreso, linea }: { serie: Panel["serie"]; ingreso: string; linea: string }) {
  const [activo, setActivo] = useState<number | null>(null);
  const w = 680;
  const h = 280;
  const izq = 58;
  const der = 14;
  const arr = 14;
  const abj = 46;
  const maxDia = Math.max(...serie.map((p) => p.dia), 7);
  const tope = Math.max(...serie.map((p) => Math.max(p.esperado, p.peso ?? 0)), 200);
  const paso = tope > 2000 ? 500 : tope > 800 ? 250 : 100;
  const maxPeso = Math.ceil(tope / paso) * paso;
  const x = (dia: number) => izq + (dia / maxDia) * (w - izq - der);
  const y = (peso: number) => h - abj - (peso / maxPeso) * (h - arr - abj);
  const curva = serie.map((p) => `${x(p.dia)},${y(p.esperado)}`).join(" ");
  const reales = serie.filter((p) => p.peso != null);
  const marcas = Array.from({ length: maxPeso / paso + 1 }, (_, i) => i * paso);
  const dias = Array.from({ length: Math.floor(maxDia / 7) + 1 }, (_, i) => i * 7);
  const punto = activo !== null ? serie.find((p) => p.dia === activo) ?? null : null;

  function mover(e: React.PointerEvent<SVGSVGElement>) {
    const caja = e.currentTarget.getBoundingClientRect();
    const svgX = ((e.clientX - caja.left) / caja.width) * w;
    const dia = Math.round(((svgX - izq) / (w - izq - der)) * maxDia);
    setActivo(Math.min(Math.max(dia, 0), maxDia));
  }

  return (
    <div className="chart-wrap">
      <svg
        className="chart"
        viewBox={`0 0 ${w} ${h}`}
        role="img"
        aria-label={`Peso promedio por ave registrado frente a la curva ${linea}`}
        onPointerMove={mover}
        onPointerDown={mover}
        onPointerLeave={() => setActivo(null)}
      >
        {marcas.map((m) => (
          <g key={m}>
            <line x1={izq} x2={w - der} y1={y(m)} y2={y(m)} stroke="#eef1ea" />
            <text x={izq - 8} y={y(m) + 4} textAnchor="end">{num(m)}</text>
          </g>
        ))}
        {dias.map((d) => (
          <text key={d} x={x(d)} y={h - abj + 18} textAnchor="middle">{d}</text>
        ))}
        <text className="eje" x={(izq + w - der) / 2} y={h - 6} textAnchor="middle">Edad del lote (días desde el ingreso)</text>
        <text className="eje" transform={`translate(13 ${(arr + h - abj) / 2}) rotate(-90)`} textAnchor="middle">Peso por ave (g)</text>
        <polyline fill="none" stroke="#b9c8bd" strokeWidth="2.5" strokeLinejoin="round" points={curva} />
        {punto && <line x1={x(punto.dia)} x2={x(punto.dia)} y1={arr} y2={h - abj} stroke="#c9d2c8" strokeDasharray="4 4" />}
        {punto && <circle cx={x(punto.dia)} cy={y(punto.esperado)} r="4" fill="#fffef9" stroke="#8fa597" strokeWidth="2" />}
        {reales.map((p) => (
          <circle key={p.dia} cx={x(p.dia)} cy={y(p.peso!)} r={activo === p.dia ? 6 : 3.8} fill="#287354" stroke="#fffef9" strokeWidth="1.5" />
        ))}
      </svg>
      {punto && (
        <div
          className="chart-tip"
          style={{ left: `${(x(punto.dia) / w) * 100}%`, transform: `translateX(${punto.dia > maxDia * 0.6 ? "-105%" : "5%"})` }}
        >
          <strong>Día {punto.dia} · {sumarDias(ingreso, punto.dia)}</strong>
          <span>Esperado: <b>{num(punto.esperado)} g</b></span>
          {punto.peso != null ? (
            <>
              <span>Pesaje: <b>{num(punto.peso)} g</b> ({punto.peso >= punto.esperado ? "+" : ""}{num((punto.peso / punto.esperado - 1) * 100)} %)</span>
              {punto.mortalidad != null && <span>Bajas ese día: <b>{punto.mortalidad}</b></span>}
            </>
          ) : (
            <span className="muted-claro">Sin pesaje ese día</span>
          )}
        </div>
      )}
    </div>
  );
}
