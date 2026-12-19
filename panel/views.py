# Propiedad: Asociación Civil Castillo de Chancay
# Ruc: 20601172420
# Desarrollado por: David Coragua
# Versión: V1.0

"""Plataforma de Redes y Telecomunicaciones (/admin/...): páginas de la interfaz React, API JSON (Django REST
Framework) y Excel.

Control de acceso (ASVS 5.0 V8 · EST-DAT-001 A01): toda la API exige sesión (ingreso nivel 3: contraseña + TOTP);
las acciones de cambio solo el rol Soporte; con contraseña temporal solo se puede cambiarla.
"""
from __future__ import annotations

import hashlib

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from nucleo.seguridad import ip_cliente
from nucleo.vistas import pagina_caida

from . import autenticacion, erp, metricas, usuarios
from .api import COOKIE, ClaveDefinitiva, ConSesion, EsSoporte, SesionCastillo
from .models import ROLES

TIPO_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
SOPORTE = [ConSesion, ClaveDefinitiva, EsSoporte]


def _ok(error: str | None = None):
    return Response({"ok": False, "error": error}, status=400) if error else Response({"ok": True})


def _texto(datos, clave: str, largo: int = 200) -> str:
    return str(datos.get(clave, "") if isinstance(datos, dict) else "")[:largo]


# ---------------------------------------------------------------- páginas (interfaz React)
@require_GET
@ensure_csrf_cookie
def inicio(request):
    if not autenticacion.usuario_de(request.COOKIES.get(COOKIE)):
        return redirect("panel:login")
    return render(request, "panel/panel.html", {"ERP_PUERTO": str(settings.ERP_PUERTO)})


@require_GET
@ensure_csrf_cookie
def pagina_login(request):
    if autenticacion.usuario_de(request.COOKIES.get(COOKIE)):
        return redirect("panel:inicio")
    return render(request, "panel/login.html")


@require_GET
def caida(request):
    """Página del castillo que el navegador guarda para cuando el servidor no responda."""
    return HttpResponse(pagina_caida())


@require_GET
def service_worker(request):
    """Muestra esa página si se abre /admin con el servidor apagado (necesita HTTPS o localhost)."""
    version = hashlib.sha256(pagina_caida().encode()).hexdigest()[:12]
    return render(request, "panel/sw.js", {"version": version}, content_type="text/javascript; charset=utf-8")


# ---------------------------------------------------------------- ingreso nivel 3 (sin sesión: CSRF de Django)
def _exigir_csrf(request):
    from .api import _Csrf

    return _Csrf(lambda r: None).process_view(request._request, None, (), {})


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def login(request):
    """Paso 1: código + contraseña → desafío para el código TOTP (o QR para configurarlo la primera vez)."""
    if _exigir_csrf(request):
        return Response({"ok": False, "error": "Solicitud no permitida. Recarga la página e inténtalo de nuevo."}, status=403)
    codigo, clave = _texto(request.data, "usuario", 60).strip(), _texto(request.data, "clave")
    if not codigo or not clave:
        return Response({"ok": False, "error": "Ingresa tu usuario y contraseña."}, status=400)
    paso, error = autenticacion.verificar_clave(codigo, clave, ip_cliente(request), request.headers.get("User-Agent", ""))
    if not paso:
        return Response({"ok": False, "error": error}, status=429 if "intentos" in error else 401)
    if token := paso.pop("token", None):   # TOTP en pausa (solo DE): la sesión ya está abierta
        return _con_sesion(request, token, paso)
    return Response({"ok": True, **paso})


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def login_totp(request):
    """Paso 2: código TOTP de 6 dígitos → sesión."""
    if _exigir_csrf(request):
        return Response({"ok": False, "error": "Solicitud no permitida. Recarga la página e inténtalo de nuevo."}, status=403)
    token, error = autenticacion.completar_ingreso(_texto(request.data, "desafio", 500), _texto(request.data, "codigo", 10),
                                                   ip_cliente(request), request.headers.get("User-Agent", ""))
    if not token:
        return Response({"ok": False, "error": error}, status=429 if "intentos" in error else 401)
    return _con_sesion(request, token)


