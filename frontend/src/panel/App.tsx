/*
 * Propiedad: Asociación Civil Castillo de Chancay
 * Ruc: 20601172420
 * Desarrollado por: David Coragua
 * Versión: V1.0
 *
 * Plataforma de Redes y Telecomunicaciones: misma estructura que el ERP del castillo.
 *   barra oscura (marca + módulos) | secciones del módulo | barra superior y contenido
 *   Navegación por la dirección: #modulo, #modulo/submodulo o #modulo/<id> (ficha de un cliente).
 */
import { cuandoVuelva } from "../comun/caida";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import Antenas from "./Antenas";
import { api, avisos as avisosApi, type Antenas as DatosAntenas, type Evento, type Yo } from "./api";
import { Avisos, Paleta, SelectorPeriodo, type Aviso } from "./Cabecera";
import Clientes, { FILTROS_INICIALES, Ficha, type Filtros } from "./Clientes";
import { conPeriodo, Panel, type EstadoPanel, type ModoCalor } from "./contexto";
import { ModalClave, Perfil } from "./Cuenta";
import { fmt, hoyLima, saludo, sumarDias } from "./formato";
import { Ico, TORRE } from "./iconos";
import Inicio from "./Inicio";
import { MODULOS, ORDEN_MODULOS, gruposDe, puedeVer, submodulosDe, type Vista } from "./modulos";
import Usuarios from "./Usuarios";

const raiz = document.getElementById("raiz") as HTMLElement;
const LOGO = raiz.dataset.logo || "";
const PUERTO_ERP = raiz.dataset.puertoErp || "8090";

/* ---------------- barra y secciones plegables: preferencias guardadas ---------------- */
const movil = matchMedia("(max-width: 900px)");
const sinAnimacion = matchMedia("(prefers-reduced-motion: reduce)");
const leerPref = (k: string) => { try { return localStorage.getItem("panel." + k); } catch { return null; } };
const guardarPref = (k: string, v: string) => { try { localStorage.setItem("panel." + k, v); } catch { /* modo privado */ } };
const menuInicial = () => ({
  rielAb: !movil.matches && leerPref("menu") !== "0",
  subMin: !movil.matches && leerPref("sub") === "0",
  sinSub: movil.matches,
});

const INTENTOS_RIESGO = ["login_fallido", "login_bloqueado", "acceso_denegado"];
const DIAS_CHIPS = [[1, "Hoy"], [7, "7 días"], [30, "30 días"], [90, "90 días"]] as const;

interface Ruta { vista: Vista; sub: string; fichaId: number | null }

