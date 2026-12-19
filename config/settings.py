# Propiedad: Asociación Civil Castillo de Chancay
# Ruc: 20601172420
# Desarrollado por: David Coragua
# Versión: V1.0

"""Configuración de Django · CHBD015_RYT · Plataforma de Redes y Telecomunicaciones (portal WiFi «El Rey Invita»).

Estándar de tecnologías del castillo (Tabla 12) y de datos EST-DAT-001 v1.2:

  Lenguaje   Python 3.12.3
  Backend    Django 6.1.4 + Django REST Framework (API JSON)
  Frontend   React 19 + TypeScript (frontend/, compilado con Vite a frontend/dist)
  Base       PostgreSQL 17 (el estándar indica 16)
  Seguridad  OWASP ASVS 5.0 nivel 2 · ingreso nivel 3 con TOTP (ver docs/seguridad-owasp.md)

Todo se configura con el archivo .env de la raíz (plantilla: .env.example).
"""
from __future__ import annotations

import secrets
import socket
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.utils.csp import CSP

from .entorno import booleano, cargar_env, entero, texto

VERSION_PYTHON = (3, 12, 3)   # versión acordada para este sistema (Django 6.x exige 3.12 o superior)
if sys.version_info[:2] != VERSION_PYTHON[:2] or sys.version_info < VERSION_PYTHON:
    raise ImproperlyConfigured("Este sistema usa Python 3.12.3 (o un parche posterior de 3.12). Crea el entorno con:  "
                               "py -3.12 -m venv .venv")

BASE_DIR = Path(__file__).resolve().parent.parent
cargar_env(BASE_DIR / ".env")
EN_PRUEBAS = len(sys.argv) > 1 and sys.argv[1] == "test"

DATOS_DIR = Path(texto("DATA_DIR") or BASE_DIR / "datos")

# ---------------------------------------------------------------- base de datos según EST-DAT-001
CODIGO_BD = "CHBD015"                 # [EMPRESA CH][BD][015] · registrada en la hoja BD del estándar
NOMBRE_BD = "CHBD015_RYT"             # Tecnología › Redes y Telecomunicaciones (RYT)
NOMBRE_BD_LEGADO = "BD_CH_PortalCautivo"   # nombre anterior (R7: se conserva para el linaje)
ESQUEMA_BD = BASE_DIR / "base-de-datos" / "postgres" / f"{NOMBRE_BD}.sql"
# Entorno (sección 10): DE desarrollo · QA pruebas · PR producción. Va en el nombre de cada tabla: TB_PR_CHBD015_VISITA
ENTORNO = "DE" if EN_PRUEBAS else texto("ENTORNO").upper()
if ENTORNO not in ("DE", "QA", "PR"):
    raise ImproperlyConfigured("Falta ENTORNO en el archivo .env: DE (desarrollo), QA (pruebas) o PR (producción).")


def objeto_bd(tipo: str, entidad: str) -> str:
    """Nombre estándar de un objeto: [TIPO]_[ENTORNO]_[CÓDIGO BD]_[ENTIDAD] (máximo 30 caracteres, regla R5)."""
    nombre = f"{tipo}_{ENTORNO}_{CODIGO_BD}_{entidad}"
    assert len(nombre) <= 30, nombre
    return nombre


# ---------------------------------------------------------------- secretos (ASVS V13.3: fuera del código)
def _llave_secreta() -> str:
    """DJANGO_SECRET_KEY del .env; si no existe, se genera una vez y se guarda en datos/.llave_secreta."""
    llave = texto("DJANGO_SECRET_KEY")
    if llave:
        if len(llave) < 50:
            raise ImproperlyConfigured("DJANGO_SECRET_KEY debe tener al menos 50 caracteres.")
        return llave
    if EN_PRUEBAS:
        return secrets.token_urlsafe(50)
    archivo = DATOS_DIR / ".llave_secreta"
    if not archivo.exists():
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_text(secrets.token_urlsafe(50), encoding="utf-8")
        archivo.chmod(0o600)
    return archivo.read_text(encoding="utf-8").strip()


SECRET_KEY = _llave_secreta()


def _llave_totp() -> bytes:
    """Llave Fernet que cifra los secretos TOTP (TOTP_KEY del .env o datos/.llave_totp, generada una vez)."""
    from cryptography.fernet import Fernet

    llave = texto("TOTP_KEY")
    if llave:
        return llave.encode()
    if EN_PRUEBAS:
        return Fernet.generate_key()
    archivo = DATOS_DIR / ".llave_totp"
    if not archivo.exists():
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_bytes(Fernet.generate_key())
        archivo.chmod(0o600)
    return archivo.read_bytes().strip()


