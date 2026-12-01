import { useEffect, useState } from "react";
import { api, descargar, num } from "../api";
import { Ayuda, Icon, Panel } from "./ui";

type Uso = {
  dias_crianza: number; cursos: number; dias_tratamiento: number; ti100: number;
  por_categoria: Record<string, number>; categorias: Record<string, string>; grupos: string[];
  tratamientos: { id: number; medicamento: string; grupo: string; ameg: string }[];
};

/** Resumen del uso de antibióticos del lote y descarga del informe sanitario. `version` cambia cuando cambian los tratamientos. */
export default function UsoAntibioticos({ loteId, version }: { loteId: number; version: string }) {
  const [uso, setUso] = useState<Uso | null>(null);
  const [descargando, setDescargando] = useState(false);

  useEffect(() => {
    api<Uso>(`/lotes/${loteId}/antimicrobianos`).then(setUso).catch(() => setUso(null));
  }, [loteId, version]);

  async function informe() {
    setDescargando(true);
    try {
      await descargar(`/lotes/${loteId}/informe-sanitario.pdf`, `informe_sanitario_lote${loteId}.pdf`);
    } finally {
      setDescargando(false);
    }
  }

  if (!uso) return null;
  const criticos = (uso.por_categoria.A ?? 0) + (uso.por_categoria.B ?? 0);
  return (
    <Panel
      className="panel-separado"
      titulo={
        <>
          Uso de antibióticos
          <Ayuda titulo="Cómo se mide">
            La <b>incidencia de tratamiento (TI100)</b> es el porcentaje del tiempo de crianza en que un ave del lote estuvo bajo antibiótico:
            aves tratadas × días de tratamiento, sobre aves alojadas × días de vida. Cada antibiótico lleva su <b>categoría AMEG</b> de la Agencia
            Europea de Medicamentos: <b>B · restringir</b> son los de importancia crítica para la salud humana (como la enrofloxacina) y deben usarse
            solo con diagnóstico. Los anticoccidiales y las vitaminas no cuentan.
          </Ayuda>
        </>
      }
      descripcion={uso.cursos ? `${uso.grupos.join(", ")} · en ${uso.dias_crianza} días de crianza` : "Este lote no ha recibido antibióticos."}
      acciones={
        <button className="btn small secondary" type="button" onClick={informe} disabled={descargando}>
          <Icon name="descarga" size={15} /> {descargando ? "Preparando…" : "Informe sanitario (PDF)"}
        </button>
      }
    >
      <div className="prediccion">
        <div>
          <span>Incidencia (TI100)</span>
          <strong>{num(uso.ti100, 2)} %</strong>
          <small>del tiempo de crianza bajo antibiótico</small>
        </div>
        <div>
          <span>Tratamientos con antibiótico</span>
          <strong>{uso.cursos}</strong>
          <small>{uso.dias_tratamiento} días en total</small>
        </div>
        <div className={criticos ? "bajo" : "bien"}>
          <span>De uso restringido (AMEG A o B)</span>
          <strong>{criticos}</strong>
          <small>{Object.entries(uso.por_categoria).filter(([, n]) => n).map(([c, n]) => `${c} · ${uso.categorias[c].toLowerCase()}: ${n}`).join(" · ") || "ninguno"}</small>
        </div>
      </div>
    </Panel>
  );
}
