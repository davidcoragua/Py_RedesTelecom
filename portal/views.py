# Propiedad: Asociación Civil Castillo de Chancay
# Ruc: 20601172420
# Desarrollado por: David Coragua
# Versión: V1.0

"""Vistas del portal WiFi: la pantalla del visitante (React) y la API de registro (Django REST Framework)."""
from __future__ import annotations

from django.http import HttpResponseNotFound
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from nucleo import vistas
from nucleo.seguridad import ip_cliente, leer_json

from . import registro as servicio


@require_GET
def pagina(request, sitio: str | None = None):
    """UniFi envía al visitante a /guest/s/<sitio>/?id=<mac>&ap=<antena>&ssid=...; cualquier otra dirección también
    muestra el portal (los celulares prueban varias para detectar el portal cautivo)."""
    if sitio is not None and not request.path.endswith("/"):
        consulta = request.META.get("QUERY_STRING", "")
        return redirect(request.path + "/" + ("?" + consulta if consulta else ""))
    return render(request, "portal/index.html")


def no_encontrado(request, *args):
    """Una foto que no existe (o /admin en el puerto del WiFi) no devuelve el portal entero."""
    if request.META.get("castillo.modo") != "portal" and request.path.startswith("/admin"):
        return vistas.no_encontrado(request)   # portal y plataforma en un mismo puerto: la página del castillo
    return HttpResponseNotFound()


# API con Django REST Framework, sin autenticación ni token CSRF a propósito: el visitante no tiene sesión ni cuenta
# que suplantar, y los mini-navegadores de portal cautivo de algunos celulares bloquean cookies. En su lugar: solo
# JSON, tamaño máximo y límite de intentos por IP.
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def registrar(request):
    datos = leer_json(request._request, maximo=16 * 1024)
    if datos is None:
        return Response({"ok": False, "error": "Solicitud inválida."}, status=400)
    estado, respuesta = servicio.registrar(datos, ip_cliente(request), request.headers.get("User-Agent", ""))
    return Response(respuesta, status=estado)