# Código de la app de autenticación en cada ingreso. Solo en DE se puede pausar (TOTP_OBLIGATORIO=false): en QA y PR
# siempre se exige, aunque el .env diga otra cosa (A07).
TOTP_OBLIGATORIO = ENTORNO != "DE" or texto("TOTP_OBLIGATORIO", "true").lower() != "false"
TOTP_LLAVE = _llave_totp()   # si se pierde, cada colaborador vuelve a configurar su TOTP
DEBUG = booleano("DJANGO_DEBUG", False)


# ---------------------------------------------------------------- hosts permitidos (ASVS V4.1)
def _hosts_del_equipo() -> list[str]:
    """Nombre e IPs de este equipo: UniFi envía al visitante a http://<IP del servidor>/guest/s/default/."""
    nombres = {"localhost", "127.0.0.1", "[::1]", "testserver"}
    try:
        nombre, _, ips = socket.gethostbyname_ex(socket.gethostname())
        nombres.update([nombre, *ips])
    except OSError:
        pass
    return sorted(nombres)


ALLOWED_HOSTS = [*_hosts_del_equipo(), *filter(None, (h.strip() for h in texto("ALLOWED_HOSTS").split(",")))]


# ---------------------------------------------------------------- aplicación
INSTALLED_APPS = [
    "django.contrib.staticfiles",
    "rest_framework",
    "nucleo",     # base común: seguridad, base de datos, arranque y letras
    "portal",     # portal WiFi «El Rey Invita» (visitantes)
    "panel",      # Plataforma de Redes y Telecomunicaciones (colaboradores)
]
MIDDLEWARE = [
    "nucleo.middleware.SepararPuertos",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "nucleo.middleware.CabecerasDeSeguridad",
    "nucleo.middleware.BaseDeDatosCaida",
]
ROOT_URLCONF = "config.urls"          # en desarrollo: portal y panel juntos
URLCONF_PORTAL = "config.urls_portal"
URLCONF_PANEL = "config.urls_panel"
WSGI_APPLICATION = "config.wsgi.application"
APPEND_SLASH = False
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
}]
DATA_UPLOAD_MAX_MEMORY_SIZE = 64 * 1024     # ASVS V4.2: cuerpos pequeños (el formulario pesa menos de 1 KB)
DATA_UPLOAD_MAX_NUMBER_FIELDS = 50

LANGUAGE_CODE = "es"
USE_I18N = True                             # mensajes de Django en español (validación de contraseñas)
TIME_ZONE = "America/Lima"
USE_TZ = True


# ---------------------------------------------------------------- base de datos CHBD015_RYT (PostgreSQL)
# Tablas del estándar ("TB_<ENTORNO>_CHBD015_*"): las crea el DBA con base-de-datos/postgres/preparar_postgres.ps1.
# Los modelos de Django las usan tal cual, sin migraciones (managed=False). La aplicación entra con el rol
# chbd015_ryt_app: puede leer, insertar y actualizar, pero no borrar ni cambiar la estructura (EST-DAT-001 A01).
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": texto("DB_NAME", NOMBRE_BD),
    "USER": texto("DB_USER", "chbd015_ryt_app"),
    "PASSWORD": texto("DB_PASSWORD"),            # solo en .env (nunca en el código ni en el repositorio)
    "HOST": texto("DB_HOST", "localhost"),
    "PORT": texto("DB_PORT", "5432"),
    "CONN_MAX_AGE": 60,
    "CONN_HEALTH_CHECKS": True,
    "OPTIONS": {"connect_timeout": 10, "sslmode": texto("DB_SSLMODE", "prefer")},   # A04: TLS si el servidor lo ofrece
    "TEST": {"NAME": f"test_{NOMBRE_BD}"},
}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
TEST_RUNNER = "nucleo.pruebas.EjecutorDePruebas"


# ---------------------------------------------------------------- archivos estáticos (WhiteNoise)
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"          # interfaz React compilada (npm run build)
STATICFILES_DIRS = [("app", FRONTEND_DIST)] if FRONTEND_DIST.exists() else []
STORAGES = {"staticfiles": {"BACKEND": (
    "django.contrib.staticfiles.storage.StaticFilesStorage" if EN_PRUEBAS
    else "nucleo.estaticos.ArchivosVersionados")}}
WHITENOISE_USE_FINDERS = DEBUG
WHITENOISE_MAX_AGE = 3600        # archivos sin huella; los versionados (con hash) se guardan un año


def WHITENOISE_IMMUTABLE_FILE_TEST(ruta: str, url: str) -> bool:   # noqa: N802 (nombre que pide WhiteNoise)
    import re

    return url.startswith(f"{STATIC_URL}app/assets/") or bool(re.search(r"\.[0-9a-f]{12}\.\w+$", url))


# ---------------------------------------------------------------- API (Django REST Framework)
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],   # sin la interfaz navegable
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],         # solo JSON (ASVS V4.1)
    "DEFAULT_AUTHENTICATION_CLASSES": ["panel.api.SesionCastillo"],
    "DEFAULT_PERMISSION_CLASSES": ["panel.api.ConSesion", "panel.api.ClaveDefinitiva"],
    "UNAUTHENTICATED_USER": None,
    "EXCEPTION_HANDLER": "panel.api.manejar_error",
}