export default function App() {
  const [yo, setYo] = useState<Yo | null>(null);
  const [ruta, setRuta] = useState<Ruta>({ vista: "resumen", sub: "general", fichaId: null });
  const rutaRef = useRef(ruta);
  const cargado = useRef<Partial<Record<Vista, boolean>>>({});
  const [recarga, setRecarga] = useState<EstadoPanel["recarga"]>({ n: 0, vista: "" });
  const [ancho, setAncho] = useState(0);
  const [calor, setCalor] = useState<ModoCalor>("horas");
  const [contadores, setContadores] = useState<Record<string, string>>({});
  const [avisos, setAvisos] = useState<Aviso[]>([]);
  const [filtros, setFiltros] = useState<Filtros>(FILTROS_INICIALES);
  const busquedaPendiente = useRef<string | null>(null);
  const [menu, setMenu] = useState(menuInicial);
  const [subAnim, setSubAnim] = useState(false);
  const [paleta, setPaleta] = useState(false);
  const [modal, setModal] = useState({ abierto: false, obligatorio: false });
  const [anim, setAnim] = useState({ tipo: "", n: 0 });
  const vistaRef = useRef<HTMLElement>(null);
  const subRef = useRef<HTMLElement>(null);

  /* ---------------- periodo de trabajo ---------------- */
  const [periodo, setPeriodo] = useState(() => {
    const hasta = hoyLima();
    return { desde: sumarDias(hasta, -29), hasta, chip: 30 as number | null };
  });
  const periodoRef = useRef(periodo);
  periodoRef.current = periodo;

  const recargar = useCallback((vista: Vista) => {
    cargado.current[vista] = true;
    setRecarga((r) => ({ n: r.n + 1, vista }));
  }, []);
  const fijarPeriodo = (desde: string, hasta: string, chip: number | null = null) => {
    setPeriodo({ desde, hasta, chip });
    recargar(rutaRef.current.vista);
  };
  const ultimosDias = (dias: number) => { const hasta = hoyLima(); fijarPeriodo(sumarDias(hasta, -(dias - 1)), hasta, dias); };

  /* ---------------- navegación ---------------- */
  const irA = useCallback(() => {
    const anterior = rutaRef.current;
    const [pedido, extra = ""] = (location.hash.slice(1) || "resumen").split("/");
    const fichaId = /^\d+$/.test(extra) ? Number(extra) : null;
    const vista: Vista = puedeVer(pedido, yo?.rol) ? pedido : "resumen";
    const subs = submodulosDe(vista, yo?.rol);
    // Con la ficha abierta se conserva el submódulo actual; si no, el pedido o el primero
    const sigueIgual = fichaId != null && vista === anterior.vista && subs.some((s) => s.id === anterior.sub);
    const sub = sigueIgual ? subs.find((s) => s.id === anterior.sub)! : subs.find((s) => s.id === extra) || subs[0];
    const nueva = { vista, sub: sub.id, fichaId };
    const primera = !Object.keys(cargado.current).length;   // recién se abre el panel

    if (vista === "clientes" && (anterior.vista !== "clientes" || anterior.sub !== sub.id || primera)) {
      setFiltros({ ...FILTROS_INICIALES, q: busquedaPendiente.current ?? "", tipo: sub.filtro?.tipo || "",
        promos: sub.filtro?.promos || "", orden: sub.filtro?.orden || "reciente" });
      busquedaPendiente.current = null;
    }
    // Como en el ERP: al cambiar de módulo el contenido entra en cascada; al cambiar de sección, un fundido
    const otroModulo = vista !== anterior.vista || primera;
    setAnim((a) => ({ tipo: otroModulo ? "entra-mod" : sub.id !== anterior.sub && fichaId == null ? "entra-sec" : "", n: a.n + 1 }));
    rutaRef.current = nueva;
    setRuta(nueva);
    if (fichaId == null || !cargado.current[vista]) recargar(vista);
  }, [yo, recargar]);

  /** Busca desde «Buscar o ir a…»: abre «Todos los clientes» con ese texto. */
  const buscar = (texto: string) => {
    if (location.hash === "#clientes/todos") { setFiltros((f) => ({ ...f, q: texto, pagina: 1 })); return; }
    busquedaPendiente.current = texto;
    location.hash = "clientes/todos";
  };

  useLayoutEffect(() => {
    for (const el of [vistaRef.current, subRef.current]) {
      if (!el) continue;
      el.classList.remove("entra-mod", "entra-sec");
      if (!anim.tipo || (el === subRef.current && anim.tipo !== "entra-mod")) continue;
      void el.offsetWidth;   // reinicia la animación
      el.classList.add(anim.tipo);
    }
  }, [anim]);

  /* ---------------- avisos (solo Soporte) ---------------- */
  const actualizarAvisos = useCallback(async (quien: Yo) => {
    const lista: Aviso[] = [];
    if (quien.rol === "soporte") {
      const [antenas, auditoria] = await Promise.all([
        api<DatosAntenas>(conPeriodo("/admin/api/antenas", periodoRef.current)).catch(() => null),
        api<{ eventos: Evento[] }>("/admin/api/auditoria").catch(() => null),
      ]);
      const sinNombre = antenas ? antenas.antenas.filter((a) => !a.nombre).length : 0;
      if (sinNombre) lista.push({ modulo: "antenas", ir: "antenas/gestion", t: `${sinNombre} ${sinNombre === 1 ? "antena sin nombre" : "antenas sin nombre"}`, d: "Ponles el nombre de su zona en Administrar antenas" });
      const hace24h = Date.now() - 24 * 3600e3;
      const intentos = auditoria ? auditoria.eventos.filter((e) => INTENTOS_RIESGO.includes(e.accion) && new Date(e.fecha).getTime() > hace24h).length : 0;
      if (intentos) lista.push({ modulo: "usuarios", ir: "usuarios/actividad", t: `${intentos} ${intentos === 1 ? "intento" : "intentos"} de ingreso fallidos o denegados`, d: "En las últimas 24 horas · revisa el registro de actividad" });
    }
    setAvisos(lista);
  }, []);

  /* ---------------- arranque ---------------- */
  useEffect(() => {
    avisosApi.debeCambiarClave = () => setModal({ abierto: true, obligatorio: true });
    api<Yo>("/admin/api/yo").then(setYo).catch(() => {});
  }, []);
  useEffect(() => {
    if (!yo) return;
    document.body.classList.toggle("rol-comercial", yo.rol !== "soporte");
    if (yo.debeCambiar) { setModal({ abierto: true, obligatorio: true }); return; }
    irA();
    actualizarAvisos(yo);
    const t = setInterval(() => actualizarAvisos(yo), 120e3);   // los avisos se revisan cada 2 minutos
    window.addEventListener("hashchange", irA);
    return () => { clearInterval(t); window.removeEventListener("hashchange", irA); };
  }, [yo, irA, actualizarAvisos]);

  // Al volver el servidor se recarga solo la vista abierta, sin perder lo que se estaba escribiendo
  useEffect(() => cuandoVuelva(() => { if (yo) recargar(rutaRef.current.vista); else location.reload(); }), [yo, recargar]);

  /* ---------------- tamaño: los gráficos se ajustan al nuevo ancho sin animarse ---------------- */
  const redibujarQuieto = useCallback(() => {
    document.body.classList.add("quieto");
    setAncho((n) => n + 1);
    requestAnimationFrame(() => requestAnimationFrame(() => document.body.classList.remove("quieto")));
  }, []);
  useEffect(() => {
    let espera: number | undefined;
    const alCambiar = () => { clearTimeout(espera); espera = window.setTimeout(redibujarQuieto, 200); };
    const alMovil = () => setMenu(menuInicial());
    window.addEventListener("resize", alCambiar);
    movil.addEventListener("change", alMovil);
    return () => { window.removeEventListener("resize", alCambiar); movil.removeEventListener("change", alMovil); };
  }, [redibujarQuieto]);

  // Ctrl+K abre o cierra «Buscar o ir a…»; Esc la cierra
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPaleta((a) => !a); }
      else if (e.key === "Escape") setPaleta(false);
    };
    document.addEventListener("keydown", tecla);
    return () => document.removeEventListener("keydown", tecla);
  }, []);

  /* ---------------- acento, título y encabezado ---------------- */
  const { vista, sub: subId } = ruta;
  const modulo = MODULOS[vista];
  const sub = submodulosDe(vista, yo?.rol).find((s) => s.id === subId) || submodulosDe(vista, yo?.rol)[0];
  useEffect(() => {
    // El color del módulo tiñe la sección activa y los acentos (igual que el ERP)
    document.documentElement.style.setProperty("--acento", modulo.color);
    document.documentElement.style.setProperty("--acento-soft", modulo.color + "1f");
    if (yo && sub) document.title = `${sub.t} · ${modulo.titulo} · Plataforma de Redes y Telecomunicaciones`;
  }, [modulo, sub, yo]);
  const esInicio = vista === "resumen";
  // Inicio saluda en Prata, como el ERP; los demás módulos muestran el nombre de la sección
  const titulo = !yo ? "Inicio" : esInicio ? `Hola, ${saludo()}, ${yo.nombre || ""}` : vista === "clientes" ? modulo.titulo : sub?.t;

  const contador = useCallback((m: Vista, s: string, valor: number) => {
    setContadores((c) => ({ ...c, [`${m}/${s}`]: valor ? fmt.format(valor) : "" }));
  }, []);
  const estado: EstadoPanel = useMemo(() => ({
    yo, desde: periodo.desde, hasta: periodo.hasta, vista, sub: subId, recarga, ancho, calor, setCalor, contador,
  }), [yo, periodo.desde, periodo.hasta, vista, subId, recarga, ancho, calor, contador]);

  /* ---------------- menú ---------------- */
  const alternarMenu = () => {
    // Escritorio: el botón abre o cierra la barra oscura. Celular: muestra u oculta las secciones.
    if (movil.matches) { setMenu((m) => ({ ...m, sinSub: !m.sinSub })); return; }
    const abierto = !menu.rielAb;
    setMenu((m) => ({ ...m, rielAb: abierto }));
    guardarPref("menu", abierto ? "1" : "0");
    if (sinAnimacion.matches) redibujarQuieto();  // sin transición no llega «transitionend»
  };
  const finAnimSub = useRef<number>(undefined);
  const plegarSub = () => {
    const plegada = !menu.subMin;
    setMenu((m) => ({ ...m, subMin: plegada }));
    guardarPref("sub", plegada ? "0" : "1");
    setSubAnim(true);
    clearTimeout(finAnimSub.current);
    finAnimSub.current = window.setTimeout(() => setSubAnim(false), 450);
    if (sinAnimacion.matches) redibujarQuieto();
  };
  const claseErp = ["erp", menu.rielAb && "riel-ab", menu.subMin && "sub-min", menu.sinSub && "sin-sub", subAnim && "sub-anim"].filter(Boolean).join(" ");
  const accionSub = menu.subMin ? "Mostrar secciones" : "Ocultar secciones";
  const exportar = `/admin/exportar.xlsx?desde=${periodo.desde}&hasta=${periodo.hasta}`;
  // «Regresar al Reino»: abre el Panel del Reino (ERP; puerto ERP_PORT del .env) en el mismo servidor desde el que se entró
  const reino = `${location.protocol}//${location.hostname}:${PUERTO_ERP}/admin/`;

  return (
    <Panel.Provider value={estado}>
      <div className={claseErp} id="erp"
        onTransitionEnd={(e) => { if (e.target === e.currentTarget && e.propertyName === "grid-template-columns") redibujarQuieto(); }}>
        {/* Marca: torre con la barra cerrada; logo horizontal + «Redes y Telecomunicaciones» con la barra abierta */}
        <a className="marca" href="#resumen" aria-label="El Castillo de Chancay · Plataforma de Redes y Telecomunicaciones · Inicio">
          <svg className="marca__ico" viewBox="-1 -1 62 85" aria-hidden="true"><path d={TORRE} fill="#fff" /></svg>
          <span className="marca__logo">
            <img src={LOGO} alt="" width="88" height="30" />
            <span className="marca__div" aria-hidden="true"></span>
            <span className="marca__txt">Redes y<br />Telecomunicaciones</span>
          </span>
        </a>

        {/* Menú lateral */}
        <nav className="riel" aria-label="Módulos">
          <div className="riel__mods">
            {ORDEN_MODULOS.map((m) => {
              const activo = m === vista;
              return (
                <a key={m} href={`#${m}`} data-vista={m} style={{ "--c": MODULOS[m].color } as CSSProperties} data-tip={MODULOS[m].titulo}
                  aria-label={MODULOS[m].titulo} hidden={!!MODULOS[m].solo && yo?.rol !== MODULOS[m].solo}
                  className={activo ? "activo" : undefined} aria-current={activo ? "page" : undefined}>
                  <Ico nombre={MODULOS[m].icono} />
                  <span className="riel__t">{MODULOS[m].titulo}</span>
                  {avisos.some((x) => x.modulo === m) && <i></i>}
                </a>
              );
            })}
          </div>
          {/* Regreso al Panel del Reino (ERP), encima del perfil, como en los demás sistemas */}
          <div className="riel__pie">
            <a href={reino} id="irReino" data-tip="Regresar al Reino" aria-label="Regresar al Reino">
              <svg viewBox="-1 -1 62 85" fill="currentColor" aria-hidden="true"><path d={TORRE} /></svg><span className="riel__t">Regresar al Reino</span></a>
          </div>
          {/* Perfil de la persona: contraseña y salida */}
          <Perfil yo={yo} alCambiarClave={() => setModal({ abierto: true, obligatorio: false })} />
        </nav>

        {/* Cabecera: abrir o cerrar la barra, ubicación, buscador (Ctrl+K), año y mes, y avisos */}
        <header className="barra">
          <button className="icono" id="btnRiel" type="button" aria-label="Abrir o cerrar el menú"
            aria-expanded={movil.matches ? !menu.sinSub : menu.rielAb} onClick={alternarMenu}>
            <Ico nombre="barra" />
          </button>
          <ol className="migas" id="migas" aria-label="Ubicación"><li>{modulo.titulo}</li>{!esInicio && sub && <li>{sub.t}</li>}</ol>
          <button className="buscar" id="btnBuscar" type="button" aria-label="Buscar o ir a (Ctrl+K)" onClick={() => setPaleta(true)}>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="M21 21l-4.3-4.3" /></svg>
            <span className="buscar__txt">Buscar o ir a…</span><kbd>Ctrl K</kbd>
          </button>
          <SelectorPeriodo desde={periodo.desde} hasta={periodo.hasta} fijar={(d, h) => fijarPeriodo(d, h)} />
          <Avisos avisos={avisos} />
        </header>

        {/* Secciones del módulo abierto (se pueden plegar a solo íconos, como en el ERP) */}
        <aside className="sub" id="sub" aria-label="Secciones del módulo" ref={subRef}
          onClick={(e) => { if (movil.matches && (e.target as Element).closest("a")) setMenu((m) => ({ ...m, sinSub: true })); }}>
          <div className="sub__cab"><small>Módulo</small><b>{modulo.titulo}</b>
            <button className="sub__plegar" type="button" data-tip={accionSub} aria-label={accionSub} aria-expanded={!menu.subMin} onClick={plegarSub}>
              <Ico nombre="plegar" /></button></div>
          <nav>{gruposDe(vista, yo?.rol).map(([grupo, items]) => [
            grupo ? <p key={`g-${grupo}`}>{grupo}</p> : null,
            ...items.map((i) => {
              const n = contadores[`${vista}/${i.id}`];
              const activo = i.id === subId;
              return (
                <a key={i.id} href={`#${vista}/${i.id}`} className={activo ? "activo" : undefined} aria-current={activo ? "page" : undefined} data-tip={i.t}>
                  <Ico nombre={i.ico} /><span>{i.t}</span>{n ? <em>{n}</em> : null}</a>
              );
            }),
          ])}</nav>
          <div className="sub__pie">Plataforma de Redes y Telecomunicaciones · CHBD015_RYT</div>
        </aside>

        <div className="cuerpo">
          <main className="vista" id="vista" ref={vistaRef}>
            {/* Encabezado de la sección + periodo de trabajo */}
            <div className="cab">
              <div>
                <h1 id="titulo" className={yo && esInicio ? "prata" : undefined}>{titulo}</h1>
                <p id="subtitulo">{yo ? modulo.lema : ""}</p>
              </div>
              <div className="cab__acc">
                <div className="seg" role="group" aria-label="Periodo">
                  {DIAS_CHIPS.map(([dias, txt]) => (
                    <button key={dias} className={`chip${periodo.chip === dias ? " activo" : ""}`} type="button" onClick={() => ultimosDias(dias)}>{txt}</button>
                  ))}
                </div>
                <div className="fechas">
                  <input className="input" type="date" id="desde" aria-label="Desde" value={periodo.desde}
                    onChange={(e) => { if (e.target.value && periodo.hasta) fijarPeriodo(e.target.value, periodo.hasta); }} />
                  <span>a</span>
                  <input className="input" type="date" id="hasta" aria-label="Hasta" value={periodo.hasta}
                    onChange={(e) => { if (e.target.value && periodo.desde) fijarPeriodo(periodo.desde, e.target.value); }} />
                </div>
                <a className="btn btn--p" id="exportar" href={exportar}>
                  <Ico nombre="descargar" />
                  Exportar
                </a>
              </div>
            </div>

            <Inicio oculto={vista !== "resumen"} />
            <Antenas oculto={vista !== "antenas"} />
            {yo?.rol === "soporte" && <Usuarios oculto={vista !== "usuarios"} />}
            <Clientes oculto={vista !== "clientes"} filtros={filtros} setFiltros={setFiltros} />
          </main>
        </div>
      </div>

      {/* Ficha del cliente: al cerrar se vuelve al módulo y submódulo desde donde se abrió */}
      <Ficha id={ruta.fichaId} volverA={`${vista}/${subId}`} />

      {/* Buscar o ir a… (Ctrl+K) */}
      <Paleta abierta={paleta} cerrar={() => setPaleta(false)} yo={yo} buscar={buscar} />

      {/* Cambiar contraseña */}
      <ModalClave abierto={modal.abierto} obligatorio={modal.obligatorio}
        alCerrar={() => setModal({ abierto: false, obligatorio: false })}
        alGuardar={(eraObligatorio) => {
          setModal({ abierto: false, obligatorio: false });
          if (eraObligatorio && yo) setYo({ ...yo, debeCambiar: false });
        }} />
    </Panel.Provider>
  );
}
