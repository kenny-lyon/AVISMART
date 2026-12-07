import { useState } from "react";
import { descargar, fecha, hoyLocal, type Lote } from "../api";
import { useAuth } from "../auth";
import { Drawer, Icon, mensajeError, useToast } from "./ui";

const TODO = "/organizacion/exportar.xlsx";

/** Productor y veterinario exportan; el resultado económico solo va en lo que baja el productor. */
export function usePuedeExportar() {
  const { usuario } = useAuth();
  return usuario?.rol === "PRODUCTOR" || usuario?.rol === "VETERINARIO";
}

function useBajar() {
  const avisar = useToast();
  const [bajando, setBajando] = useState("");
  async function bajar(ruta: string, nombre: string) {
    setBajando(ruta);
    try {
      await descargar(ruta, nombre);
    } catch (err) {
      avisar(mensajeError(err, "No se pudo descargar el archivo"), "riesgo");
    } finally {
      setBajando("");
    }
  }
  return { bajando, bajar };
}

/** Botón «Exportar todo»: un Excel con todos los lotes de la organización. */
export function ExportarTodo() {
  const { bajando, bajar } = useBajar();
  if (!usePuedeExportar()) return null;
  return (
    <button className="btn secondary" type="button" disabled={bajando !== ""} onClick={() => bajar(TODO, `avismart-datos-${hoyLocal()}.xlsx`)}>
      <Icon name="descarga" /> {bajando ? "Preparando…" : "Exportar todo"}
    </button>
  );
}

type LoteDescarga = Pick<Lote, "id" | "estado" | "galpon" | "linea" | "fecha_ingreso" | "dia_vida">;

/** Lo que se puede descargar de un lote, abierto o cerrado. */
function descargasDe(lote: LoteDescarga, productor: boolean) {
  const cerrado = lote.estado === "CERRADO";
  const lista = [];
  if (productor) {
    lista.push(
      {
        ruta: `/lotes/${lote.id}/reporte.pdf`, nombre: `avismart-lote-${lote.id}.pdf`,
        titulo: cerrado ? "Reporte de cierre (PDF)" : "Reporte al día (PDF)",
        texto: cerrado
          ? "Indicadores, venta, resultado económico, registros y sanidad."
          : "Indicadores de hoy, mortalidad por edad, bajas por causa, registros y sanidad. Sin la parte de venta: el lote sigue en el galpón.",
      },
      {
        ruta: `/lotes/${lote.id}/reporte.xlsx`, nombre: `avismart-lote-${lote.id}.xlsx`,
        titulo: cerrado ? "Reporte de cierre (Excel)" : "Reporte al día (Excel)",
        texto: "Los mismos datos en hojas: resumen, estándar de la línea, mortalidad, bajas por causa, recepción, registros, sanidad y alertas.",
      },
    );
  }
  lista.push(
    {
      ruta: `/lotes/${lote.id}/registros.csv`, nombre: `avismart-registros-lote-${lote.id}.csv`, titulo: "Registros diarios (CSV)",
      texto: "Un día por fila: mortalidad, alimento, agua, peso, uniformidad y luz. Se abre en Excel o en cualquier hoja de cálculo.",
    },
    {
      ruta: `/lotes/${lote.id}/informe-sanitario.pdf`, nombre: `informe-sanitario-lote-${lote.id}.pdf`, titulo: "Informe sanitario (PDF)",
      texto: "Vacunas, tratamientos con su carencia, antibióticos, causas de muerte y visitas.",
    },
    {
      ruta: `/lotes/${lote.id}/senasa.pdf`, nombre: `registro-sanitario-senasa-lote-${lote.id}.pdf`, titulo: "Registro sanitario para SENASA (PDF)",
      texto: "Para presentar a SENASA: registro de la granja, origen de los pollitos, vacío sanitario, mortalidad y descarte por día, alimento, agua y ambiente, vacunas, tratamientos con el registro del producto, laboratorio, visitas y avisos. Con espacio para las firmas.",
    },
    {
      ruta: `/lotes/${lote.id}/senasa.xlsx`, nombre: `registro-sanitario-senasa-lote-${lote.id}.xlsx`, titulo: "Registro sanitario para SENASA (Excel)",
      texto: "Los mismos datos, una hoja por bloque.",
    },
  );
  return lista;
}

/** Panel lateral con las descargas de un lote. */
export function DescargasLote({ lote, onCerrar }: { lote: LoteDescarga | null; onCerrar: () => void }) {
  const { usuario } = useAuth();
  const { bajando, bajar } = useBajar();
  return (
    <Drawer
      abierto={lote !== null}
      titulo="Descargar datos del lote"
      descripcion={lote && `${lote.galpon} · ${lote.linea} · ingreso ${fecha(lote.fecha_ingreso)}${lote.estado === "ACTIVO" ? ` · día ${lote.dia_vida}` : " · cerrado"}`}
      onCerrar={onCerrar}
    >
      {lote && (
        <div className="descargas">
          {descargasDe(lote, usuario?.rol === "PRODUCTOR").map((d) => (
            <button key={d.ruta} className="descarga" type="button" disabled={bajando !== ""} onClick={() => bajar(d.ruta, d.nombre)}>
              <Icon name="descarga" />
              <span>
                <strong>{bajando === d.ruta ? "Preparando…" : d.titulo}</strong>
                <small>{d.texto}</small>
              </span>
            </button>
          ))}
          <p className="muted">
            Para tener todos los lotes en un solo archivo (registros, bajas por causa, sanidad y laboratorio), usa{" "}
            <strong>Exportar todo</strong>.
          </p>
        </div>
      )}
    </Drawer>
  );
}
