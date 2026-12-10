import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { api, num, type Rol } from "../api";
import { useAuth } from "../auth";
import AlertasCorreo from "../components/AlertasCorreo";
import Cuentas from "../components/Cuentas";
import MiCuenta from "../components/MiCuenta";
import MiTelegram from "../components/MiTelegram";
import TelegramCliente from "../components/TelegramCliente";
import { Campo, PageHeader, Panel, Tabs, mensajeError, useToast } from "../components/ui";
import { useLote } from "../lote";
import { valorCampo } from "../textos";

/** Qué cuentas crea y gestiona cada rol del cliente (lo mismo que valida el backend). */
const PERSONAL: Partial<Record<Rol, { crea: Rol[]; gestiona: Rol[] }>> = {
  PRODUCTOR: { crea: ["OPERARIO", "VETERINARIO"], gestiona: ["OPERARIO", "VETERINARIO"] },
};

export default function Configuracion() {
  const { usuario } = useAuth();
  const { resumen, recargar } = useLote();
  const avisar = useToast();
  const rol = usuario?.rol ?? "OPERARIO";
  const personal = PERSONAL[rol];
  const veUmbral = rol === "VETERINARIO";
  const pestanas = [
    ...(personal ? [{ id: "cuentas", label: "Personal" }] : []),
    ...(veUmbral ? [{ id: "parametros", label: "Parámetros de alerta" }] : []),
    { id: "notificaciones", label: "Notificaciones" },
    { id: "cuenta", label: "Mi cuenta" },
  ];
  const { search } = useLocation();
  const pedida = new URLSearchParams(search).get("pestana");
  const [pestana, setPestana] = useState(pestanas.some((p) => p.id === pedida) ? pedida! : pestanas[0].id);
  // Desde el menú del usuario se puede pedir otra pestaña estando ya en esta pantalla.
  useEffect(() => {
    setPestana(pedida && pestanas.some((p) => p.id === pedida) ? pedida : pestanas[0].id);
  }, [pedida]);
  const [umbral, setUmbral] = useState(String(resumen?.umbral_mortalidad_pct ?? 0.4));
  const [guardando, setGuardando] = useState(false);
  const [meta, setMeta] = useState(String(resumen?.meta_mortalidad_pct ?? 5));
  const [guardandoMeta, setGuardandoMeta] = useState(false);

  useEffect(() => {
    if (resumen) {
      setUmbral(String(resumen.umbral_mortalidad_pct));
      setMeta(String(resumen.meta_mortalidad_pct));
    }
  }, [resumen]);

  async function guardarMeta(e: React.FormEvent) {
    e.preventDefault();
    setGuardandoMeta(true);
    try {
      await api("/meta-mortalidad", { method: "PUT", body: JSON.stringify({ meta_pct: Number(meta) }) });
      await recargar();
      avisar("Meta de mortalidad actualizada.");
    } catch (err) {
      avisar(mensajeError(err, "No se guardó"), "riesgo");
    } finally {
      setGuardandoMeta(false);
    }
  }

  async function guardar(e: React.FormEvent) {
    e.preventDefault();
    setGuardando(true);
    try {
      await api("/umbral", { method: "PUT", body: JSON.stringify({ mortalidad_pct: Number(umbral) }) });
      await recargar();
      avisar("Umbral actualizado. El próximo registro del día lo va a usar.");
    } catch (err) {
      avisar(mensajeError(err, "No se guardó"), "riesgo");
    } finally {
      setGuardando(false);
    }
  }

  return (
    <>
      <PageHeader
        titulo={personal ? "Personal y ajustes" : veUmbral ? "Parámetros y cuenta" : "Mi cuenta"}
        descripcion={
          personal
            ? `Cuentas del personal de ${resumen?.organizacion.nombre ?? "la organización"}.`
            : veUmbral
              ? "El valor clínico que dispara las alertas de salud y los datos de tu cuenta."
              : "Tus datos de contacto y tus últimos accesos."
        }
      />
      {pestanas.length > 1 && (
        <div style={{ marginBottom: 16 }}>
          <Tabs valor={pestana} onCambio={setPestana} items={pestanas} />
        </div>
      )}

      {pestana === "cuentas" && personal && (
        <Cuentas
          roles={personal.crea}
          gestiona={personal.gestiona}
          titulo="Personal autorizado"
          descripcion={
            rol === "PRODUCTOR"
              ? "Agrega a tus operarios y médicos veterinarios. Cada alta genera una clave temporal."
              : "Cada alta genera una clave temporal que la persona cambia al entrar."
          }
        />
      )}

      {pestana === "notificaciones" && (
        <div style={{ display: "grid", gap: 16 }}>
          <MiTelegram />
          <AlertasCorreo />
          {personal && <TelegramCliente />}
        </div>
      )}

      {pestana === "cuenta" && <MiCuenta />}

      {pestana === "parametros" && veUmbral && (
        <Panel titulo="Umbral de mortalidad diaria" descripcion="Lo define el médico veterinario. Es un porcentaje de las aves vivas, así sirve igual para lotes grandes y chicos.">
          <form onSubmit={guardar} style={{ maxWidth: 460 }}>
            <Campo
              label="Mortalidad de un día que dispara alerta de salud (%)"
              ayuda={`Se compara con cada registro del día. Con ${umbral || 0} %, en un lote de 5 000 aves la alerta salta con más de ${Math.max(1, Math.ceil(5000 * Number(umbral || 0) / 100))} bajas; en uno de 1 000, con más de ${Math.max(1, Math.ceil(1000 * Number(umbral || 0) / 100))}.`}
            >
              <input type="number" min="0.05" max="5" step="0.05" inputMode="decimal" value={umbral} onChange={(e) => setUmbral(valorCampo(e))} required />
            </Campo>
            <button className="btn" type="submit" disabled={guardando} style={{ marginTop: 16 }}>
              {guardando ? "Guardando…" : "Guardar umbral"}
            </button>
          </form>
        </Panel>
      )}

      {pestana === "parametros" && veUmbral && (
        <div style={{ marginTop: 16 }}>
          <Panel titulo="Meta de mortalidad a la saca" descripcion="La mortalidad por edad se compara con el promedio de los lotes cerrados de cada granja. Mientras una granja no los tenga, se usa esta meta.">
            <form onSubmit={guardarMeta} style={{ maxWidth: 460 }}>
              <Campo
                label="Mortalidad esperada al día de la saca (%)"
                ayuda={`Se reparte por semanas como suele pasar en engorde: cerca del 30 % de las bajas en la primera semana y otra subida al final. Con ${meta || 0} %, se esperan unos ${num(Number(meta || 0) * 0.3, 2)} % al día 7.`}
              >
                <input type="number" min="1" max="15" step="0.5" inputMode="decimal" value={meta} onChange={(e) => setMeta(valorCampo(e))} required />
              </Campo>
              <button className="btn" type="submit" disabled={guardandoMeta} style={{ marginTop: 16 }}>
                {guardandoMeta ? "Guardando…" : "Guardar meta"}
              </button>
            </form>
          </Panel>
        </div>
      )}
    </>
  );
}
