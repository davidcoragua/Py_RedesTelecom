/*
 * Propiedad: Asociación Civil Castillo de Chancay
 * Ruc: 20601172420
 * Desarrollado por: David Coragua
 * Versión: V1.0
 */
/* Entrada de la Plataforma de Redes y Telecomunicaciones (plantilla panel/panel.html). */
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { prepararCaida } from "../comun/caida";
import App from "./App";
import "./panel.css";

prepararCaida();
createRoot(document.getElementById("raiz") as HTMLElement).render(<StrictMode><App /></StrictMode>);
