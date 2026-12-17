# Propiedad: Asociación Civil Castillo de Chancay
# Ruc: 20601172420
# Desarrollado por: David Coragua
# Versión: V1.0

"""Pruebas del núcleo: datos de demostración."""
import os
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import OperationalError
from django.test import Client, SimpleTestCase, TestCase

from panel.models import Usuario
from portal.models import Visita, Visitante


class DatosDemoTests(TestCase):
    @mock.patch.dict(os.environ, {"DEMO_PASS": "una frase larga y segura 2026"})
    def test_carga_y_no_repite(self):
        call_command("cargar_demo", dias=10, visitantes=30, stdout=open(os.devnull, "w", encoding="utf-8"))
        self.assertEqual(Visitante.objects.count(), 30)
        self.assertGreaterEqual(Visita.objects.count(), 30)
        self.assertEqual(set(Usuario.objects.values_list("cod_usuario", flat=True)), {"CH0001", "CH0002"})
        self.assertTrue(all(c.endswith("@example.com") for c in Visitante.objects.values_list("des_correo", flat=True)))
        with self.assertRaises(CommandError):   # nunca mezcla datos: solo sobre una base vacía
            call_command("cargar_demo", dias=10, visitantes=30, stdout=open(os.devnull, "w", encoding="utf-8"))


class PantallaDeCaidaTests(SimpleTestCase):
    def test_pagina_inexistente(self):
        r = Client().get("/admin/no-existe")
        self.assertContains(r, "El puente levadizo está alzado", status_code=404)

    def test_base_de_datos_caida(self):
        c = Client()
        c.cookies["castillo_admin"] = "x"
        with mock.patch("panel.autenticacion.usuario_de", side_effect=OperationalError("host=secreto")):
            pagina, api = c.get("/admin/"), c.get("/admin/api/yo")
        self.assertContains(pagina, "Las puertas del castillo se trabaron", status_code=503)
        self.assertNotContains(pagina, "secreto", status_code=503)   # A10: sin detalles técnicos
        self.assertEqual((api.status_code, api.json()["ok"]), (503, False))

    def test_wifi_no_menciona_la_plataforma(self):
        with mock.patch("portal.views.render", side_effect=OperationalError()):
            r = Client().get("/", **{"castillo.modo": "portal"})
        self.assertContains(r, "El Rey Invita", status_code=503)
        self.assertNotContains(r, "/admin", status_code=503)

    def test_service_worker(self):
        r = Client().get("/admin/sw.js")
        self.assertEqual(r["Content-Type"], "text/javascript; charset=utf-8")
        self.assertContains(r, "castillo-caida-")