# ---------------------------------------------------------------- contraseñas (ASVS V6.2 y V11.4)
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",     # Argon2id: exigido por EST-DAT-001 (A04)
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "panel.claves.LargoMaximo", "OPTIONS": {"max_length": 128}},
    {"NAME": "panel.claves.SinDatosPersonales"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


# ---------------------------------------------------------------- cookies, CSRF y cabeceras (ASVS V3 y V7)
PANEL_HTTPS = bool(texto("ADMIN_TLS_CERT") and texto("ADMIN_TLS_KEY"))
CSRF_COOKIE_NAME = "castillo_csrf"
CSRF_COOKIE_HTTPONLY = True          # la página lleva el token en <meta>; JavaScript no lee la cookie
CSRF_COOKIE_SAMESITE = "Strict"
CSRF_COOKIE_SECURE = PANEL_HTTPS
CSRF_FAILURE_VIEW = "nucleo.vistas.csrf_rechazado"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "no-referrer"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
SECURE_HSTS_SECONDS = 31_536_000     # solo se envía en conexiones HTTPS
X_FRAME_OPTIONS = "DENY"
SECURE_CSP = {
    "default-src": [CSP.SELF],
    "img-src": [CSP.SELF, "data:"],
    "style-src": [CSP.SELF, CSP.UNSAFE_INLINE],   # el portal usa estilos en línea para sus fotos de fondo
    "script-src": [CSP.SELF],
    "font-src": [CSP.SELF],
    "connect-src": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
    "base-uri": [CSP.NONE],
    "form-action": [CSP.SELF],
    "object-src": [CSP.NONE],
}


# ---------------------------------------------------------------- servidor
PORTAL_HOST = texto("HOST", "0.0.0.0")
PORTAL_PUERTO = entero("PORT", 80, 1, 65535)                 # UniFi siempre envía al 80
PANEL_HOST = texto("ADMIN_HOST") or PORTAL_HOST
PANEL_PUERTO = entero("ADMIN_PORT", 8088, 1, 65535)          # el panel nunca en el puerto del WiFi
PANEL_TLS_CERT = texto("ADMIN_TLS_CERT")
PANEL_TLS_KEY = texto("ADMIN_TLS_KEY")
PASE_ERP_CLAVE = texto("PASE_ERP_CLAVE")   # la misma que PASE_REDES_CLAVE del ERP; vacía = sin tablero en el ERP
ERP_PUERTO = entero("ERP_PORT", 8090, 1, 65535)               # «Regresar al Reino»

# ---------------------------------------------------------------- portal WiFi
MINUTOS_INVITADO = entero("GUEST_MINUTES", 240, 1, 10080)
SUBIDA_KBPS = entero("GUEST_UP_KBPS", 0)
BAJADA_KBPS = entero("GUEST_DOWN_KBPS", 0)
CUOTA_MB = entero("GUEST_QUOTA_MB", 0)
VERSION_TERMINOS = texto("TERMINOS_VERSION", "2026-11")
UNIFI = {
    "url": texto("UNIFI_URL"),
    "usuario": texto("UNIFI_USER"),
    "clave": texto("UNIFI_PASS"),
    "sitio": texto("UNIFI_SITE", "default"),
    "unifi_os": texto("UNIFI_OS", "auto"),
    "inseguro": booleano("UNIFI_INSECURE", True),
}

# ---------------------------------------------------------------- panel administrativo
ADMIN_USUARIO = texto("ADMIN_USER").upper()   # código de colaborador (ej. CH0347); nunca admin, root ni sa
ADMIN_CLAVE = texto("ADMIN_PASS")
MINUTOS_INACTIVIDAD = entero("ADMIN_IDLE_MINUTES", 30, 5, 240)
HORAS_SESION_MAXIMA = 12


# ---------------------------------------------------------------- registro (ASVS V16)
LOGS_DIR = DATOS_DIR / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "%(asctime)s %(levelname)-7s %(message)s", "datefmt": "%Y-%m-%d %H:%M:%S"}},
    "handlers": {
        "consola": {"class": "logging.StreamHandler", "formatter": "simple"},
        "nada": {"class": "logging.NullHandler"},
        "archivo": {"class": "logging.handlers.RotatingFileHandler", "formatter": "simple",
                    "filename": LOGS_DIR / "portal.log", "maxBytes": 2_000_000, "backupCount": 5, "encoding": "utf-8"},
    },
    "root": {"handlers": ["nada"] if EN_PRUEBAS else ["consola", "archivo"], "level": "INFO"},
    "loggers": {
        "django.request": {"level": "ERROR"},          # los 4xx de la API son normales; los 5xx sí se registran
        "django.security": {"level": "WARNING"},
        "cheroot": {"level": "WARNING"},
    },
}