def _con_sesion(request, token: str, datos: dict | None = None):
    respuesta = Response({"ok": True, **(datos or {})})
    respuesta.set_cookie(COOKIE, token, max_age=int(autenticacion.duracion_maxima().total_seconds()), path="/admin",
                         httponly=True, samesite="Strict", secure=request.is_secure())
    return respuesta


@api_view(["POST"])
@authentication_classes([SesionCastillo])
@permission_classes([AllowAny])
def logout(request):
    autenticacion.cerrar_sesion(request.COOKIES.get(COOKIE))
    respuesta = Response({"ok": True})
    respuesta.delete_cookie(COOKIE, path="/admin", samesite="Strict")
    return respuesta


@api_view(["GET"])
@permission_classes([ConSesion])
def yo(request):
    u = request.user
    return Response({"ok": True, "usuario": u.cod_usuario, "nombre": u.nom_usuario, "rol": u.cod_rol,
                     "area": ROLES.get(u.cod_rol, ""), "debeCambiar": bool(u.flg_debe_cambiar_clave)})


@api_view(["POST"])
@permission_classes([ConSesion])
def mi_clave(request):
    return _ok(autenticacion.cambiar_mi_clave(request.user, _texto(request.data, "actual"), _texto(request.data, "nueva"),
                                              ip_cliente(request), request.COOKIES.get(COOKIE)))


# ---------------------------------------------------------------- datos
@api_view(["GET"])
def dashboard(request):
    return Response(metricas.resumen(*metricas.rango_fechas(request.query_params)))


@api_view(["GET"])
def clientes(request):
    return Response(metricas.clientes(request.query_params))


@api_view(["GET"])
def cliente(request, cid: int):
    datos = metricas.cliente(cid)
    return Response(datos) if datos else Response({"ok": False, "error": "Cliente no encontrado"}, status=404)


@api_view(["GET", "POST"])
def antenas(request):
    if request.method == "GET":
        return Response(metricas.antenas(*metricas.rango_fechas(request.query_params)))
    if not EsSoporte().has_permission(request, None):
        return Response({"ok": False, "error": EsSoporte.message}, status=403)
    d = request.data
    return _ok(metricas.guardar_antena(_texto(d, "mac", 20), _texto(d, "nombre", 60), _texto(d, "zona", 60),
                                       request.user, ip_cliente(request)))


@api_view(["GET"])
@permission_classes(SOPORTE)
def auditoria(request):
    return Response({"eventos": usuarios.ultimos_eventos()})


@api_view(["GET", "POST"])
@permission_classes(SOPORTE)
def lista_usuarios(request):
    if request.method == "GET":
        return Response({"usuarios": usuarios.listar(), "areas": ROLES, "yo": request.user.id})
    d = request.data
    return _ok(usuarios.crear(request.user, _texto(d, "usuario", 30), _texto(d, "nombre", 80), _texto(d, "rol", 20),
                              _texto(d, "clave"), ip_cliente(request)))


@api_view(["POST"])
@permission_classes(SOPORTE)
def usuario(request, uid: int):
    datos = {k: v for k, v in (request.data if isinstance(request.data, dict) else {}).items()
             if k in ("nombre", "rol", "activo", "clave", "totp")}
    return _ok(usuarios.actualizar(request.user, uid, datos, ip_cliente(request)))


@api_view(["GET"])
def exportar(request):
    from .exportacion import libro_visitas

    d, h = metricas.rango_fechas(request.query_params)
    libro = libro_visitas(d, h, request.user.nom_usuario)
    usuarios.auditar("exportacion", f"Excel de visitas {d} a {h}", ip_cliente(request), request.user)
    respuesta = HttpResponse(libro, content_type=TIPO_XLSX)
    respuesta["Content-Disposition"] = f'attachment; filename="{settings.NOMBRE_BD}_Visitas_{d}_a_{h}.xlsx"'
    return respuesta


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def tablero_erp(request):
    """Dashboard para el ERP. Lo llama su servidor: la autenticación es la firma del pase (panel/erp.py)."""
    datos = request.data if isinstance(request.data, dict) else {}
    quien, error = erp.usuario_del_pase(datos.get("pase"))
    if not quien:
        return Response({"ok": False, "error": error}, status=403)
    return Response(erp.tablero(datos.get("anio"), datos.get("mes")))
