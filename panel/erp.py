# Propiedad: Asociación Civil Castillo de Chancay
# Ruc: 20601172420
# Desarrollado por: David Coragua
# Versión: V1.0

"""Dashboard de Redes y Telecomunicaciones dentro del ERP (Tecnología › Redes y Telecomunicaciones).

Lo pide el servidor del ERP, no el navegador, con un pase que firma apps/nucleo/pase.py del ERP: base64url(JSON).HMAC-SHA256.
  · La clave (PASE_ERP_CLAVE) la comparten solo los dos sistemas. Vacía, esta puerta está cerrada.
  · El pase es para este sistema y este uso, vence en 30 segundos y sirve una sola vez.
  · Demuestra la identidad, no da permisos: la persona debe tener cuenta activa aquí (ASVS V8 · EST-DAT-001 A01).
  · Solo entrega totales y datos de antenas: ningún nombre, documento ni contacto de visitantes (Ley N.° 29733).
"""
from __future__ import annotations

import base64
import calendar
import hashlib
import hmac
import json
import threading
import time
from datetime import date, datetime

from django.conf import settings

from . import metricas
from .models import Usuario

SISTEMA = "redes"
NO_VALIDO = "El pase del ERP no es válido o venció. Vuelve a intentarlo."
_usados: dict[str, float] = {}   # huella del pase → cuándo vence
_lock = threading.Lock()


def leer_pase(pase) -> dict | None:
    """Datos del pase si la firma, el destino, el uso y la vigencia son correctos y no se usó antes."""
    if not settings.PASE_ERP_CLAVE or not isinstance(pase, str) or not pase.isascii() or len(pase) > 2000:
        return None
    cuerpo, _, firma = pase.partition(".")
    esperada = hmac.new(settings.PASE_ERP_CLAVE.encode(), cuerpo.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(esperada, firma):
        return None
    ahora = time.time()
    try:
        d = json.loads(base64.urlsafe_b64decode(cuerpo))
        if d["sistema"] != SISTEMA or d["uso"] != "consulta" or not ahora <= d["vence"] <= ahora + 60 or not isinstance(d["codigo"], str):
            return None
        unico = str(d["unico"])
    except (ValueError, KeyError, TypeError):
        return None
    with _lock:
        for k in [k for k, vence in _usados.items() if vence < ahora]:
            del _usados[k]
        if unico in _usados:
            return None
        _usados[unico] = d["vence"]
    return d


def usuario_del_pase(pase) -> tuple[Usuario | None, str]:
    d = leer_pase(pase)
    if not d:
        return None, NO_VALIDO
    u = Usuario.objects.filter(cod_usuario=d["codigo"].strip().upper(), flg_activo=1).first()
    return (u, "") if u else (None, f"Tu código {d['codigo'][:30]} no tiene una cuenta activa en Redes y Telecomunicaciones. Pídela a Soporte.")


def periodo(anio, mes) -> tuple[str, str]:
    """El mes pedido, o el año completo si mes es 0 o vacío. Nunca pasa de hoy, para comparar días iguales."""
    hoy = datetime.now(metricas.LIMA).date()
    try:
        a, m = int(anio or hoy.year), int(mes or 0)
    except (TypeError, ValueError):
        a, m = hoy.year, hoy.month
    if not 2020 <= a <= hoy.year or not 0 <= m <= 12:
        a, m = hoy.year, hoy.month
    desde = date(a, m or 1, 1)
    hasta = date(a, m or 12, calendar.monthrange(a, m or 12)[1])
    return desde.isoformat(), (min(hasta, hoy) if desde <= hoy else hasta).isoformat()


def tablero(anio, mes) -> dict:
    d, h = periodo(anio, mes)
    resumen = metricas.resumen(d, h)
    del resumen["recientes"]   # nombres de visitantes: no salen de este sistema
    campos = ("nombre", "mac", "zona", "visitas", "previo", "clientes", "nuevos", "participacion", "horaPico", "ultima")
    antenas = [{k: a[k] for k in campos} for a in metricas.antenas(d, h)["antenas"]]
    return {"ok": True, "demo": settings.ENTORNO != "PR", "resumen": resumen, "antenas": antenas}
