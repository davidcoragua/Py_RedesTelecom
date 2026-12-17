/*
 * Propiedad: Asociación Civil Castillo de Chancay
 * Ruc: 20601172420
 * Desarrollado por: David Coragua
 * Versión: V1.0
 */
/* Conexión con la API (Django REST Framework) y los tipos de sus respuestas. */

import { avisarCaida } from "../comun/caida";

// Token CSRF de Django (ASVS V3.5): la plantilla lo deja en <meta name="csrf-token">; sin él, el servidor rechaza el POST
export const csrf = () => document.querySelector<HTMLMetaElement>('meta[name="csrf-token"]')?.content || "";

/** Lo completa la cuenta: abre «Crea tu contraseña personal» cuando el servidor lo exige. */
export const avisos = { debeCambiarClave: () => {} };

export class SesionVencida extends Error {}

/** GET a la API. Si la sesión venció vuelve al login; si la clave es temporal pide cambiarla. */
export async function api<T>(url: string): Promise<T> {
  const r = await fetch(url, { credentials: "same-origin", headers: { Accept: "application/json" } })
    .catch((e) => { void avisarCaida(); throw e; });
  if (r.status === 503) void avisarCaida();
  if (r.status === 401) { location.replace("/admin/login"); throw new SesionVencida(); }
  if (r.status === 403 && (await r.clone().json().catch(() => ({}))).debeCambiar) {
    avisos.debeCambiarClave();
    throw new SesionVencida();
  }
  if (!r.ok) throw new Error("HTTP " + r.status);
  return r.json() as Promise<T>;
}

export interface Resultado { ok: boolean; error?: string }

/** POST con JSON. Devuelve { ok, error } para mostrar el mensaje del servidor. */
export async function postJson(url: string, cuerpo?: unknown): Promise<Resultado> {
  try {
    const r = await fetch(url, {
      method: "POST", credentials: "same-origin",
      headers: { "X-CSRFToken": csrf(), "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(cuerpo ?? {}),
    });
    if (r.status === 401) { location.replace("/admin/login"); return { ok: false }; }
    const d = await r.json().catch(() => ({}));
    return r.ok && d.ok ? { ok: true } : { ok: false, error: d.error || "No se pudo completar la acción" };
  } catch {
    return { ok: false, error: "Sin conexión con el servidor" };
  }
}

/* ---------------- tipos de las respuestas ---------------- */
export interface Yo { usuario: string; nombre: string; rol: string; area: string; debeCambiar: boolean }

export interface Resumen {
  rango: { previoDesde: string; previoHasta: string };
  kpi: { visitas: number; visitantes: number; nuevos: number; recurrentes: number; promociones: number; extranjeros: number };
  previo: { visitas: number; visitantes: number; nuevos: number; promociones: number };
  serie: { dia: string; visitas: number; nuevos: number }[];
  tipos: { local: number; region: number; pais: number };
  topProcedencias: { nombre: string; tipo: string; visitas: number }[];
  puntosAcceso: { nombre: string; visitas: number }[];
  horas: number[];
  semana: number[];
  recientes: { id: number; nombre: string; apellido: string; procedencia: string; ap: string | null; inicio: string }[];
  sistemas: { nombre: string; visitas: number }[];
  documentos: { DNI: number; CE: number; PAS: number };
}

export interface Antena {
  mac: string; nombre: string | null; zona: string | null; registrada: string | null;
  visitas: number; previo: number; clientes: number; extranjeros: number; nuevos: number; participacion: number;
  horaPico: number | null; diaPico: number | null; ultima: string | null;
  serie: number[]; horas: number[]; semana: number[];
}
export interface Antenas { fechas: string[]; antenas: Antena[] }

export interface Cliente {
  id: number; nombre: string; apellido: string; tipo_documento: string; numero_documento: string;
  correo: string; celular: string; procedencia: string | null; procedencia_tipo: string;
  visitas: number; ultima: string; acepta_promociones: number | boolean;
}
export interface ListaClientes { clientes: Cliente[]; total: number; pagina: number; porPagina: number }

export interface FichaCliente {
  cliente: { nombre: string; apellido: string; creado_en: string; total_visitas: number; acepta_promociones: number | boolean;
    tipo_documento: string; numero_documento: string; celular: string; correo: string };
  visitas: { inicio: string; estado: string; procedencia: string; ap: string | null; ap_mac: string | null; sistema: string; minutos_otorgados: number }[];
  dispositivos: { mac: string; ultima_conexion: string }[];
  consentimientos: { tipo: string; aceptado: number | boolean; version_terminos: string; fecha: string }[];
}

export interface Colaborador {
  id: number; usuario: string; nombre: string; rol: string; activo: number | boolean; totp: number | boolean;
  debe_cambiar: number | boolean; creado_en: string; ultimo_acceso: string | null;
}
export interface ListaUsuarios { usuarios: Colaborador[]; areas: Record<string, string>; yo: number }
export interface Evento { fecha: string; usuario: string | null; accion: string; detalle: string | null; ip: string | null }
