/*
 * Propiedad: Asociación Civil Castillo de Chancay
 * Ruc: 20601172420
 * Desarrollado por: David Coragua
 * Versión: V1.0
 */
/* Módulos del menú lateral y sus submódulos, igual que en los demás sistemas del castillo. */

export type Vista = "resumen" | "antenas" | "clientes" | "usuarios";

export interface FiltroClientes { tipo?: string; promos?: string; orden?: string }
export interface Submodulo { id: string; t: string; ico: string; solo?: string; filtro?: FiltroClientes; sinContador?: boolean }

export const MODULOS: Record<Vista, { titulo: string; lema: string; color: string; icono: string; solo?: string }> = {
  resumen: { titulo: "Inicio", lema: "Cómo crece la comunidad conectada del castillo", color: "#0FA69D", icono: "inicio" },
  antenas: { titulo: "Antenas WiFi", lema: "Dónde se conectan más los visitantes del castillo", color: "#0FA69D", icono: "antena" },
  clientes: { titulo: "Clientes", lema: "Todas las personas que se sumaron a la red por el portal", color: "#3C93FA", icono: "personas" },
  usuarios: { titulo: "Usuarios y auditoría", lema: "Quién puede ingresar al panel y qué hizo", color: "#73CC80", icono: "usuariosMod", solo: "soporte" },
};
export const ORDEN_MODULOS: Vista[] = ["resumen", "antenas", "clientes", "usuarios"];

// Grupos de submódulos de cada módulo. «solo»: única área que lo ve · «filtro»: filtros de la lista de clientes
const SUBMODULOS: Record<Vista, [string, Submodulo[]][]> = {
  resumen: [
    ["", [{ id: "general", t: "Dashboard General", ico: "cuadros" }]],
  ],
  antenas: [
    ["Monitoreo", [
      { id: "rendimiento", t: "Rendimiento", ico: "grafico" },
      { id: "calor", t: "Mapa de calor", ico: "cuadros" }]],
    ["Configuración", [
      { id: "gestion", t: "Administrar antenas", ico: "ajustes", solo: "soporte" }]],
  ],
  clientes: [
    ["Directorio", [
      { id: "todos", t: "Todos los clientes", ico: "personas", filtro: {} },
      { id: "frecuentes", t: "Más frecuentes", ico: "estrella", filtro: { orden: "visitas" }, sinContador: true },
      { id: "promociones", t: "Con promociones", ico: "megafono", filtro: { promos: "1" } }]],
    ["Procedencia", [
      { id: "local", t: "Locales", ico: "casa", filtro: { tipo: "local" } },
      { id: "region", t: "Otras regiones", ico: "mapa", filtro: { tipo: "region" } },
      { id: "pais", t: "Extranjeros", ico: "avion", filtro: { tipo: "pais" } }]],
  ],
  usuarios: [
    ["Accesos", [{ id: "colaboradores", t: "Colaboradores", ico: "usuario" }]],
    ["Seguridad", [{ id: "actividad", t: "Registro de actividad", ico: "escudo" }]],
  ],
};

export const puedeVer = (modulo: string, rol?: string): modulo is Vista =>
  modulo in MODULOS && (!MODULOS[modulo as Vista].solo || MODULOS[modulo as Vista].solo === rol);

/** Grupos visibles para la persona que ingresó: [[nombre del grupo, [submódulos]], …] */
export const gruposDe = (modulo: Vista, rol?: string): [string, Submodulo[]][] => (SUBMODULOS[modulo] || [])
  .map(([grupo, items]): [string, Submodulo[]] => [grupo, items.filter((i) => !i.solo || i.solo === rol)])
  .filter(([, items]) => items.length);

/** Submódulos visibles de un módulo, en orden. */
export const submodulosDe = (modulo: Vista, rol?: string) => gruposDe(modulo, rol).flatMap(([, items]) => items);
