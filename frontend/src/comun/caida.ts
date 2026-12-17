/*
 * Propiedad: Asociación Civil Castillo de Chancay
 * Ruc: 20601172420
 * Desarrollado por: David Coragua
 * Versión: V1.0
 */
/* Servidor caído: cubre la pantalla con la página del castillo (nucleo/castillo.html) y la quita cuando vuelve. */

const CADA_MS = 5000;
let pagina = "";
let visible = false;
let alVolver = () => {};

/** Se llama al abrir: guarda la página mientras el servidor responde y registra el service worker (HTTPS o localhost). */
export function prepararCaida() {
  fetch("/admin/caida").then((r) => (r.ok ? r.text() : "")).then((t) => {
    pagina = t.replace(/<meta http-equiv="refresh"[^>]*>/, "");   // aquí el reintento lo hace comprobar()
  }).catch(() => {});
  navigator.serviceWorker?.register("/admin/sw.js").catch(() => {});
}

export const cuandoVuelva = (accion: () => void) => { alVolver = accion; };

const responde = () => fetch("/admin/api/yo", { credentials: "same-origin", cache: "no-store" }).then((r) => r.status < 500, () => false);
const esperar = (ms: number) => new Promise((ok) => setTimeout(ok, ms));

export async function avisarCaida() {
  if (visible || !pagina) return;
  visible = true;
  await esperar(1000);   // un corte de un instante, o cambiar de página, no cuenta como caída
  if (await responde()) { visible = false; return; }

  const marco = document.createElement("iframe");
  marco.title = "La plataforma no está disponible";
  marco.setAttribute("sandbox", "allow-same-origin");   // la página no lleva scripts
  marco.style.cssText = "position:fixed;inset:0;width:100%;height:100%;border:0;z-index:99999;background:#0A1A33";
  marco.srcdoc = pagina;
  let activo = true;
  const comprobar = async () => {
    if (!activo || !(await responde()) || !activo) return;
    activo = false;
    visible = false;
    marco.remove();
    document.documentElement.style.overflow = "";
    alVolver();
  };
  marco.onload = () => marco.contentDocument?.querySelector("[data-reintentar]")
    ?.addEventListener("click", (e) => { e.preventDefault(); void comprobar(); });
  document.body.append(marco);
  document.documentElement.style.overflow = "hidden";   // una sola barra de desplazamiento
  while (activo) { await esperar(CADA_MS); await comprobar(); }
}
