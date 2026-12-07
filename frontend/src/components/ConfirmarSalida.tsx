import { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { ROL, type Rol, type Usuario } from "../api";
import { pendientes } from "../offline";
import { Icon, type Icono } from "../sitio/comun";
import "./confirmar-salida.css";

/**
 * Avatar de la cuenta y confirmación antes de salir de ella. Se usan en el encabezado del sitio público
 * (sitio/SitioPublico.tsx) y en la barra lateral del sistema (components/Layout.tsx).
 */

const ROL_ICONO: Record<Rol, Icono> = { PRODUCTOR: "chart", OPERARIO: "clipboard", VETERINARIO: "health", PLATAFORMA: "shield" };

/** Nombre del rol tal como se muestra (la cuenta de plataforma trabajando dentro de un cliente es «Soporte AviSmart»). */
export function textoRol(usuario: Usuario) {
  return usuario.soporte ? "Soporte AviSmart" : ROL[usuario.rol];
}

function iniciales(nombre: string) {
  return nombre.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]?.toUpperCase()).join("") || "?";
}

/** Iniciales con el color del rol y su icono en la esquina (productor, operario, veterinario o plataforma). */
export function AvatarRol({ usuario, grande }: { usuario: Usuario; grande?: boolean }) {
  return (
    <span className={`pf-avatar rol-${usuario.rol.toLowerCase()}${grande ? " grande" : ""}`} aria-hidden="true">
      {iniciales(usuario.nombre)}
      <i className="pf-avatar-rol"><Icon name={ROL_ICONO[usuario.rol]} /></i>
    </span>
  );
}

export type Salida = "cambiar" | "cerrar";

/**
 * Pregunta antes de salir de la cuenta («Cambiar de usuario» o «Cerrar sesión»): nada se cierra hasta aceptar.
 * Usa <dialog> modal: bloquea la pantalla de atrás; Escape o un clic fuera equivalen a «Cancelar».
 * `destino` dice adónde queda la persona al cerrar sesión: en la misma página (sitio público) o en el login (sistema).
 */
export default function ConfirmarSalida({ salida, cuenta, destino = "pagina", onCancelar, onAceptar }: {
  salida: Salida;
  cuenta: Usuario;
  destino?: "pagina" | "login";
  onCancelar: () => void;
  onAceptar: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialogo = ref.current;
    if (dialogo && !dialogo.open) dialogo.showModal();
  }, []);
  // Primero se cierra la ventana (deja de bloquear la página) y después se avisa: así el foco puede volver al botón.
  const cerrarY = (accion: () => void) => () => {
    ref.current?.close();
    accion();
  };
  const cancelar = cerrarY(onCancelar);
  const cambiar = salida === "cambiar";
  // Registros guardados sin señal que aún no se enviaron: si sale, no se envían hasta que vuelva a entrar.
  const sinEnviar = pendientes(cuenta.id).length;
  const despues = cambiar
    ? ". Luego podrás ingresar con otra cuenta."
    : destino === "login"
      ? " y volverás a la pantalla de inicio de sesión."
      : " y seguirás en esta página como visitante.";

  // Se dibuja en <body>: así no hereda colores ni letras de la barra lateral o del encabezado donde está el botón.
  return createPortal(
    <dialog
      ref={ref}
      className="pf-dialogo"
      aria-labelledby="pf-dialogo-titulo"
      aria-describedby="pf-dialogo-texto"
      onCancel={(e) => {
        e.preventDefault();
        cancelar();
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) cancelar();
      }}
    >
      <div className="pf-dialogo-cuerpo">
        <span className={`pf-dialogo-icono ${salida}`}><Icon name={cambiar ? "swap" : "logout"} /></span>
        <h2 id="pf-dialogo-titulo">{cambiar ? "¿Cambiar de usuario?" : "¿Cerrar sesión?"}</h2>
        <div className="pf-dialogo-cuenta">
          <AvatarRol usuario={cuenta} />
          <div><strong>{cuenta.nombre}</strong><small>{textoRol(cuenta)} · {cuenta.email}</small></div>
        </div>
        <p id="pf-dialogo-texto">Saldrás de la cuenta de <b>{cuenta.nombre}</b>{despues}</p>
        {sinEnviar > 0 && (
          <p className="pf-dialogo-aviso">
            Hay {sinEnviar} registro(s) guardados en este equipo que aún no se enviaron. No se enviarán hasta que vuelvas a entrar con esta cuenta en este equipo.
          </p>
        )}
        <div className="pf-dialogo-acciones">
          <button type="button" className="cancelar" autoFocus onClick={cancelar}>Cancelar</button>
          <button type="button" className={`aceptar ${salida}`} onClick={cerrarY(onAceptar)}>
            {cambiar ? "Sí, cambiar de usuario" : "Sí, cerrar sesión"}
          </button>
        </div>
      </div>
    </dialog>,
    document.body,
  );
}
