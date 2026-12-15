import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, fecha, hoyLocal, num, type Balanza, type Panel as PanelLote } from "../api";
import { Icon, Panel, Tabs, Vacio, mensajeError, useToast } from "../components/ui";
import { useLote } from "../lote";
import { useAuth } from "../auth";
import { EVENTO, agregarPendiente, conCopia, pendientes, sinConexion } from "../offline";
import { valorCampo } from "../textos";
import { ZonaEvidencia, type Adjunto, type Seccion as SeccionEvidencia } from "../components/Evidencias";

const VACIO = { mortalidad: "", descartadas: "", alimento: "", sacos: "", agua: "", peso: "", luz: "", pesos: "", machos: "", hembras: "" };

type Modo = "PROMEDIO" | "GRUPO" | "INDIVIDUAL" | "SEXO" | "BALANZA";
type Grupo = { aves: string; kg: string };
const MODOS: { id: Modo; label: string; ayuda: string }[] = [
  { id: "PROMEDIO", label: "Solo promedio", ayuda: "Anota directamente el peso promedio por ave." },
  { id: "GRUPO", label: "En grupo", ayuda: "Recomendado del día 0 al 21: pesa varias aves juntas en un balde o jaba (sin contar la tara) y anota cuántas eran y los kilos. El promedio se calcula solo." },
  { id: "INDIVIDUAL", label: "Ave por ave", ayuda: "Recomendado desde el día 21: pesa al menos 5 aves de distintas zonas del galpón. Así se mide la uniformidad y el CV del lote." },
  { id: "SEXO", label: "Machos y hembras", ayuda: "Si el lote es mixto, pesa machos y hembras por separado: crecen distinto y conviene ver cada curva." },
  { id: "BALANZA", label: "Balanza automática", ayuda: "Usa las aves que se subieron solas a la balanza del galpón ese día. Las lecturas de un ave subiendo o de dos aves juntas ya están descartadas." },
];

function gruposValidos(grupos: Grupo[]) {
  return grupos.map((g) => ({ aves: Number(g.aves), kg: Number(g.kg) })).filter((g) => g.aves > 0 && g.kg > 0);
}

/** Promedio que sale de los pesos anotados, si alcanzan. */
function muestraCalculada(modo: Modo, datos: typeof VACIO, grupos: Grupo[]) {
  if (modo === "GRUPO") {
    const validos = gruposValidos(grupos);
    const aves = validos.reduce((t, g) => t + g.aves, 0);
    if (!aves) return null;
    return { promedio: (validos.reduce((t, g) => t + g.kg, 0) * 1000) / aves, texto: `${aves} aves en ${validos.length} pesada(s).` };
  }
  const lista = modo === "INDIVIDUAL" ? leerPesos(datos.pesos) : modo === "SEXO" ? [...leerPesos(datos.machos), ...leerPesos(datos.hembras)] : [];
  if (lista.length < 5) return null;
  const u = uniformidad(lista);
  return { promedio: u.promedio, texto: `${lista.length} aves · uniformidad ${num(u.pct)} % (dentro de ±10 % del promedio).` };
}

/** Pesos escritos a mano ("2950 3010, 2880") → números. */
function leerPesos(texto: string) {
  return texto.split(/[\s,;]+/).filter(Boolean).map(Number).filter((n) => n > 0);
}

/** Aves dentro de ±10 % del promedio de la muestra. */
function uniformidad(pesos: number[]) {
  const promedio = pesos.reduce((t, p) => t + p, 0) / pesos.length;
  return { promedio, pct: (pesos.filter((p) => Math.abs(p - promedio) <= promedio * 0.1).length / pesos.length) * 100 };
}
const FASES = ["Preinicio", "Inicio", "Crecimiento", "Acabado", "Retiro"];

