# Propiedad: Asociación Civil Castillo de Chancay
# Ruc: 20601172420
# Desarrollado por: David Coragua
# Versión: V1.0

"""Respuestas de error genéricas (EST-DAT-001 A10: sin mostrar SQL, rutas ni estructura · ASVS V16.5).

La API recibe JSON; las páginas, el castillo con sus personajes (nucleo/castillo.html).
"""
from __future__ import annotations

from django.http import HttpResponse, JsonResponse
from django.template.loader import render_to_string

CAIDA = ("Las puertas del castillo se trabaron",
         "El herrero ya repara la reja y el Rey vigila la obra. La plataforma volverá en unos momentos: "
         "esta página lo intenta sola cada pocos segundos.")


def _es_api(request) -> bool:
    return "/api/" in request.path or request.path.endswith(".xlsx")


def pagina_castillo(codigo: int, titulo: str, mensaje: str, es_portal: bool = False, reintentar: bool = False) -> str:
    return render_to_string("nucleo/castillo.html", {
        "codigo": codigo, "titulo": titulo, "mensaje": mensaje, "es_portal": es_portal, "reintentar": reintentar,
        "ceja": f"Error {codigo} · " + ("El Rey Invita" if es_portal else "Redes y Telecomunicaciones")})


def pagina_caida() -> str:
    """La que guarda el navegador para mostrarla cuando el servidor no responde."""
    return pagina_castillo(503, *CAIDA, reintentar=True)


def _respuesta(request, estado: int, error: str, titulo: str, mensaje: str, reintentar: bool = False):
    if _es_api(request):
        return JsonResponse({"ok": False, "error": error}, status=estado)
    # En el puerto del WiFi no se menciona la plataforma
    es_portal = request.META.get("castillo.modo") == "portal" or not request.path.startswith("/admin")
    if es_portal:
        mensaje = mensaje.replace("La plataforma volverá", "El WiFi volverá")
    return HttpResponse(pagina_castillo(estado, titulo, mensaje, es_portal, reintentar), status=estado)


def csrf_rechazado(request, reason=""):
    return _respuesta(request, 403, "Solicitud no permitida. Recarga la página e inténtalo de nuevo.",
                      "El guardia no reconoce tu sello", "Por seguridad no pudimos aceptar la solicitud. Vuelve al inicio e inténtalo de nuevo.")


def no_encontrado(request, exception=None):
    return _respuesta(request, 404, "No encontrado.", "El puente levadizo está alzado",
                      "Recorrimos cada torre, pasadizo y salón del castillo, pero esta página no está en el reino. "
                      "Puede que haya cambiado de lugar o que el enlace esté incompleto.")


def error_interno(request):
    return _respuesta(request, 500, "Error interno. Inténtalo de nuevo en unos segundos.", *CAIDA, reintentar=True)


def servicio_caido(request):
    """La base de datos no responde (nucleo.middleware.BaseDeDatosCaida)."""
    return _respuesta(request, 503, "La plataforma no está disponible. Inténtalo en unos momentos.", *CAIDA, reintentar=True)


def prohibido(request, exception=None):
    return _respuesta(request, 403, "Solicitud no permitida.", "El guardia no te deja pasar",
                      "Esta puerta del castillo está reservada. Si necesitas entrar, pide acceso al área de Soporte.")


def solicitud_invalida(request, exception=None):
    return _respuesta(request, 400, "Solicitud inválida.", "El mensajero trajo un pergamino ilegible",
                      "No pudimos entender la solicitud. Vuelve al inicio e inténtalo de nuevo.")
