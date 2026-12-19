# Propiedad: Asociación Civil Castillo de Chancay
# Ruc: 20601172420
# Desarrollado por: David Coragua
# Versión: V1.0

"""Ingreso nivel 3 a la plataforma, sesiones y cambio de contraseña (ASVS 5.0 V6 y V7 · EST-DAT-001 A07).

Ingreso en dos pasos:
  1. Código de colaborador + contraseña (Argon2id). Si son correctos se entrega un «desafío» firmado de 5 minutos.
  2. Código TOTP de 6 dígitos. La primera vez, el colaborador escanea el QR y confirma con su primer código.
     Solo entonces se abre la sesión: sin segundo factor no hay acceso.
En desarrollo (DE) el paso 2 se puede pausar con TOTP_OBLIGATORIO=false; en QA y PR no.

  · Token de sesión nuevo en cada ingreso; en la base solo su SHA-256.
  · Cierre por inactividad (ADMIN_IDLE_MINUTES) y duración máxima absoluta de 12 horas.
  · Bloqueo tras 5 fallos (contraseña o TOTP) por IP o por código en 15 minutos; mismo mensaje en todos los casos.
  · Cerrar sesión no borra el registro: FLG_ACTIVO pasa a 0.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.db import transaction

from nucleo.bd import ahora
from nucleo.seguridad import LimiteIntentos, hash_token, nuevo_token, para_log

from . import totp
from .claves import error_politica, hash_clave, hash_de_relleno, verificar
from .models import Sesion, Usuario
from .usuarios import auditar

log = logging.getLogger("portal.autenticacion")

bloqueo = LimiteIntentos(maximo=5, ventana_segundos=15 * 60)
MENSAJE_FALLIDO = "Usuario o contraseña incorrectos."
SAL_DESAFIO = "castillo.chbd015.ingreso-totp"
VIGENCIA_DESAFIO = 300   # segundos para ingresar el código TOTP


def _inactividad() -> timedelta:
    return timedelta(minutes=settings.MINUTOS_INACTIVIDAD)


def duracion_maxima() -> timedelta:
    return timedelta(hours=settings.HORAS_SESION_MAXIMA)


def _espera(claves) -> str | None:
    espera = bloqueo.segundos_de_espera(*claves)
    return f"Demasiados intentos. Vuelve a intentarlo en {max(1, espera // 60)} min." if espera else None


# ---------------------------------------------------------------- paso 1: contraseña
def verificar_clave(codigo: str, clave: str, ip: str, user_agent: str) -> tuple[dict | None, str]:
    """({paso, desafio[, secreto, qr]}, "") si la contraseña es correcta; (None, mensaje) si no.
    Con el TOTP en pausa (solo DE) devuelve {paso: "listo", token} con la sesión ya abierta."""
    claves_bloqueo = (f"ip:{ip}", f"codigo:{codigo.lower()}")
    error = _espera(claves_bloqueo)
    if error:
        auditar("login_bloqueado", "demasiados intentos fallidos", ip, codigo=codigo.upper())
        return None, error
    u = Usuario.objects.filter(cod_usuario__iexact=codigo).first()
    # Se verifica siempre (con un hash de relleno si no existe) para no revelar qué códigos existen
    correcta, renovar = verificar(clave, u.des_clave_hash if u else hash_de_relleno())
    if not (u and correcta and u.flg_activo == 1):
        bloqueo.registrar(*claves_bloqueo)
        log.warning("✖ Contraseña fallida en la plataforma para '%s' desde %s", para_log(codigo, 40), ip)
        motivo = "cuenta desactivada" if u and u.flg_activo == 0 else "código o contraseña incorrectos"
        auditar("login_fallido", motivo, ip, codigo=codigo.upper())
        return None, MENSAJE_FALLIDO
    cambios = {}
    if renovar:   # hash de la base anterior o de un algoritmo viejo: se vuelve a guardar con Argon2id
        cambios.update(des_clave_hash=hash_clave(clave), usr_modificacion=u.cod_usuario, fhr_modificacion=ahora())
    if not settings.TOTP_OBLIGATORIO:
        if cambios:
            Usuario.objects.filter(pk=u.pk).update(**cambios)
        bloqueo.limpiar(*claves_bloqueo)
        return {"paso": "listo", "token": _abrir_sesion(u, ip, user_agent, "solo contraseña")}, ""
    respuesta = {"paso": "totp" if u.flg_totp_activo else "configurar",
                 "desafio": signing.dumps({"u": u.id}, salt=SAL_DESAFIO)}
    if not u.flg_totp_activo:   # primera vez: se prepara (o se reutiliza) el secreto y se muestra el QR
        secreto = totp.descifrar(u.des_totp_secreto) or totp.nuevo_secreto()
        cambios.update(des_totp_secreto=totp.cifrar(secreto))
        respuesta.update(secreto=secreto, qr=totp.qr_svg(totp.uri(secreto, u.cod_usuario)))
    if cambios:
        Usuario.objects.filter(pk=u.pk).update(**cambios)
    return respuesta, ""


def _abrir_sesion(u: Usuario, ip: str, user_agent: str, metodo: str) -> str:
    token, t = nuevo_token(), ahora()
    with transaction.atomic():
        Usuario.objects.filter(pk=u.pk).update(fhr_ultimo_acceso=t)
        Sesion.objects.create(cod_token_hash=hash_token(token), usuario=u, cod_ip=ip, des_user_agent=user_agent[:300],
                              fhr_expira=t + _inactividad(), usr_creacion=u.cod_usuario, fhr_creacion=t)
    log.info("✔ Ingreso a la plataforma: %s desde %s", para_log(u.cod_usuario), ip)
    auditar("login_ok", f"ingresó a la plataforma ({metodo})", ip, u)
    return token


# ---------------------------------------------------------------- paso 2: TOTP y sesión
def completar_ingreso(desafio: str, codigo_totp: str, ip: str, user_agent: str) -> tuple[str | None, str]:
    """(token de sesión, "") si el código TOTP es correcto; (None, mensaje) si no."""
    try:
        uid = signing.loads(desafio, salt=SAL_DESAFIO, max_age=VIGENCIA_DESAFIO)["u"]
    except (signing.BadSignature, KeyError, TypeError):
        return None, "El ingreso venció. Vuelve a escribir tu contraseña."
    u = Usuario.objects.filter(pk=uid, flg_activo=1).first()
    if not u:
        return None, MENSAJE_FALLIDO
    claves_bloqueo = (f"ip:{ip}", f"codigo:{u.cod_usuario.lower()}")
    error = _espera(claves_bloqueo)
    if error:
        auditar("login_bloqueado", "demasiados intentos fallidos (TOTP)", ip, u)
        return None, error
    secreto = totp.descifrar(u.des_totp_secreto)
    if not secreto or not totp.verificar(secreto, codigo_totp, u.id):
        bloqueo.registrar(*claves_bloqueo)
        log.warning("✖ Código TOTP fallido para '%s' desde %s", para_log(u.cod_usuario, 40), ip)
        auditar("login_fallido", "código de verificación incorrecto", ip, u)
        return None, "El código de verificación no es correcto."
    bloqueo.limpiar(*claves_bloqueo)
    if not u.flg_totp_activo:
        Usuario.objects.filter(pk=u.pk).update(flg_totp_activo=1, usr_modificacion=u.cod_usuario, fhr_modificacion=ahora())
        auditar("totp_activado", "configuró su verificación en dos pasos", ip, u)
    return _abrir_sesion(u, ip, user_agent, "contraseña + TOTP"), ""


# ---------------------------------------------------------------- sesión
def usuario_de(token: str | None) -> Usuario | None:
    """Dueño de una sesión vigente. Cada uso la extiende por el tiempo de inactividad, sin pasar nunca de la
    duración máxima desde el ingreso."""
    if not token:
        return None
    t = ahora()
    s = (Sesion.objects.select_related("usuario")
         .filter(cod_token_hash=hash_token(token), flg_activo=1, fhr_expira__gt=t, usuario__flg_activo=1)
         .first())
    if not s:
        return None
    nueva = min(t + _inactividad(), s.fhr_creacion + duracion_maxima())
    Sesion.objects.filter(pk=s.pk).update(fhr_expira=nueva)
    return s.usuario


def cerrar_sesion(token: str | None) -> None:
    if token:
        s = Sesion.objects.select_related("usuario").filter(cod_token_hash=hash_token(token), flg_activo=1).first()
        if s:
            Sesion.objects.filter(pk=s.pk).update(flg_activo=0, usr_modificacion=s.usuario.cod_usuario, fhr_modificacion=ahora())


def cambiar_mi_clave(quien: Usuario, actual: str, nueva: str, ip: str, token: str) -> str | None:
    correcta, _ = verificar(actual, quien.des_clave_hash)
    if not correcta:
        return "La contraseña actual no es correcta."
    if actual == nueva:
        return "La nueva contraseña debe ser distinta de la actual."
    error = error_politica(nueva, quien)
    if error:
        return error
    t = ahora()
    with transaction.atomic():
        Usuario.objects.filter(pk=quien.pk).update(des_clave_hash=hash_clave(nueva), flg_debe_cambiar_clave=0,
                                                   usr_modificacion=quien.cod_usuario, fhr_modificacion=t)
        # cierra las demás sesiones abiertas de esta persona (otros equipos)
        (Sesion.objects.filter(usuario=quien, flg_activo=1).exclude(cod_token_hash=hash_token(token))
         .update(flg_activo=0, usr_modificacion=quien.cod_usuario, fhr_modificacion=t))
    auditar("clave_cambiada", "cambió su propia contraseña", ip, quien)
    return None
