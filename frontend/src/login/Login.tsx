/*
 * Propiedad: Asociación Civil Castillo de Chancay
 * Ruc: 20601172420
 * Desarrollado por: David Coragua
 * Versión: V1.0
 *
 * Ingreso nivel 3 a la Plataforma de Redes y Telecomunicaciones (copia del login del ERP):
 *   1. Código de empleado + contraseña → el servidor entrega un desafío de 5 minutos.
 *   2. Código de 6 dígitos de la app de autenticación (la primera vez, escaneando el QR).
 */
import { useEffect, useRef, useState, type FormEvent } from "react";
import { avisarCaida } from "../comun/caida";

type Paso =
  | { paso: "clave" }
  | { paso: "totp"; desafio: string }
  | { paso: "configurar"; desafio: string; secreto: string; qr: string };

const csrf = () => document.querySelector<HTMLMetaElement>('meta[name="csrf-token"]')?.content || "";
const LOGO = (document.getElementById("raiz") as HTMLElement).dataset.logo || "";

async function enviar(url: string, cuerpo: object): Promise<{ r: Response; d: Record<string, unknown> }> {
  const r = await fetch(url, {
    method: "POST", credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-CSRFToken": csrf(), Accept: "application/json" },
    body: JSON.stringify(cuerpo),
  });
  if (r.status === 503) void avisarCaida();
  const d = await r.json().catch(() => ({}));
  return { r, d };
}

// Saludo según la hora de Lima
function saludo() {
  const hora = Number(new Intl.DateTimeFormat("es-PE", { hour: "numeric", hourCycle: "h23", timeZone: "America/Lima" }).format(new Date()));
  return hora < 12 ? "buenos días" : hora < 19 ? "buenas tardes" : "buenas noches";
}

const enGrupos = (s: string) => s.replace(/(.{4})/g, "$1 ").trim();

