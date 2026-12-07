import { useState } from "react";
import { num, type CostosLote } from "../api";
import { Ayuda } from "./ui";

/** Costo acumulado, costo por kilo vivo de hoy, proyección a la saca y margen estimado con un precio que se puede cambiar. */
export default function CostosResumen({ costos: c }: { costos: CostosLote }) {
  const [precio, setPrecio] = useState(c.precio_referencia != null ? String(c.precio_referencia) : "");
  const p = c.proyeccion;
  const precioNum = Number(precio);
  const margen = p && precio !== "" && precioNum > 0 ? p.kg_saca * precioNum - p.costo_total : null;

  return (
    <div className="prediccion">
      <div>
        <span>Costo acumulado</span>
        <strong>S/ {num(c.total, 2)}</strong>
        <small>pollitos, alimento consumido y gastos anotados</small>
      </div>
      <div>
        <span>
          Costo por kilo vivo hoy
          <Ayuda titulo="Costo por kilo vivo">
            Todo lo gastado hasta hoy dividido entre los kilos de pollo que hay en el galpón: aves vivas ({num(c.aves_vivas)}) por el peso del
            último pesaje ({num(c.peso_actual_g)} g) = <b>{num(c.kg_vivos)} kg</b>. Baja a medida que los pollos crecen.
          </Ayuda>
        </span>
        <strong>{c.costo_kg_vivo != null ? `S/ ${num(c.costo_kg_vivo, 2)}` : "—"}</strong>
        <small>{c.costo_kg_vivo != null ? `${num(c.kg_vivos)} kg vivos en el galpón` : c.motivo}</small>
      </div>
      {p && (
        <div>
          <span>
            A la saca (día {p.edad_saca})
            <Ayuda titulo="Proyección a la saca">
              Con el peso y las aves que estima la predicción ({num(p.kg_saca)} kg), falta comprar unos <b>{num(p.alimento_extra_kg)} kg</b> de
              alimento (conversión {num(p.fcr_usado, 2)}) al precio que viene pagando el lote. No incluye gastos que todavía no anotas, como el
              sueldo de los días que faltan.
            </Ayuda>
          </span>
          <strong>{p.costo_kg != null ? `S/ ${num(p.costo_kg, 2)} / kg` : "—"}</strong>
          <small>costo total estimado S/ {num(p.costo_total, 2)} · faltan {p.dias_restantes} días</small>
        </div>
      )}
      {p && (
        <div className={margen == null ? "" : margen < 0 ? "bajo" : "bien"}>
          <span>Margen estimado</span>
          <strong>{margen != null ? `S/ ${num(margen, 2)}` : "—"}</strong>
          <label className="costos-precio">
            <span>vendiendo a S/</span>
            <input type="number" min="0" max="100" step="0.05" inputMode="decimal" value={precio} onChange={(e) => setPrecio(e.target.value)} aria-label="Precio de venta por kilo" />
            <span>el kg</span>
          </label>
        </div>
      )}
    </div>
  );
}
