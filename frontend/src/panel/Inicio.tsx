/*
 * Propiedad: Asociación Civil Castillo de Chancay
 * Ruc: 20601172420
 * Desarrollado por: David Coragua
 * Versión: V1.0
 */
/* Módulo «Inicio» → «Dashboard General»: indicadores y gráficos del periodo. */
import { useState, type ReactNode } from "react";
import { api, type Antenas, type Resumen } from "./api";
import { BotonesCalor, Delta, MapaCalor } from "./comunes";
import { conPeriodo, usePanel, useCargando, useDibujo, useRecarga } from "./contexto";
import {
  COLORES, DIAS, DIAS_LARGO, LUNES_A_DOMINGO, TIPO_TXT, diaConFecha, fCorta, fmt, hace, iniciales, porcentaje, rangoHora,
} from "./formato";
import { PALETA, area, barras, barrasH, dona, puntosSpark } from "./graficos";

const [G1, G2, G3, G4, , , G7] = PALETA;

export default function Inicio({ oculto }: { oculto: boolean }) {
  const p = usePanel();
  const [d, setD] = useState<Resumen | null>(null);
  const [antenas, setAntenas] = useState<Antenas | null>(null);
  const [cargando, cargarEn] = useCargando();

  useRecarga("resumen", () => {
    // El mapa de calor usa los datos por antena; se piden en paralelo con el resumen
    api<Antenas>(conPeriodo("/admin/api/antenas", p)).then(setAntenas).catch(() => {});
    cargarEn(api<Resumen>(conPeriodo("/admin/api/dashboard", p)), "No se pudieron cargar los datos").then((r) => { if (r) setD(r); });
  });

  const gSerie = useDibujo((c) => d && area(c, d.serie.map((s) => ({
    etiqueta: fCorta(s.dia), titulo: diaConFecha(s.dia), valores: { visitas: s.visitas, nuevos: s.nuevos },
  })), [
    { clave: "visitas", nombre: "Visitas", color: COLORES.principal },
    { clave: "nuevos", nombre: "Clientes nuevos", color: G3, relleno: 0.1, grosor: 2 },
  ], 215), [d]);
  const gTipos = useDibujo((c) => d && dona(c, [
    { nombre: "Local", valor: d.tipos.local, color: COLORES.local },
    { nombre: "Otras regiones", valor: d.tipos.region, color: COLORES.region },
    { nombre: "Extranjeros", valor: d.tipos.pais, color: COLORES.pais },
  ], { centro: "clientes" }), [d]);
  const gTop = useDibujo((c) => d && barrasH(c, d.topProcedencias.map((t) => ({
    nombre: t.nombre, detalle: TIPO_TXT[t.tipo], valor: t.visitas, color: COLORES[t.tipo as keyof typeof COLORES],
  }))), [d]);
  const gAps = useDibujo((c) => d && barrasH(c, d.puntosAcceso.map((a) => ({ nombre: a.nombre, valor: a.visitas, color: COLORES.principal }))), [d]);
  const gHoras = useDibujo((c) => d && barras(c, d.horas.map((v, h) => ({ etiqueta: `${h}h`, titulo: rangoHora(h), valor: v })),
    { color: G2, pico: G1, alto: 165 }), [d]);
  const gSemana = useDibujo((c) => d && barras(c, LUNES_A_DOMINGO.map((i) => ({ etiqueta: DIAS[i], titulo: DIAS_LARGO[i], valor: d.semana[i] })),
    { color: G3, pico: G7, alto: 165 }), [d]);
  const gSistemas = useDibujo((c) => d && dona(c, d.sistemas.map((s, i) => ({ nombre: s.nombre, valor: s.visitas, color: PALETA[i % PALETA.length] })),
    { centro: "conexiones" }), [d]);
  const gFidel = useDibujo((c) => d && dona(c, [
    { nombre: "Nuevos", valor: d.kpi.nuevos, color: G1 },
    { nombre: "Regresaron", valor: d.kpi.recurrentes, color: G2 },
  ], { centro: "clientes" }), [d]);
  const gDocs = useDibujo((c) => d && dona(c, [
    { nombre: "DNI", valor: d.documentos.DNI, color: G1 },
    { nombre: "Carné ext.", valor: d.documentos.CE, color: G2 },
    { nombre: "Pasaporte", valor: d.documentos.PAS, color: G3 },
  ], { centro: "clientes" }), [d]);

  return (
    <section id="vista-resumen" data-vista-panel="resumen" hidden={oculto} className={cargando ? "cargando" : undefined}>
      <div className="kpis" id="kpis">{d && <Indicadores d={d} />}</div>

      <div className="rej">
        <section className="bloque s8">
          <header className="bloque__cab"><h2>Visitas y clientes por día</h2><small>Hora de Lima</small>
            <div className="der ley"><span><i className="ley-visitas"></i>Visitas</span><span><i className="ley-nuevos"></i>Clientes nuevos</span></div></header>
          <div className="bloque__cuerpo"><div className="grafico" id="g-serie" ref={gSerie}></div></div>
        </section>
        <section className="bloque s4">
          <header className="bloque__cab"><h2>¿De dónde nos visitan?</h2><small>Local = Chancay, Huaral, Huacho y Lima</small></header>
          <div className="bloque__cuerpo"><div id="g-tipos" ref={gTipos}></div></div>
        </section>

        <section className="bloque s7">
          <header className="bloque__cab"><h2>Top 10 procedencias</h2><small>Ciudades, regiones y países</small></header>
          <div className="bloque__cuerpo"><div className="dos-col" id="g-top" ref={gTop}></div></div>
        </section>
        <section className="bloque s5">
          <header className="bloque__cab"><h2>Antenas WiFi</h2><small>Dónde se conectan más</small>
            <div className="der"><a className="btn btn--s" href="#antenas">Detalle</a></div></header>
          <div className="bloque__cuerpo"><div id="g-aps" ref={gAps}></div></div>
        </section>

        <section className="bloque s4">
          <header className="bloque__cab"><h2>Horas de mayor afluencia</h2><small>Conexiones por hora</small></header>
          <div className="bloque__cuerpo"><div className="grafico" id="g-horas" ref={gHoras}></div></div>
        </section>
        <section className="bloque s4">
          <header className="bloque__cab"><h2>Días de la semana</h2><small>Conexiones por día</small></header>
          <div className="bloque__cuerpo"><div className="grafico" id="g-semana" ref={gSemana}></div></div>
        </section>
        <section className="bloque s4">
          <header className="bloque__cab"><h2>Actividad reciente</h2><small>Últimas conexiones</small>
            <div className="der"><a className="btn btn--s" href="#clientes">Ver todos</a></div></header>
          <div className="feed" id="feed">
            {d && (d.recientes.length ? d.recientes.map((r, i) => (
              <a key={`${r.id}-${i}`} href={`#resumen/${r.id}`}>
                <span className="avatar">{iniciales(r.nombre, r.apellido)}</span>
                <span><b>{r.nombre} {r.apellido}</b><small>{r.procedencia}{r.ap ? " · " + r.ap : ""}</small></span>
                <small>{hace(r.inicio)}</small>
              </a>
            )) : <div className="vacio">Aún no hay conexiones</div>)}
          </div>
        </section>

        <section className="bloque s4">
          <header className="bloque__cab"><h2>Dispositivos</h2><small>Sistema operativo</small></header>
          <div className="bloque__cuerpo"><div id="g-sistemas" ref={gSistemas}></div></div>
        </section>
        <section className="bloque s4">
          <header className="bloque__cab"><h2>Fidelización</h2><small>Nuevos vs. regresan</small></header>
          <div className="bloque__cuerpo"><div id="g-fidel" ref={gFidel}></div></div>
        </section>
        <section className="bloque s4">
          <header className="bloque__cab"><h2>Documento de identidad</h2><small>Peruanos y extranjeros</small></header>
          <div className="bloque__cuerpo"><div id="g-docs" ref={gDocs}></div></div>
        </section>

        <section className="bloque s12">
          <header className="bloque__cab"><h2>Mapa de calor: antena × hora del día</h2><small>Más oscuro = más conexiones</small>
            <div className="der"><BotonesCalor /><a className="btn btn--s" href="#antenas/calor">Detalle</a></div></header>
          <div className="bloque__cuerpo">
            <MapaCalor id="g-calor-resumen" datos={antenas} />
            <div className="calor-ley">Menos <span></span> Más</div>
          </div>
        </section>
      </div>
    </section>
  );
}