/** Campo relleno: fondo suave, la etiqueta pequeña adentro y la unidad al final. El nombre accesible va en el control. */
function Relleno({ etiqueta, unidad, ayuda, ancho = false, children }: { etiqueta: string; unidad?: string; ayuda?: React.ReactNode; ancho?: boolean; children: React.ReactNode }) {
  return (
    <div className={ancho ? "relleno ancho" : "relleno"}>
      <label className="relleno-caja">
        <span className="relleno-etiqueta">{etiqueta}</span>
        <span className="relleno-control">{children}{unidad && <em aria-hidden="true">{unidad}</em>}</span>
      </label>
      {ayuda && <small className="relleno-ayuda">{ayuda}</small>}
    </div>
  );
}

/** Interruptor sí/no (como «Add Variants» de la referencia). */
function Interruptor({ etiqueta, activo, onCambio }: { etiqueta: string; activo: boolean; onCambio: (v: boolean) => void }) {
  return (
    <button type="button" role="switch" aria-checked={activo} className="interruptor" onClick={() => onCambio(!activo)}>
      <span>{etiqueta}</span>
      <span className="interruptor-riel" aria-hidden="true"><span /></span>
    </button>
  );
}

/** Pesos ave por ave como chips: se escribe un peso y Enter (o espacio, o coma); se puede pegar una lista entera.
    Guarda el mismo texto «2950 3010 …» que antes, así el cálculo y el envío no cambian. */
function PesosChips({ etiqueta, valor, ejemplo, onCambio }: { etiqueta: string; valor: string; ejemplo: string; onCambio: (texto: string) => void }) {
  const [texto, setTexto] = useState("");
  const lista = leerPesos(valor);
  const sumar = (crudo: string) => {
    const nuevos = leerPesos(crudo.replace(/[^\d\s,;]/g, " ")).filter((n) => n <= 6000);
    if (nuevos.length) onCambio([...lista, ...nuevos].slice(0, 200).join(" "));
    setTexto("");
  };
  const u = lista.length >= 5 ? uniformidad(lista) : null;
  const campo = useRef<HTMLInputElement>(null);
  return (
    <div className="relleno ancho">
      {/* div y no label: un label tomaría el primer «×» como su control y un clic borraría un peso. */}
      <div className="relleno-caja" onClick={() => campo.current?.focus()}>
        <span className="relleno-etiqueta">{etiqueta}</span>
        <span className="chips">
          {lista.map((p, i) => (
            <span className="chip" key={`${i}-${p}`}>
              {num(p)} g
              <button type="button" aria-label={`Quitar ${p} g`} onClick={(e) => { e.stopPropagation(); onCambio(lista.filter((_, j) => j !== i).join(" ")); }}>×</button>
            </span>
          ))}
          <input
            ref={campo}
            inputMode="numeric"
            aria-label={etiqueta}
            value={texto}
            placeholder={lista.length ? "Otro peso + Enter" : `Ej. ${ejemplo.split(" ")[0]} + Enter`}
            onChange={(e) => {
              const v = e.target.value;
              if (/[\s,;]/.test(v)) sumar(v);
              else setTexto(v.replace(/\D/g, "").slice(0, 4));
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter") { e.preventDefault(); sumar(texto); }
              if (e.key === "Backspace" && !texto && lista.length) onCambio(lista.slice(0, -1).join(" "));
            }}
            onPaste={(e) => { e.preventDefault(); sumar(texto + " " + e.clipboardData.getData("text")); }}
            onBlur={() => texto && sumar(texto)}
          />
        </span>
      </div>
      <small className="relleno-ayuda">
        {u ? <><b>{lista.length} aves · promedio {num(Math.round(u.promedio))} g · uniformidad {num(u.pct)} %</b></> : `Anota al menos 5 pesos (${lista.length} de 5).`}
      </small>
    </div>
  );
}

