import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, fecha, num } from "../api";
import PrimerosPasos from "../components/PrimerosPasos";
import { Icon, PageHeader, Panel, Vacio, mensajeError } from "../components/ui";
import { useLote } from "../lote";

type Pendientes = {
  bajas: number; bajas_prioritarias: number; vacunas_por_aprobar: number; vacunas_por_revisar: number;
  tratamientos_por_validar: number; alertas_salud: number; oximetria: number; laboratorio: number; bioseguridad: number;
  causas_por_confirmar: number;
};
type LoteBandeja = {
  lote_id: number; granja: string; galpon: string; linea: string; dia_vida: number; aves_vivas: number; mortalidad_pct: number;
  ultimo_registro: { fecha: string; mortalidad: number } | null; tratamientos_sin_iniciar: number; dias_sin_oximetria: number | null;
  pendientes: Pendientes; total: number;
};
type Datos = {
  umbral_pct: number; total: number; lotes: LoteBandeja[]; medicamentos: { vencidos: number; por_vencer: number };
  visitas: { id: number; lote_id: number; galpon: string; fecha: string; vencida: boolean; motivo: string; detalle: string }[];
};

/** Cada pendiente: cómo se nombra y a qué pantalla lleva. */
function tareas(l: LoteBandeja) {
  const p = l.pendientes;
  return [
    p.bajas > 0 && { texto: `${p.bajas} día(s) con bajas por revisar (sobre el umbral o enviadas por el personal)`, ruta: "/bajas", urgente: true, icono: "ave" as const },
    p.causas_por_confirmar > 0 && { texto: `${p.causas_por_confirmar} causa(s) de bajas por confirmar: ya está el resultado o la visita`, ruta: "/bajas?ver=confirmar", urgente: false, icono: "ave" as const },
    p.alertas_salud > 0 && { texto: `${p.alertas_salud} alerta(s) de salud abiertas`, ruta: "/alertas", urgente: true, icono: "alertas" as const },
    p.tratamientos_por_validar > 0 && { texto: `${p.tratamientos_por_validar} tratamiento(s) aplicados por validar`, ruta: "/sanidad?pestana=tratamientos", urgente: false, icono: "sanidad" as const },
    p.vacunas_por_aprobar > 0 && { texto: `${p.vacunas_por_aprobar} fecha(s) de vacuna por aprobar`, ruta: "/sanidad?pestana=vacunas", urgente: false, icono: "sanidad" as const },
    p.vacunas_por_revisar > 0 && { texto: `${p.vacunas_por_revisar} vacuna(s) aplicadas por dar conformidad`, ruta: "/sanidad?pestana=vacunas", urgente: false, icono: "sanidad" as const },
    p.laboratorio > 0 && { texto: `${p.laboratorio} muestra(s) de laboratorio sin resultado hace más de 7 días`, ruta: "/laboratorio", urgente: false, icono: "grafico" as const },
    p.bioseguridad > 0 && { texto: "Inspección de bioseguridad de la granja: más de 30 días sin hacerla", ruta: "/bioseguridad", urgente: false, icono: "llave" as const },
    p.oximetria > 0 && { texto: l.dias_sin_oximetria == null ? "Oximetría: aún no hay mediciones" : `Oximetría: última hace ${l.dias_sin_oximetria} días`, ruta: "/sanidad?pestana=oximetria", urgente: false, icono: "sanidad" as const },
  ].filter(Boolean) as { texto: string; ruta: string; urgente: boolean; icono: "ave" | "alertas" | "sanidad" | "grafico" | "llave" }[];
}

