import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { inicio } from "../api";
import { useAuth } from "../auth";
import CampoClave from "../components/CampoClave";

export default function Login() {
  const { entrar } = useAuth();
  const navigate = useNavigate();
  // «Cambiar de usuario» desde el encabezado del sitio: se cerró la sesión anterior y se entra con otra cuenta.
  const cuentaAnterior = (useLocation().state as { cuentaAnterior?: string } | null)?.cuentaAnterior;
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [cargando, setCargando] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setCargando(true);
    try {
      const usuario = await entrar(email, password);
      navigate(usuario.debe_cambiar_clave ? "/cambiar-clave" : inicio(usuario));
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo entrar");
    } finally {
      setCargando(false);
    }
  }

  return (
    <div className="login">
      <section className="login-side">
        <div>
          <Link to="/" className="logo-inicio" aria-label="Ir al inicio de AviSmart" title="Ir al inicio">
            <img className="mark" src="/images/avismart-logo.png" alt="" />
          </Link>
          <h1>Tus galpones, en un solo lugar.</h1>
          <p>
            AviSmart lleva el engorde día a día: peso, mortalidad, alimento y el clima del galpón.
            Si la sanidad se sale de rango, el aviso queda para el veterinario y el productor.
          </p>
        </div>
        <small>Gestión de granjas avícolas de engorde</small>
      </section>
      <section className="login-panel">
        <form className="card login-card" onSubmit={submit}>
          <h2>Entrar</h2>
          <p className="hint">Acceso privado para personal autorizado de la granja avícola.</p>
          {cuentaAnterior && !error && <div className="aviso info">Se cerró la sesión de {cuentaAnterior}. Ingresa con otra cuenta.</div>}
          {error && <div className="error">{error}</div>}
          <label htmlFor="correo">Correo</label>
          <input id="correo" value={email} onChange={(e) => setEmail(e.target.value)} type="email" autoComplete="username" maxLength={160} required />
          <CampoClave id="clave" label="Clave" value={password} onChange={setPassword} autoComplete="current-password" />
          <p className="olvide"><Link to="/olvide-clave">¿Olvidaste tu clave?</Link></p>
          <button className="btn full" disabled={cargando}>
            {cargando ? "Ingresando…" : "Iniciar sesión"}
          </button>
          <p className="hint access-note">Tu cuenta la entrega AviSmart o el productor de tu granja avícola. No hay registro público.</p>
          <p className="hint" style={{ marginTop: 16, marginBottom: 0 }}>
            <Link to="/">Volver a la página de AviSmart</Link>
          </p>
        </form>
      </section>
    </div>
  );
}