export default function Registro() {
  const { loteId, recargar } = useLote();
  const avisar = useToast();
  const [panel, setPanel] = useState<PanelLote | null>(null);
  const [dia, setDia] = useState(hoyLocal);
  const [datos, setDatos] = useState(VACIO);
  // Vacío = el que indica el plan para hoy.
  const [fase, setFase] = useState("");
  // En el galpón el alimento se cuenta en sacos; se puede cambiar a kilos.
  const [enSacos, setEnSacos] = useState(true);
  const [modo, setModo] = useState<Modo>("PROMEDIO");
  const [grupos, setGrupos] = useState<Grupo[]>([{ aves: "", kg: "" }]);
  const [balanzaDia, setBalanzaDia] = useState<Balanza | null>(null);
  const [guardando, setGuardando] = useState(false);
  // «¿Hubo bajas hoy?»: encendido por defecto (se anota el número); apagado = 0 bajas y se ocultan sus campos.
  const [hayBajas, setHayBajas] = useState(true);
  const [error, setError] = useState("");
  const [resultado, setResultado] = useState<{ fecha: string; alertas: { mensaje: string; tipo: string }[]; pendiente?: boolean; enviado?: boolean; bajas?: number } | null>(null);
  // Sin señal: fecha de la copia del lote con la que se abrió el formulario.
  const [copia, setCopia] = useState<string | null>(null);
  const { usuario } = useAuth();
  const [enCola, setEnCola] = useState(() => pendientes(usuario?.id));
  useEffect(() => {
    const ver = () => setEnCola(pendientes(usuario?.id));
    // Al volver la señal: datos frescos del lote y, si el pendiente ya se envió, se avisa.
    const conectado = () => cargar().catch(() => undefined);
    window.addEventListener(EVENTO, ver);
    window.addEventListener("online", conectado);
    return () => {
      window.removeEventListener(EVENTO, ver);
      window.removeEventListener("online", conectado);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [usuario?.id, loteId]);
  useEffect(() => {
    if (resultado?.pendiente && !enCola.some((p) => p.loteId === loteId && p.fecha === resultado.fecha)) {
      setResultado({ fecha: resultado.fecha, alertas: [], enviado: true });
      cargar().catch(() => undefined);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enCola]);
  // Evidencias opcionales: se suben al elegirlas y se vinculan al registro al guardar.
  const [evidencias, setEvidencias] = useState<Adjunto[]>([]);
  const zona = (seccion: SeccionEvidencia, ayuda: string) => (
    <ZonaEvidencia
      galeria
      seccion={seccion}
      ayuda={ayuda}
      archivos={evidencias.filter((a) => a.seccion === seccion)}
      ruta="/adjuntos/temporales"
      onCambio={(lista) => setEvidencias([...evidencias.filter((a) => a.seccion !== seccion), ...lista])}
    />
  );

  async function cargar() {
    if (!loteId) return;
    const r = await conCopia(`panel_${loteId}`, () => api<PanelLote>(`/lotes/${loteId}/panel`));
    const data = r.datos;
    setCopia(r.copia ? r.guardada ?? "" : null);
    setPanel(data);
    // Con balanza en el galpón se usa ella; sin balanza, en grupo del día 0 al 21 y ave por ave después.
    setModo(data.balanza?.suficiente ? "BALANZA" : data.pesaje.metodo_sugerido);
  }

  // Pesadas de la balanza para el día que se registra.
  useEffect(() => {
    if (!loteId || modo !== "BALANZA") return;
    setBalanzaDia(null);
    api<Balanza>(`/lotes/${loteId}/balanza?fecha=${dia}`).then(setBalanzaDia).catch(() => setBalanzaDia(null));
  }, [loteId, modo, dia]);

  useEffect(() => {
    setResultado(null);
    cargar().catch((err) => setError(mensajeError(err)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loteId]);

  async function guardar(e: React.FormEvent) {
    e.preventDefault();
    if (!loteId) return;
    setError("");
    setGuardando(true);
    const kgSaco = panel?.inventario?.bodega.kg_por_saco;
    const porSacos = enSacos && kgSaco != null;
    const cuerpo = {
          fecha: dia,
          mortalidad: hayBajas ? Number(datos.mortalidad) : 0,
          alimento_kg: porSacos ? Math.round(Number(datos.sacos) * kgSaco * 10) / 10 : Number(datos.alimento),
          alimento_sacos: porSacos ? Number(datos.sacos) : null,
          agua_l: Number(datos.agua),
          peso_muestra_g: calculado ? Math.round(calculado.promedio) : datos.peso === "" ? null : Number(datos.peso),
          fase_alimento: fase || panel?.alimento_hoy?.nombre || "",
          adjuntos: evidencias.map((a) => a.id),
          descartadas: hayBajas ? Number(datos.descartadas || 0) : 0,
          horas_luz: datos.luz === "" ? null : Number(datos.luz),
          pesos_muestra: modo === "INDIVIDUAL" ? leerPesos(datos.pesos) : [],
          pesos_machos: modo === "SEXO" ? leerPesos(datos.machos) : [],
          pesos_hembras: modo === "SEXO" ? leerPesos(datos.hembras) : [],
          grupos: modo === "GRUPO" ? gruposValidos(grupos) : [],
          usar_balanza: modo === "BALANZA",
    };
    const limpiar = () => {
      setDatos(VACIO);
      setGrupos([{ aves: "", kg: "" }]);
      setFase("");
      setEvidencias([]);
      setHayBajas(true);
    };
    try {
      const data = await api<{ alertas: { mensaje: string; tipo: string }[] }>(`/lotes/${loteId}/registros`, {
        method: "POST",
        body: JSON.stringify(cuerpo),
      });
      setResultado({ fecha: dia, alertas: data.alertas, bajas: Number(cuerpo.mortalidad) || 0 });
      limpiar();
      avisar(data.alertas.length ? `Registro guardado con ${data.alertas.length} alerta(s).` : "Registro guardado.");
      await Promise.all([recargar(), cargar()]);
    } catch (err) {
      if (sinConexion(err) && usuario && !(modo === "BALANZA")) {
        // Sin señal: queda en este equipo y se envía solo al volver la conexión.
        agregarPendiente({ usuarioId: usuario.id, loteId, lote: `${panel?.lote.galpon} · ${panel?.lote.linea}`, fecha: dia, cuerpo });
        setResultado({ fecha: dia, alertas: [], pendiente: true });
        limpiar();
        avisar("Sin señal: el registro quedó guardado en este equipo.");
      } else {
        setError(sinConexion(err) && modo === "BALANZA"
          ? "Sin señal no se pueden leer las pesadas de la balanza. Elige otro modo de pesaje o espera a tener conexión."
          : mensajeError(err, "No se guardó el registro"));
      }
    } finally {
      setGuardando(false);
    }
  }

  if (!panel) return <p className="muted">{error || "Cargando el lote…"}</p>;
  const anterior = panel.registros[0];
  // El pesaje es diario (igual que el backend): solo el día de llegada puede quedar sin peso.
  const pesoObligatorio = dia > panel.lote.fecha_ingreso;
  const ultimoPesaje = panel.registros.find((r) => r.peso_muestra_g && r.fecha <= dia);
  const cerrado = panel.lote.estado !== "ACTIVO";
  const kgPorSaco = panel.inventario?.bodega.kg_por_saco ?? null;
  const usaSacos = enSacos && kgPorSaco != null;
  const set = (k: keyof typeof VACIO) => (e: React.ChangeEvent<HTMLInputElement>) => setDatos({ ...datos, [k]: valorCampo(e) });
  const pendienteDelDia = enCola.some((p) => p.loteId === loteId && p.fecha === dia);
  const yaRegistrado = panel.registros.some((r) => r.fecha === dia) || pendienteDelDia;
  const sugerido: Modo = panel.pesaje.metodo_sugerido;
  const calculado = modo === "BALANZA"
    ? balanzaDia?.estadisticas
      ? { promedio: balanzaDia.estadisticas.promedio, texto: `${balanzaDia.validas} aves válidas de la balanza · uniformidad ${num(balanzaDia.estadisticas.uniformidad)} % · CV ${num(balanzaDia.estadisticas.cv, 1)} %.` }
      : null
    : muestraCalculada(modo, datos, grupos);
  const modos = MODOS.filter((m) => m.id !== "BALANZA" || panel.balanza);
  const setGrupo = (i: number, cambio: Partial<Grupo>) => setGrupos(grupos.map((g, j) => (j === i ? { ...g, ...cambio } : g)));
  const faseElegida = fase || panel.alimento_hoy?.nombre || "";

  // Avance que se marca solo: cada paso queda hecho cuando sus datos obligatorios están completos.
  const bajasHecho = !hayBajas || datos.mortalidad !== "";
  const consumoHecho = (usaSacos ? datos.sacos !== "" : datos.alimento !== "") && datos.agua !== "";
  const pesajeHecho = !!calculado || datos.peso !== "" || !pesoObligatorio;
  const pasos = [
    { nombre: "Bajas", hecho: bajasHecho },
    { nombre: "Consumo", hecho: consumoHecho },
    { nombre: "Pesaje", hecho: pesajeHecho },
    { nombre: "Listo", hecho: bajasHecho && consumoHecho && pesajeHecho },
  ];
  const actual = pasos.findIndex((p) => !p.hecho);

  return (
    <>
      <header className="reg-cabecera">
        <div className="reg-titulo">
          <h1>Registro del día</h1>
          <span className="reg-chip"><Icon name="ave" size={16} />{panel.lote.galpon} · {panel.lote.linea} · Día {panel.dia_vida}</span>
        </div>
        {!cerrado && (
          <ol className="reg-pasos" aria-label="Avance del registro">
            {pasos.map((p, i) => (
              <li key={p.nombre} className={p.hecho ? "hecho" : i === actual ? "actual" : ""}>
                <span className="reg-paso-num">{p.hecho ? <Icon name="check" size={14} /> : i + 1}</span>
                <span className="reg-paso-nombre">{p.nombre}</span>
              </li>
            ))}
          </ol>
        )}
      </header>

      {cerrado ? (
        <Panel><Vacio icono="lotes" titulo="Este lote ya está cerrado" texto="Elige un lote activo en la barra superior para registrar el día." /></Panel>
      ) : (
        <div className="registro-layout">
          <form onSubmit={guardar} className="reg-form">
            {error && <div className="aviso riesgo"><Icon name="aviso" />{error}</div>}
            {copia !== null && (
              <div className="aviso info">
                <Icon name="aviso" />
                <span>
                  <b>Sin conexión.</b> Ves los datos del lote guardados en este equipo{copia ? ` el ${fecha(copia.slice(0, 10))} a las ${copia.slice(11, 16)}` : ""}.
                  Puedes registrar igual: se enviará solo cuando vuelva la señal.
                </span>
              </div>
            )}
            {resultado?.pendiente ? (
              <div className="aviso info">
                <Icon name="check" />
                <div>
                  <b>Registro del {fecha(resultado.fecha)} guardado en este equipo.</b> No hay señal: se enviará solo cuando vuelva la conexión
                  y entonces se revisarán las alertas. No cierres sesión hasta que se envíe.
                </div>
              </div>
            ) : resultado?.enviado ? (
              <div className="aviso ok">
                <Icon name="check" />
                <div>
                  <b>Volvió la señal: el registro del {fecha(resultado.fecha)} ya se envió.</b>{" "}
                  Si generó alertas, las verás en el <Link to="/panel">panel</Link> y en Alertas.
                </div>
              </div>
            ) : resultado && (
              <div className={resultado.alertas.length ? "aviso alerta" : "aviso ok"}>
                <Icon name={resultado.alertas.length ? "aviso" : "check"} />
                <div>
                  <b>Registro del {fecha(resultado.fecha)} guardado.</b>{" "}
                  {resultado.alertas.length
                    ? resultado.alertas.map((a) => a.mensaje).join(" ")
                    : "Todo dentro de rango."}{" "}
                  {resultado.bajas ? <><Link to="/bajas?ver=todos">Enviar las bajas al veterinario</Link> · </> : null}
                  <Link to="/panel">Ver panel</Link>
                </div>
              </div>
            )}

            <section className="reg-tarjeta reg-fecha">
              <Relleno
                etiqueta="Día que se registra"
                ayuda={pendienteDelDia ? "El registro de esta fecha espera señal para enviarse." : yaRegistrado ? "Ya hay un registro para esta fecha." : undefined}
              >
                <input type="date" aria-label="Día que se registra" value={dia} min={panel.lote.fecha_ingreso} max={hoyLocal()} onChange={(e) => setDia(e.target.value)} required />
              </Relleno>
            </section>

            <section className="reg-tarjeta" aria-labelledby="reg-bajas">
              <div className="reg-tarjeta-cabeza">
                <h2 id="reg-bajas">Bajas</h2>
                <Interruptor etiqueta="¿Hubo bajas hoy?" activo={hayBajas} onCambio={(v) => { setHayBajas(v); if (!v) setDatos({ ...datos, mortalidad: "", descartadas: "" }); }} />
              </div>
              {hayBajas ? (
                <div className="reg-campos">
                  <Relleno etiqueta="Aves muertas" unidad="aves" ayuda={`Alerta si supera ${panel.umbral_mortalidad} aves (${num(panel.umbral_mortalidad_pct, 2)} % de las vivas).`}>
                    <input type="number" aria-label="Aves muertas" min="0" max={panel.aves_vivas} inputMode="numeric" value={datos.mortalidad} onChange={set("mortalidad")} placeholder={anterior ? `ayer: ${anterior.mortalidad}` : "0"} required />
                  </Relleno>
                  <Relleno etiqueta="De ellas, sacrificadas" unidad="aves" ayuda="Aves débiles o cojas que se retiraron. El resto murió sola.">
                    <input type="number" aria-label="De ellas, sacrificadas" min="0" max={Number(datos.mortalidad || 0)} inputMode="numeric" value={datos.descartadas} onChange={set("descartadas")} placeholder="0" />
                  </Relleno>
                  {zona("BAJAS", "Foto de las aves muertas del día, por ejemplo en la bandeja de bajas, o de la hoja donde se anotaron. Sirve al veterinario para revisar la causa.")}
                </div>
              ) : (
                <p className="reg-nota"><Icon name="check" size={16} /> Sin bajas hoy: se guardará 0.</p>
              )}
            </section>

            <section className="reg-tarjeta" aria-labelledby="reg-consumo">
              <div className="reg-tarjeta-cabeza">
                <h2 id="reg-consumo">Consumo</h2>
              </div>
              <div className="reg-campos">
                <div className="relleno ancho">
                  <span className="relleno-titulo" id="reg-tipo">Tipo de alimento</span>
                  <div className="opciones" role="radiogroup" aria-labelledby="reg-tipo">
                    {FASES.map((f) => (
                      <button key={f} type="button" role="radio" aria-checked={faseElegida === f} className={faseElegida === f ? "opcion activa" : "opcion"} onClick={() => setFase(f)}>
                        {f}{panel.alimento_hoy?.nombre === f && <small> · del plan</small>}
                      </button>
                    ))}
                  </div>
                  {panel.alimento_hoy && (
                    <small className="relleno-ayuda">
                      Según el plan del veterinario hoy corresponde {panel.alimento_hoy.nombre}{panel.alimento_hoy.producto ? ` (${panel.alimento_hoy.producto})` : ""}. Cámbialo solo si diste otro.
                    </small>
                  )}
                </div>
                {usaSacos ? (
                  <Relleno
                    etiqueta={`Alimento · sacos de ${num(kgPorSaco!)} kg`}
                    unidad="sacos"
                    ayuda={<>
                      {datos.sacos !== "" ? `${num(Number(datos.sacos) * kgPorSaco!, Number.isInteger(Number(datos.sacos) * kgPorSaco!) ? 0 : 1)} kg. ` : `Sale de ${panel.inventario!.bodega.nombre}. Medio saco = 0.5. `}
                      <button type="button" className="enlace" onClick={() => setEnSacos(false)}>Anotar en kilos</button>
                    </>}
                  >
                    <input type="number" aria-label={`Alimento (sacos de ${num(kgPorSaco!)} kg)`} min="0" max={Math.ceil((panel.aves_vivas * 0.35 + 1) / kgPorSaco!)} step="0.5" inputMode="decimal" value={datos.sacos} onChange={set("sacos")}
                      placeholder={anterior ? `ayer: ${anterior.alimento_sacos != null ? num(anterior.alimento_sacos, 1) : num(anterior.alimento_kg / kgPorSaco!, 1)}` : ""} required />
                  </Relleno>
                ) : (
                  <Relleno
                    etiqueta="Alimento"
                    unidad="kg"
                    ayuda={kgPorSaco != null ? <button type="button" className="enlace" onClick={() => setEnSacos(true)}>Anotar en sacos</button> : undefined}
                  >
                    <input type="number" aria-label="Alimento (kg)" min="0" max={Math.floor(panel.aves_vivas * 0.35 + 1)} step="0.1" inputMode="decimal" value={datos.alimento} onChange={set("alimento")} placeholder={anterior ? `ayer: ${num(anterior.alimento_kg, 1)}` : ""} required />
                  </Relleno>
                )}
                <Relleno etiqueta="Agua" unidad="L" ayuda={panel.agua_medidor_hoy_l != null ? `El medidor del galpón lleva ${num(panel.agua_medidor_hoy_l, 1)} L hoy.` : undefined}>
                  <input type="number" aria-label="Agua (L)" min="0" max={Math.floor(panel.aves_vivas * 0.8 + 1)} step="0.1" inputMode="decimal" value={datos.agua} onChange={set("agua")} placeholder={anterior ? `ayer: ${num(anterior.agua_l, 1)}` : ""} required />
                </Relleno>
                <Relleno etiqueta="Horas de luz · opcional" unidad="h" ayuda="Horas que estuvo encendida la luz del galpón.">
                  <input type="number" aria-label="Horas de luz" min="0" max="24" step="0.5" inputMode="decimal" value={datos.luz} onChange={set("luz")} placeholder="Ej. 18" />
                </Relleno>
                {zona("CONSUMO", "Foto de los sacos de alimento usados, de la balanza o de la lectura del medidor de agua.")}
              </div>
            </section>

            <section className="reg-tarjeta" aria-labelledby="reg-pesaje">
              <div className="reg-tarjeta-cabeza">
                <h2 id="reg-pesaje">Pesaje</h2>
              </div>
              <div className="pesaje-modo">
                <Tabs items={modos.map((m) => ({ id: m.id, label: m.id === sugerido ? `${m.label} (sugerido)` : m.label }))} valor={modo} onCambio={(id) => setModo(id as Modo)} />
                <p className="muted">{MODOS.find((m) => m.id === modo)!.ayuda}</p>
              </div>
              <div className="reg-campos">
                {modo === "GRUPO" && (
                  <div className="pesaje-grupos relleno ancho">
                    {grupos.map((g, i) => (
                      <div className="pesaje-grupo" key={i}>
                        <span>Pesada {i + 1}</span>
                        <label className="relleno-caja mini"><span className="relleno-control"><input type="number" min="1" max="500" inputMode="numeric" aria-label="Aves" placeholder="Aves" value={g.aves} onChange={(e) => setGrupo(i, { aves: valorCampo(e) })} /><em aria-hidden="true">aves</em></span></label>
                        <label className="relleno-caja mini"><span className="relleno-control"><input type="number" min="0" step="0.01" inputMode="decimal" aria-label="Kilos" placeholder="Kilos" value={g.kg} onChange={(e) => setGrupo(i, { kg: valorCampo(e) })} /><em aria-hidden="true">kg</em></span></label>
                        {grupos.length > 1 && <button type="button" className="btn small secondary" onClick={() => setGrupos(grupos.filter((_, j) => j !== i))}>Quitar</button>}
                      </div>
                    ))}
                    <button type="button" className="btn small secondary" onClick={() => setGrupos([...grupos, { aves: "", kg: "" }])}><Icon name="mas" size={15} /> Otra pesada</button>
                  </div>
                )}
                {modo === "BALANZA" && balanzaDia && !balanzaDia.suficiente && (
                  <div className="aviso alerta relleno ancho">
                    <Icon name="aviso" />
                    <span>La balanza tiene {balanzaDia.validas} pesada(s) válida(s) del {fecha(dia)}. Se necesitan al menos 5: elige otro modo o espera más pesadas.</span>
                  </div>
                )}
                {modo === "INDIVIDUAL" && <PesosChips etiqueta="Pesos de cada ave (g)" valor={datos.pesos} ejemplo="2950" onCambio={(t) => setDatos({ ...datos, pesos: t })} />}
                {modo === "SEXO" && (
                  <>
                    <PesosChips etiqueta="Machos (g)" valor={datos.machos} ejemplo="3150" onCambio={(t) => setDatos({ ...datos, machos: t })} />
                    <PesosChips etiqueta="Hembras (g)" valor={datos.hembras} ejemplo="2700" onCambio={(t) => setDatos({ ...datos, hembras: t })} />
                  </>
                )}
                <Relleno
                  etiqueta={pesoObligatorio ? "Peso promedio por ave" : "Peso promedio por ave · opcional el día de llegada"}
                  unidad="g"
                  ayuda={calculado
                    ? `${calculado.texto} Para hoy la curva ${panel.lote.linea} espera cerca de ${num(panel.peso_esperado_g)} g.`
                    : pesoObligatorio
                      ? `El pesaje es diario: con él se calcula la conversión del día. La curva ${panel.lote.linea} espera cerca de ${num(panel.peso_esperado_g)} g.`
                      : `El día de llegada puede quedar vacío si ya se anotó el peso de los pollitos al abrir el lote.`}
                >
                  <input type="number" aria-label="Peso promedio por ave (g)" min="25" max="6000" step="1" inputMode="numeric" value={calculado ? Math.round(calculado.promedio) : datos.peso} onChange={set("peso")} placeholder={`≈ ${num(Math.round(panel.peso_esperado_g))}`} required={pesoObligatorio} readOnly={!!calculado} />
                </Relleno>
                {zona("PESAJE", "Foto de la balanza con el grupo de pollos pesado o de la hoja de pesaje.")}
              </div>
            </section>

            {/* Fija abajo: siempre a mano sin bajar hasta el final. */}
            <div className="reg-pie">
              <span className="reg-pie-estado">{actual === -1 ? <><Icon name="check" size={16} /> Todo listo para guardar</> : `Falta: ${pasos[actual].nombre.toLowerCase()}`}</span>
              <button className="btn secondary" type="button" onClick={() => { setDatos(VACIO); setHayBajas(true); setError(""); }}>Limpiar</button>
              <button className="btn primario" type="submit" disabled={guardando || yaRegistrado}>
                {guardando ? "Guardando…" : "Guardar registro"}
              </button>
            </div>
          </form>

          <aside className="reg-tarjeta reg-referencia" aria-labelledby="reg-ref">
            <h2 id="reg-ref">Referencia del lote</h2>
            <div className="reg-ref-cifras">
              <div><Icon name="calendario" size={18} /><span>Día de vida</span><strong>{panel.dia_vida}</strong></div>
              <div><Icon name="ave" size={18} /><span>Aves vivas</span><strong>{num(panel.aves_vivas)}</strong></div>
              <div><Icon name="peso" size={18} /><span>Peso esperado hoy</span><strong>{num(panel.peso_esperado_g)} g</strong></div>
              <div><Icon name="aviso" size={18} /><span>Umbral de bajas</span><strong>{panel.umbral_mortalidad} aves</strong><small>{num(panel.umbral_mortalidad_pct, 2)} % de las vivas</small></div>
            </div>
            <h3>Último registro {anterior ? `· ${fecha(anterior.fecha)}` : ""}</h3>
            {anterior ? (
              <div className="referencia">
                <div><span>Bajas</span><strong>{anterior.mortalidad}</strong></div>
                <div><span>Alimento</span><strong>{num(anterior.alimento_kg, 1)} kg</strong></div>
                <div><span>Agua</span><strong>{num(anterior.agua_l, 1)} L</strong></div>
                <div><span>Último pesaje</span><strong>{ultimoPesaje ? `${num(ultimoPesaje.peso_muestra_g ?? 0)} g · ${fecha(ultimoPesaje.fecha)}` : "—"}</strong></div>
              </div>
            ) : <p className="muted">Todavía no hay registros en este lote.</p>}
          </aside>
        </div>
      )}
    </>
  );
}
