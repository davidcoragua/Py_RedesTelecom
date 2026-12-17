{% load static %}/*
 * Propiedad: Asociación Civil Castillo de Chancay
 * Ruc: 20601172420
 * Desarrollado por: David Coragua
 * Versión: V1.0
 *
 * Guarda solo la página de caída, sus letras y el logo: nunca datos de la plataforma.
 */
const CACHE = "castillo-caida-{{ version }}";
const PAGINA = "/admin/caida";
const RECURSOS = ["{% static 'comun/fuentes/Manrope.woff' %}", "{% static 'comun/fuentes/Prata.woff' %}", "{% static 'panel/logo-castillo-horizontal.svg' %}"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll([PAGINA, ...RECURSOS])).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k.startsWith("castillo-caida-") && k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  const esRecurso = RECURSOS.includes(new URL(e.request.url).pathname);
  if (e.request.method !== "GET" || (e.request.mode !== "navigate" && !esRecurso)) return;
  e.respondWith(fetch(e.request).catch(async () => (await caches.match(esRecurso ? e.request : PAGINA)) || Response.error()));
});