// Indicador del ERP: título, cifra, mini línea (serie) o barra de porcentaje (pct), y nota con la variación
function Kpi({ titulo, valor, sufijo = "", serie, pct, nota, color }:
  { titulo: string; valor: string; sufijo?: string; serie?: number[]; pct?: number; nota: ReactNode; color: string }) {
  return (
    <div className="kpi"><span className="kpi__t">{titulo}</span>
      <span className="kpi__v">{valor}<small>{sufijo}</small></span>
      {serie ? (serie.length >= 2 && (
        <svg className="spark" viewBox="0 0 64 28" aria-hidden="true">
          <polyline points={puntosSpark(serie)} fill="none" stroke={color} strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round" />
        </svg>
      )) : pct != null && (
        <span className="kpi__barra"><i><b style={{ width: `${Math.min(pct, 100)}%`, background: color }}></b></i><small>{pct}%</small></span>
      )}
      <span className="kpi__d">{nota}</span></div>
  );
}

function Indicadores({ d }: { d: Resumen }) {
  const k = d.kpi, p = d.previo;
  const pctPromo = porcentaje(k.promociones, k.visitantes);
  const antenasActivas = d.puntosAcceso.filter((a) => a.visitas).length;
  const visitasPorCliente = k.visitantes ? (k.visitas / k.visitantes).toLocaleString("es-PE", { maximumFractionDigits: 1 }) : "0";
  const visitasDia = d.serie.map((s) => s.visitas);
  return <>
    <Kpi titulo="Conexiones al WiFi" valor={fmt.format(k.visitas)} serie={visitasDia} color={G1}
      nota={<><Delta actual={k.visitas} previo={p.visitas} /> vs. {fCorta(d.rango.previoDesde)} – {fCorta(d.rango.previoHasta)}</>} />
    <Kpi titulo="Clientes únicos" valor={fmt.format(k.visitantes)} serie={visitasDia} color={G2}
      nota={<><Delta actual={k.visitantes} previo={p.visitantes} /> {visitasPorCliente} visitas c/u</>} />
    <Kpi titulo="Clientes nuevos" valor={fmt.format(k.nuevos)} serie={d.serie.map((s) => s.nuevos)} color={G3}
      nota={<><Delta actual={k.nuevos} previo={p.nuevos} /> {fmt.format(k.recurrentes)} regresaron</>} />
    <Kpi titulo="Aceptan promociones" valor={fmt.format(k.promociones)} pct={pctPromo} color={G4}
      nota={<><Delta actual={pctPromo} previo={porcentaje(p.promociones, p.visitantes)} /> contactos para marketing</>} />
    <Kpi titulo="Antenas activas" valor={fmt.format(antenasActivas)} sufijo={`/${fmt.format(d.puntosAcceso.length)}`}
      pct={porcentaje(antenasActivas, d.puntosAcceso.length)} color={G1} nota={`${fmt.format(k.extranjeros)} visitantes extranjeros`} />
  </>;
}
