import { useEffect, useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { Campo, DrawerForm, Icon, PageHeader, Panel, Seccion, Vacio, mensajeError, useToast } from "../components/ui";
import { valorCampo } from "../textos";

type Medicamento = { nombre: string; uso: string; dosis: string[]; vias: string[]; dias: number; carencia: number };
type VacunaCat = { nombre: string; dia: number; via: string; nota: string };
export type Protocolo = {
  id: number; diagnostico: string; medicamento: string; dosis: string; via: string; dias: number; carencia: number; indicaciones: string;
  antibiotico: { grupo: string; ameg: string } | null;
};
type ItemPlan = { vacuna: string; dia: number; nota: string };
type Datos = { tratamientos: Protocolo[]; vacunas: ItemPlan[] };

const VACIO = { diagnostico: "", medicamento: "", dosis: "", via: "", dias: "", carencia: "", indicaciones: "" };

export default function Protocolos() {
  const { usuario } = useAuth();
  const avisar = useToast();
  const esVet = usuario?.rol === "VETERINARIO";
  const [datos, setDatos] = useState<Datos | null>(null);
  const [cat, setCat] = useState<{ medicamentos: Medicamento[]; vacunas: VacunaCat[] } | null>(null);
  const [error, setError] = useState("");
  const [editando, setEditando] = useState<number | "nuevo" | null>(null);
  const [form, setForm] = useState(VACIO);
  const [plan, setPlan] = useState<ItemPlan[]>([]);
  const [planCambiado, setPlanCambiado] = useState(false);
  const [guardando, setGuardando] = useState(false);
  const [errorForm, setErrorForm] = useState("");

  useEffect(() => {
    Promise.all([api<Datos>("/protocolos"), api<{ medicamentos: Medicamento[]; vacunas: VacunaCat[] }>("/catalogo/sanidad")])
      .then(([d, c]) => { setDatos(d); setPlan(d.vacunas); setCat(c); })
      .catch((err) => setError(mensajeError(err)));
  }, []);

  if (!datos || !cat) return <p className="muted">{error || "Cargando protocolos…"}</p>;
  const producto = cat.medicamentos.find((m) => m.nombre === form.medicamento) ?? null;

  function abrir(p?: Protocolo) {
    setForm(p ? { diagnostico: p.diagnostico, medicamento: p.medicamento, dosis: p.dosis, via: p.via, dias: String(p.dias), carencia: String(p.carencia), indicaciones: p.indicaciones } : VACIO);
    setErrorForm("");
    setEditando(p ? p.id : "nuevo");
  }

  function elegirMedicamento(nombre: string) {
    const m = cat!.medicamentos.find((x) => x.nombre === nombre);
    setForm({ ...form, medicamento: nombre, dosis: m?.dosis[0] ?? "", via: m?.vias[0] ?? "", dias: m ? String(m.dias) : "", carencia: m ? String(m.carencia) : "" });
  }

  async function guardar() {
    setErrorForm("");
    setGuardando(true);
    try {
      const cuerpo = JSON.stringify({ ...form, dias: Number(form.dias), carencia: Number(form.carencia) });
      setDatos(await api<Datos>(editando === "nuevo" ? "/protocolos/tratamientos" : `/protocolos/tratamientos/${editando}`, { method: editando === "nuevo" ? "POST" : "PUT", body: cuerpo }));
      setEditando(null);
      avisar("Protocolo guardado. Ya puedes usarlo al indicar un tratamiento.");
    } catch (err) {
      setErrorForm(mensajeError(err, "No se guardó el protocolo"));
    } finally {
      setGuardando(false);
    }
  }

  async function quitar(p: Protocolo) {
    if (!window.confirm(`¿Quitar el protocolo «${p.diagnostico}»? Los tratamientos ya indicados no cambian.`)) return;
    try {
      setDatos(await api<Datos>(`/protocolos/tratamientos/${p.id}`, { method: "DELETE" }));
    } catch (err) {
      avisar(mensajeError(err, "No se quitó el protocolo"));
    }
  }

  async function guardarPlan() {
    try {
      const d = await api<Datos>("/protocolos/vacunas", { method: "PUT", body: JSON.stringify({ vacunas: plan }) });
      setDatos(d);
      setPlan(d.vacunas);
      setPlanCambiado(false);
      avisar("Plan de vacunación guardado. Aplícalo a cada lote desde Vacunas y tratamientos.");
    } catch (err) {
      avisar(mensajeError(err, "No se guardó el plan"));
    }
  }

  const cambiarPlan = (nuevo: ItemPlan[]) => { setPlan(nuevo); setPlanCambiado(true); };
  const libres = cat.vacunas.filter((v) => !plan.some((p) => p.vacuna === v.nombre));
  const set = (k: keyof typeof VACIO) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setForm({ ...form, [k]: valorCampo(e as React.ChangeEvent<HTMLInputElement>) });

  return (
    <>
      <PageHeader
        titulo="Protocolos"
        descripcion="Recetas modelo por diagnóstico y plan de vacunación del cliente. Los define el veterinario; así cada lote se trata con el mismo criterio."
        acciones={esVet && <button className="btn primario" type="button" onClick={() => abrir()}><Icon name="mas" /> Nuevo protocolo</button>}
      />

      <Panel titulo="Protocolos de tratamiento" descripcion="Al indicar un tratamiento, el veterinario elige uno y se llenan medicamento, dosis, vía, días, carencia y diagnóstico." sinPadding>
        {datos.tratamientos.length === 0 ? (
          <Vacio icono="sanidad" titulo="Sin protocolos" texto={esVet ? "Crea tu primera receta modelo, por ejemplo para colibacilosis o enfermedad respiratoria." : "El veterinario todavía no definió protocolos."} />
        ) : (
          <div className="tabla-wrap">
            <table>
              <thead><tr><th>Diagnóstico</th><th>Medicamento</th><th>Dosis y vía</th><th className="num">Días</th><th className="num">Carencia</th>{esVet && <th />}</tr></thead>
              <tbody>
                {datos.tratamientos.map((p) => (
                  <tr key={p.id}>
                    <td className="celda-principal"><strong>{p.diagnostico}</strong>{p.indicaciones && <small>{p.indicaciones}</small>}</td>
                    <td className="celda-principal">
                      <strong>{p.medicamento}</strong>
                      {p.antibiotico && <small>{p.antibiotico.grupo} · AMEG {p.antibiotico.ameg}{p.antibiotico.ameg <= "B" ? " (restringir)" : ""}</small>}
                    </td>
                    <td>{p.dosis} · {p.via.toLowerCase()}</td>
                    <td className="num">{p.dias}</td>
                    <td className="num">{p.carencia} d</td>
                    {esVet && (
                      <td style={{ whiteSpace: "nowrap", textAlign: "right" }}>
                        <button className="btn small secondary" type="button" onClick={() => abrir(p)}>Editar</button>{" "}
                        <button className="btn small secondary" type="button" onClick={() => quitar(p)}>Quitar</button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      <Panel
        titulo="Plan de vacunación del cliente"
        descripcion="Vacunas y edad de aplicación. En cada lote nuevo, el veterinario lo programa con un clic desde Vacunas y tratamientos."
        acciones={esVet && planCambiado && <button className="btn primario small" type="button" onClick={guardarPlan}>Guardar plan</button>}
        sinPadding
      >
        {plan.length === 0 && !esVet ? (
          <Vacio icono="sanidad" titulo="Sin plan de vacunación" texto={esVet ? "Agrega cada vacuna con su día de vida. El plan se programa solo en cada lote nuevo." : "El veterinario todavía no definió el plan. Cuando lo haga, cada lote nuevo traerá sus vacunas programadas."} />
        ) : (
          <div className="tabla-wrap">
            <table>
              <thead><tr><th>Vacuna</th><th className="num">Día de vida</th><th>Nota</th>{esVet && <th />}</tr></thead>
              <tbody>
                {[...plan].sort((a, b) => a.dia - b.dia).map((item) => (
                  <tr key={item.vacuna}>
                    <td>{item.vacuna}</td>
                    <td className="num">
                      {esVet ? (
                        <input type="number" min="0" max="60" value={item.dia} style={{ width: 80 }} aria-label={`Día de ${item.vacuna}`}
                          onChange={(e) => cambiarPlan(plan.map((p) => (p.vacuna === item.vacuna ? { ...p, dia: Math.max(0, Math.min(60, Number(e.target.value) || 0)) } : p)))} />
                      ) : item.dia}
                    </td>
                    <td>
                      {esVet ? (
                        <input value={item.nota} maxLength={200} placeholder="Opcional" aria-label={`Nota de ${item.vacuna}`}
                          onChange={(e) => cambiarPlan(plan.map((p) => (p.vacuna === item.vacuna ? { ...p, nota: e.target.value } : p)))} />
                      ) : item.nota || <span className="muted">—</span>}
                    </td>
                    {esVet && <td style={{ textAlign: "right" }}><button className="btn small secondary" type="button" onClick={() => cambiarPlan(plan.filter((p) => p.vacuna !== item.vacuna))}>Quitar</button></td>}
                  </tr>
                ))}
              </tbody>
            </table>
            {esVet && (
              <div className="plan-agregar">
                {plan.length === 0 && (
                  <button className="btn small secondary" type="button" onClick={() => cambiarPlan(cat.vacunas.filter((v) => v.dia > 0).map((v) => ({ vacuna: v.nombre, dia: v.dia, nota: "" })))}>
                    Partir del calendario base
                  </button>
                )}
                {libres.length > 0 && (
                  <select value="" onChange={(e) => {
                    const v = cat.vacunas.find((x) => x.nombre === e.target.value);
                    if (v) cambiarPlan([...plan, { vacuna: v.nombre, dia: v.dia, nota: "" }]);
                  }} aria-label="Agregar vacuna al plan">
                    <option value="">Agregar vacuna…</option>
                    {libres.map((v) => <option key={v.nombre} value={v.nombre}>{v.nombre} (día {v.dia})</option>)}
                  </select>
                )}
              </div>
            )}
          </div>
        )}
      </Panel>

      <DrawerForm
        abierto={editando !== null}
        titulo={editando === "nuevo" ? "Nuevo protocolo" : "Editar protocolo"}
        descripcion="Receta modelo: al usarla, el veterinario solo ajusta la fecha y las aves a tratar."
        onCerrar={() => setEditando(null)}
        onGuardar={guardar}
        guardando={guardando}
        textoGuardar="Guardar protocolo"
        error={errorForm}
      >
        <Seccion titulo="Diagnóstico">
          <Campo label="Diagnóstico" ancho><input value={form.diagnostico} maxLength={120} required onChange={set("diagnostico")} placeholder="Ej. Colibacilosis" /></Campo>
        </Seccion>
        <Seccion titulo="Receta">
          <Campo label="Medicamento" ancho ayuda={producto ? `Uso: ${producto.uso}.` : undefined}>
            <select value={form.medicamento} onChange={(e) => elegirMedicamento(e.target.value)} required>
              <option value="" disabled>Seleccionar medicamento…</option>
              {cat.medicamentos.map((m) => <option key={m.nombre}>{m.nombre}</option>)}
            </select>
          </Campo>
          <Campo label="Dosis">
            <select value={form.dosis} onChange={set("dosis")} disabled={!producto} required>
              {producto?.dosis.map((d) => <option key={d}>{d}</option>)}
            </select>
          </Campo>
          <Campo label="Vía">
            <select value={form.via} onChange={set("via")} disabled={!producto} required>
              {producto?.vias.map((v) => <option key={v}>{v}</option>)}
            </select>
          </Campo>
          <Campo label="Días de tratamiento"><input type="number" min="1" max="30" value={form.dias} onChange={set("dias")} required /></Campo>
          <Campo label="Días de carencia" ayuda={producto ? `Mínimo ${producto.carencia} según la etiqueta.` : undefined}>
            <input type="number" min={producto?.carencia ?? 0} max="60" value={form.carencia} onChange={set("carencia")} required />
          </Campo>
          <Campo label="Indicaciones para el personal (opcional)" ancho>
            <textarea rows={3} maxLength={1000} value={form.indicaciones} onChange={set("indicaciones")} placeholder="Ej. Preparar el agua con medicamento cada mañana; retirar la cama húmeda" />
          </Campo>
        </Seccion>
      </DrawerForm>
    </>
  );
}
