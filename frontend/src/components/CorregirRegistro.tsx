import { useEffect, useState } from "react";
import { api, fecha, num, type CorreccionRegistro, type RegistroDia } from "../api";
import { Campo, DrawerForm, Seccion, mensajeError } from "./ui";

const ROL: Record<string, string> = { PRODUCTOR: "productor", OPERARIO: "operario", VETERINARIO: "veterinario" };

function fechaHora(iso: string) {
  return new Date(iso).toLocaleString("es-PE", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
}

/** Si el registro todavía se corrige sin trámite (24 h desde que se guardó). */
export function dentroDelPlazo(r: RegistroDia, ahora = new Date()) {
  return new Date(r.plazo_correccion) >= ahora;
}

/** Quién puede corregir: el productor siempre (pasadas las 24 h, con motivo); el operario, dentro de las 24 h. */
export function puedeCorregir(r: RegistroDia, rol: string) {
  return rol === "PRODUCTOR" || (rol === "OPERARIO" && dentroDelPlazo(r));
}

/** Corrige un registro ya guardado y muestra su historial de correcciones. */
export default function CorregirRegistro({ registro: r, onCerrar, onGuardado }: {
  registro: RegistroDia | null;
  onCerrar: () => void;
  onGuardado: (mensaje: string, riesgo: boolean) => void;
}) {
  const enSacos = r?.alimento_sacos != null;
  const vacio = { mortalidad: "", descartadas: "", alimento: "", agua: "", peso: "", motivo: "" };
  const [form, setForm] = useState(vacio);
  const [historial, setHistorial] = useState<CorreccionRegistro[] | null>(null);
  const [error, setError] = useState("");
  const [guardando, setGuardando] = useState(false);

  useEffect(() => {
    setError("");
    setHistorial(null);
    if (!r) return;
    setForm({
      mortalidad: String(r.mortalidad),
      descartadas: String(r.descartadas),
      alimento: String(enSacos ? r.alimento_sacos : r.alimento_kg),
      agua: String(r.agua_l),
      peso: r.peso_muestra_g ? String(r.peso_muestra_g) : "",
      motivo: "",
    });
    api<{ correcciones: CorreccionRegistro[] }>(`/registros/${r.id}/correcciones`).then((d) => setHistorial(d.correcciones)).catch(() => setHistorial([]));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [r?.id]);

  if (!r) return <DrawerForm abierto={false} titulo="Corregir registro" onCerrar={onCerrar} onGuardar={() => undefined}>{null}</DrawerForm>;
  const plazo = dentroDelPlazo(r);
  const set = (campo: keyof typeof vacio) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setForm({ ...form, [campo]: e.target.value });

  async function guardar() {
    if (!r) return;
    setError("");
    // Solo se envía lo que cambió.
    const cambios: Record<string, number | string> = {};
    const numero = (v: string) => Number(v.replace(",", "."));
    if (numero(form.mortalidad) !== r.mortalidad) cambios.mortalidad = numero(form.mortalidad);
    if (numero(form.descartadas) !== r.descartadas) cambios.descartadas = numero(form.descartadas);
    if (enSacos ? numero(form.alimento) !== r.alimento_sacos : numero(form.alimento) !== r.alimento_kg) {
      cambios[enSacos ? "alimento_sacos" : "alimento_kg"] = numero(form.alimento);
    }
    if (numero(form.agua) !== r.agua_l) cambios.agua_l = numero(form.agua);
    if (form.peso && numero(form.peso) !== r.peso_muestra_g) cambios.peso_muestra_g = numero(form.peso);
    if (!Object.keys(cambios).length) {
      setError("No cambiaste ningún dato.");
      return;
    }
    setGuardando(true);
    try {
      const data = await api<{ alertas: { mensaje: string }[] }>(`/registros/${r.id}`, {
        method: "PUT",
        body: JSON.stringify({ ...cambios, motivo: form.motivo.trim() }),
      });
      onGuardado(data.alertas.length ? data.alertas[0].mensaje : `Registro del ${fecha(r.fecha)} corregido. El cambio quedó en el historial.`, data.alertas.length > 0);
    } catch (err) {
      setError(mensajeError(err, "No se guardó la corrección"));
    } finally {
      setGuardando(false);
    }
  }

  return (
    <DrawerForm
      abierto
      titulo={`Corregir el registro del ${fecha(r.fecha)}`}
      descripcion={plazo
        ? `El cambio queda en el historial con tu nombre. Puedes corregirlo hasta el ${fechaHora(r.plazo_correccion)}`
        : "Pasaron 24 horas desde que se guardó: la corrección queda documentada con su motivo."}
      onCerrar={onCerrar}
      onGuardar={guardar}
      guardando={guardando}
      textoGuardar="Guardar corrección"
      error={error}
    >
      <Seccion titulo="Datos del día">
        <Campo label="Aves muertas">
          <input type="number" min="0" step="1" inputMode="numeric" value={form.mortalidad} onChange={set("mortalidad")} required />
        </Campo>
        <Campo label="De ellas, sacrificadas">
          <input type="number" min="0" step="1" inputMode="numeric" value={form.descartadas} onChange={set("descartadas")} required />
        </Campo>
        <Campo label={enSacos ? "Alimento (sacos)" : "Alimento (kg)"}>
          <input type="number" min="0" step={enSacos ? "0.5" : "0.1"} inputMode="decimal" value={form.alimento} onChange={set("alimento")} required />
        </Campo>
        <Campo label="Agua (L)">
          <input type="number" min="0" step="0.1" inputMode="decimal" value={form.agua} onChange={set("agua")} required />
        </Campo>
        <Campo label="Peso promedio (g)" ayuda={r.con_muestra ? "Sale de la muestra pesada ave por ave: no se cambia a mano." : r.peso_muestra_g ? undefined : "Ese día no se pesó. Déjalo vacío si así fue."}>
          <input type="number" min="25" max="6000" step="1" inputMode="numeric" value={form.peso} onChange={set("peso")} disabled={r.con_muestra} />
        </Campo>
      </Seccion>
      <Seccion titulo="Motivo">
        <Campo label={plazo ? "Motivo (opcional)" : "Motivo de la corrección"} ancho ayuda={plazo ? undefined : "Obligatorio: queda junto al cambio para cualquier revisión posterior."}>
          <textarea rows={2} maxLength={300} value={form.motivo} onChange={set("motivo")} required={!plazo} minLength={plazo ? undefined : 5}
            placeholder="Por ejemplo: se contaron dos veces las bajas del galpón" />
        </Campo>
      </Seccion>
      <Seccion titulo="Historial de correcciones">
        {historial === null ? (
          <p className="muted" style={{ margin: 0 }}>Cargando…</p>
        ) : historial.length === 0 ? (
          <p className="muted" style={{ margin: 0 }}>Este registro no se ha corregido.</p>
        ) : (
          <ul className="historial-correcciones">
            {historial.map((c) => (
              <li key={c.id}>
                <span>
                  <b>{fechaHora(c.creada_en)}</b> · {c.usuario}{c.rol ? ` (${ROL[c.rol] ?? c.rol})` : ""}
                  {c.fuera_de_plazo && <em> · después de las 24 h</em>}
                </span>
                <span>
                  {c.cambios.map((x) => `${x.nombre}: ${x.antes == null ? "—" : num(x.antes, 1)} → ${x.despues == null ? "—" : num(x.despues, 1)}`).join(" · ")}
                </span>
                {c.motivo && <small>Motivo: {c.motivo}</small>}
              </li>
            ))}
          </ul>
        )}
      </Seccion>
    </DrawerForm>
  );
}