export default function Login() {
  const [paso, setPaso] = useState<Paso>({ paso: "clave" });
  const [usuario, setUsuario] = useState("");
  const [clave, setClave] = useState("");
  const [codigo, setCodigo] = useState("");
  const [verClave, setVerClave] = useState(false);
  const [ayuda, setAyuda] = useState(false);
  const [error, setError] = useState("");
  const [enviando, setEnviando] = useState(false);
  const campoClave = useRef<HTMLInputElement>(null);
  const campoCodigo = useRef<HTMLInputElement>(null);

  useEffect(() => { if (paso.paso !== "clave") campoCodigo.current?.focus(); }, [paso]);

  const entrar = async (e: FormEvent) => {
    e.preventDefault();
    const cod = usuario.trim();
    if (!cod || !clave) return setError("Ingresa tu código de colaborador y tu contraseña.");
    setEnviando(true);
    try {
      const { r, d } = await enviar("/admin/api/login", { usuario: cod, clave });
      if (r.ok && d.ok) {
        if (d.paso === "listo") { location.replace("/admin/"); return; }   // TOTP en pausa (solo en desarrollo)
        setClave("");
        setCodigo("");
        setPaso(d.paso === "configurar"
          ? { paso: "configurar", desafio: String(d.desafio), secreto: String(d.secreto), qr: String(d.qr) }
          : { paso: "totp", desafio: String(d.desafio) });
      } else {
        setError(String(d.error || "No se pudo iniciar sesión.").replace("Usuario o contraseña", "Código de empleado o contraseña"));
        campoClave.current?.select();
      }
    } catch {
      void avisarCaida();
      setError("No hay conexión con el servidor.");
    }
    setEnviando(false);
  };

  const verificar = async (e: FormEvent) => {
    e.preventDefault();
    if (paso.paso === "clave") return;
    if (!/^\d{6}$/.test(codigo)) return setError("Ingresa los 6 dígitos que muestra tu app de autenticación.");
    setEnviando(true);
    try {
      const { r, d } = await enviar("/admin/api/login-totp", { desafio: paso.desafio, codigo });
      if (r.ok && d.ok) { location.replace("/admin/"); return; }
      setError(String(d.error || "No se pudo verificar el código."));
      setCodigo("");
      // El ingreso venció: hay que volver a escribir la contraseña
      if (String(d.error || "").includes("venció")) setPaso({ paso: "clave" });
      else campoCodigo.current?.focus();
    } catch {
      void avisarCaida();
      setError("No hay conexión con el servidor.");
    }
    setEnviando(false);
  };

  const volver = () => { setPaso({ paso: "clave" }); setCodigo(""); setError(""); };
  const boton = (texto: string) => (
    <button className="acceso__btn" id="entrar" type="submit" disabled={enviando}>
      {enviando && <span className="spinner" aria-hidden="true"></span>}<span id="entrarTxt">{enviando ? "Verificando…" : texto}</span>
    </button>
  );
  const cajaError = <div className="acceso__error" id="error" role="alert" hidden={!error}>{error}</div>;

  return (
    <div className="acceso">
      {/* Lado izquierdo: foto del castillo que se funde con el fondo */}
      <div className="acceso__foto" aria-hidden="true">
        <img className="acceso__logo" src={LOGO} alt="El Castillo de Chancay" width="100" height="69" />
        <div className="acceso__lema">
          <p>Toda tu operación,<br />en un solo lugar.</p>
          <div className="acceso__barras"><i></i><i></i><i></i><i></i><i></i><i></i></div>
        </div>
      </div>

      {/* Lado derecho: formulario */}
      <main className="acceso__panel">
        {paso.paso === "clave" ? (
          <form className="acceso__form" id="form" noValidate onSubmit={entrar} onInput={() => setError("")}>
            <h1 id="saludo">Hola, {saludo()},<br />bienvenidos</h1>
            <p className="acceso__sub">Ingresa con tu código de colaborador para continuar.</p>
            {cajaError}
            <label className="acceso__campo">
              <span>Código de colaborador</span>
              {/* El código de colaborador se muestra en mayúsculas (CH0347) */}
              <input id="usuario" name="usuario" autoComplete="username" autoCapitalize="characters" spellCheck={false}
                placeholder="Ej. CH0347" maxLength={60} required autoFocus value={usuario}
                onChange={(e) => {
                  const p = e.target.selectionStart;
                  setUsuario(e.target.value.toUpperCase());
                  requestAnimationFrame(() => { if (p != null) e.target.setSelectionRange(p, p); });
                }} />
            </label>
            <label className="acceso__campo">
              <span>Contraseña</span>
              <div className="acceso__clave">
                <input id="clave" name="clave" type={verClave ? "text" : "password"} autoComplete="current-password" required
                  ref={campoClave} value={clave} onChange={(e) => setClave(e.target.value)} />
                <button type="button" id="ver" aria-label={verClave ? "Ocultar contraseña" : "Mostrar contraseña"} aria-pressed={verClave}
                  onClick={() => { setVerClave(!verClave); campoClave.current?.focus(); }}>
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z" /><circle cx="12" cy="12" r="3" /></svg>
                </button>
              </div>
            </label>
            {boton("Ingresar")}
            <p className="acceso__ayuda">¿Olvidaste tu contraseña? <button type="button" id="verAyuda" aria-expanded={ayuda} aria-controls="ayuda" onClick={() => setAyuda(!ayuda)}>Ver ayuda</button></p>
            <div className="acceso__ayuda-caja" id="ayuda" hidden={!ayuda}>
              Comunícate con el área de <b>Sistemas</b> del castillo. Ellos restablecen tu contraseña de forma segura;
              por seguridad nadie más puede verla ni recuperarla.
            </div>
          </form>
        ) : (
          <form className="acceso__form" id="formCodigo" noValidate onSubmit={verificar} onInput={() => setError("")}>
            <h1>Verificación en dos pasos</h1>
            {paso.paso === "configurar" ? <>
              <p className="acceso__sub">Es tu primer ingreso con verificación en dos pasos. Configúrala una sola vez en tu celular.</p>
              <div className="acceso__qr">
                <img src={paso.qr} alt="Código QR para tu app de autenticación" width="168" height="168" />
                <ol className="acceso__pasos">
                  <li>Escanea este código con Google Authenticator o Microsoft Authenticator (o una app similar).</li>
                  <li>Escribe abajo el código de 6 dígitos que aparece en la app.</li>
                </ol>
                <div className="acceso__secreto"><small>¿No puedes escanearlo? Escribe esta clave en la app:</small>{enGrupos(paso.secreto)}</div>
              </div>
            </> : (
              <p className="acceso__sub">Ingresa el código de 6 dígitos de tu app de autenticación.</p>
            )}
            {cajaError}
            <label className="acceso__campo">
              <span>Código de verificación</span>
              <input id="codigo" name="codigo" className="acceso__codigo" inputMode="numeric" autoComplete="one-time-code" pattern="\d{6}"
                maxLength={6} required placeholder="000000" ref={campoCodigo} value={codigo}
                onChange={(e) => setCodigo(e.target.value.replace(/\D/g, "").slice(0, 6))} />
            </label>
            {boton("Verificar e ingresar")}
            <button type="button" className="acceso__volver" onClick={volver}>← Volver</button>
          </form>
        )}

        <footer className="acceso__pie">
          <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2l8 3v6.5c0 5.2-3.5 9.2-8 10.5-4.5-1.3-8-5.3-8-10.5V5z" opacity=".85" /><path d="M12 4.2v15.6c3.3-1.2 6-4.4 6-8.3V6.4z" fill="#f1f4f9" opacity=".35" /></svg>
          Acceso restringido · Actividad auditada · © <span id="anio">{new Date().getFullYear()}</span> El Castillo de Chancay
        </footer>
      </main>
    </div>
  );
}
