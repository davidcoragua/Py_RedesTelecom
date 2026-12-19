# Propiedad: Asociación Civil Castillo de Chancay
# Ruc: 20601172420
# Desarrollado por: David Coragua
# Versión: V1.0

"""python manage.py iniciar — inicia el portal WiFi y la plataforma, cada uno en su puerto.

  Puerto del WiFi (PORT, 80)            → portal «El Rey Invita» (UniFi envía aquí al visitante)
  Puerto de la plataforma (ADMIN_PORT)  → Plataforma de Redes y Telecomunicaciones, con HTTPS si hay certificado

Servidor WSGI Cheroot (producción, Windows y Linux). Antes de abrir los puertos: crea las tablas que falten,
prepara los archivos estáticos con huella y crea la cuenta inicial si la base no tiene ninguna.
"""
from __future__ import annotations

import logging
import threading

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

log = logging.getLogger("portal")


def _servidor(host: str, puerto: int, modo: str, certificado: str = "", llave: str = ""):
    from cheroot import wsgi
    from cheroot.ssl.builtin import BuiltinSSLAdapter

    from config.wsgi import con_modo

    s = wsgi.Server((host, puerto), con_modo(modo), numthreads=16, server_name="Servidor",   # sin nombre ni versión
                    timeout=30, shutdown_timeout=5)
    if certificado and llave:   # ASVS V12 · EST-DAT-001 A04: cifrado en tránsito (TLS 1.2 o superior)
        s.ssl_adapter = BuiltinSSLAdapter(certificado, llave)
        s.ssl_adapter.context.minimum_version = __import__("ssl").TLSVersion.TLSv1_2
    return s


class Command(BaseCommand):
    help = "Inicia el portal WiFi y la Plataforma de Redes y Telecomunicaciones."

    def handle(self, *args, **opciones):
        from nucleo.bd import verificar_esquema
        from panel.usuarios import asegurar_cuenta_inicial
        from portal import unifi

        verificar_esquema()   # A10: sin las tablas del DBA no arranca
        call_command("collectstatic", interactive=False, verbosity=0)
        asegurar_cuenta_inicial(settings.ADMIN_USUARIO, settings.ADMIN_CLAVE)
        mostrar = lambda h: "localhost" if h == "0.0.0.0" else h  # noqa: E731
        log.info("🏰 %s (%s · entorno %s) · BD: %s", "Plataforma de Redes y Telecomunicaciones", settings.NOMBRE_BD,
                 settings.ENTORNO, settings.DATABASES["default"]["NAME"])

        if not settings.TOTP_OBLIGATORIO:
            log.warning("⚠ Doble autenticación en pausa (TOTP_OBLIGATORIO=false, solo en DE): se ingresa con usuario y contraseña.")

        servidores = []
        separado = settings.PANEL_PUERTO != settings.PORTAL_PUERTO
        try:
            portal = _servidor(settings.PORTAL_HOST, settings.PORTAL_PUERTO, "portal" if separado else "ambos")
            portal.prepare()
            servidores.append(portal)
            log.info("📶 Portal WiFi «El Rey Invita»:   http://%s:%s/", mostrar(settings.PORTAL_HOST), settings.PORTAL_PUERTO)
            if separado:
                panel = _servidor(settings.PANEL_HOST, settings.PANEL_PUERTO, "panel", settings.PANEL_TLS_CERT, settings.PANEL_TLS_KEY)
                panel.prepare()
                servidores.append(panel)
                esquema = "https" if settings.PANEL_HTTPS else "http"
                log.info("🔐 Plataforma de Redes y Telecomunicaciones: %s://%s:%s/admin", esquema,
                         mostrar(settings.PANEL_HOST), settings.PANEL_PUERTO)
                if not settings.PANEL_HTTPS:
                    log.warning("⚠ La plataforma usa HTTP sin cifrar. Configura ADMIN_TLS_CERT y ADMIN_TLS_KEY para usar HTTPS.")
        except OSError as e:
            for s in servidores:
                s.stop()
            raise CommandError(f"No se pudo abrir el puerto ({e.strerror or e}). Otro programa lo usa o Windows lo tiene "
                               "reservado: elige otro en el archivo .env (PORT o ADMIN_PORT).") from None

        controlador = unifi.cliente()
        if controlador:
            try:
                controlador.login()
                log.info('✔ Conectado a UniFi (%s) · sitio "%s"',
                         "UniFi OS" if controlador.unifi_os else "controlador clásico", controlador.sitio)
            except unifi.UniFiError as e:
                log.error("✖ No se pudo iniciar sesión en UniFi: %s", e)
            if settings.UNIFI["inseguro"]:
                log.warning("⚠ No se verifica el certificado de UniFi (UNIFI_INSECURE=true). Úsalo solo dentro de la red interna.")
        else:
            log.warning("⚠ UNIFI_URL no definido: modo demo (se guardan registros, no se autoriza a nadie).")

        hilos = [threading.Thread(target=s.serve, daemon=True) for s in servidores]
        for h in hilos:
            h.start()
        try:
            while any(h.is_alive() for h in hilos):
                for h in hilos:
                    h.join(0.5)
        except KeyboardInterrupt:
            log.info("Servidor detenido.")
        finally:
            for s in servidores:
                s.stop()