export default function BandejaVeterinario() {
  const { elegir } = useLote();
  const navegar = useNavigate();
  const [datos, setDatos] = useState<Datos | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Datos>("/veterinario/bandeja").then(setDatos).catch((err) => setError(mensajeError(err)));
  }, []);

  const ir = (loteId: number, ruta: string) => {
    elegir(loteId);
    navegar(ruta);
  };

  if (!datos) return <p className="muted">{error || "Cargando tu bandeja…"}</p>;

  return (
    <>
      <PageHeader
        titulo="Mi bandeja"
        descripcion={datos.total
          ? `${datos.total} pendiente(s) en ${datos.lotes.filter((l) => l.total).length} lote(s). Primero los lotes con bajas sobre el umbral (${num(datos.umbral_pct, 2)} % de las aves vivas en un día).`
          : "No tienes pendientes en los lotes activos."}
      />

      <PrimerosPasos />

      {(datos.medicamentos.vencidos > 0 || datos.medicamentos.por_vencer > 0) && (
        <div className={datos.medicamentos.vencidos ? "aviso riesgo" : "aviso alerta"}>
          <Icon name="aviso" />
          <span>
            Almacén de medicamentos:
            {datos.medicamentos.vencidos > 0 && <> <b>{datos.medicamentos.vencidos} lote(s) vencido(s)</b> con existencias.</>}
            {datos.medicamentos.por_vencer > 0 && <> {datos.medicamentos.por_vencer} por vencer en 30 días.</>}{" "}
            <button type="button" className="link-button" onClick={() => navegar("/medicamentos")}>Ver libro</button>
          </span>
        </div>
      )}

      {datos.visitas.length > 0 && (
        <Panel titulo="Visitas programadas" descripcion="Al volver del galpón, registra el informe: le llega al productor.">
          <ul className="bandeja-visitas">
            {datos.visitas.map((v) => (
              <li key={v.id}>
                <b style={v.vencida ? { color: "var(--riesgo)" } : undefined}>{fecha(v.fecha)}{v.vencida ? " · sin informe" : ""}</b>
                <span>{v.galpon} · {v.motivo}{v.detalle ? ` · ${v.detalle}` : ""}</span>
                <button type="button" className="btn small secondary" onClick={() => ir(v.lote_id, "/visitas")}>Registrar informe</button>
              </li>
            ))}
          </ul>
        </Panel>
      )}

      {datos.lotes.length === 0 ? (
        <Panel><Vacio icono="lotes" titulo="No hay lotes activos" texto="Cuando el productor abra un lote, sus pendientes aparecerán aquí." /></Panel>
      ) : (
        <div className="bandeja-lotes">
          {datos.lotes.map((l) => {
            const lista = tareas(l);
            return (
              <Panel
                key={l.lote_id}
                titulo={`${l.galpon} · ${l.linea}`}
                descripcion={`${l.granja} · día ${l.dia_vida} · ${num(l.aves_vivas)} aves · mortalidad ${num(l.mortalidad_pct, 2)} %${l.ultimo_registro ? ` · último registro (${fecha(l.ultimo_registro.fecha)}): ${l.ultimo_registro.mortalidad} bajas` : ""}`}
                acciones={<button type="button" className="btn small secondary" onClick={() => ir(l.lote_id, "/panel")}>Panel</button>}
              >
                {lista.length === 0 ? (
                  <p className="muted bandeja-al-dia"><Icon name="check" size={16} /> Al día: nada pendiente en este lote.</p>
                ) : (
                  <ul className="bandeja-tareas">
                    {lista.map((t) => (
                      <li key={t.texto}>
                        <button type="button" className={t.urgente ? "urgente" : ""} onClick={() => ir(l.lote_id, t.ruta)}>
                          <Icon name={t.icono} size={16} />
                          <span>{t.texto}</span>
                          <Icon name="flecha" size={14} />
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
                {l.tratamientos_sin_iniciar > 0 && (
                  <p className="muted" style={{ margin: "8px 0 0", fontSize: 12.5 }}>{l.tratamientos_sin_iniciar} receta(s) tuya(s) todavía sin iniciar por el personal.</p>
                )}
              </Panel>
            );
          })}
        </div>
      )}
    </>
  );
}
