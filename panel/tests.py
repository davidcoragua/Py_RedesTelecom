# Propiedad: Asociación Civil Castillo de Chancay
# Ruc: 20601172420
# Desarrollado por: David Coragua
# Versión: V1.0

"""Pruebas de la Plataforma de Redes y Telecomunicaciones: ingreso, sesiones, permisos, CSRF y datos."""
import base64
import hashlib
import hmac
import json
import secrets
import subprocess
import sys
import time

import pyotp
from django.conf import settings
from django.test import Client, TestCase, override_settings

from nucleo.bd import tabla, valor

from . import autenticacion, totp
from .models import Auditoria, Sesion, Usuario
from .usuarios import crear_o_actualizar

CLAVE = "una frase larga y segura 2026"


class PlataformaTests(TestCase):
    def setUp(self):
        autenticacion.bloqueo.limpiar("ip:127.0.0.1", "codigo:ch0001", "codigo:ch0002")
        totp._usados.clear()
        crear_o_actualizar("CH0001", CLAVE, "Rosa Soporte", "soporte")
        crear_o_actualizar("CH0002", CLAVE, "Luis Comercial", "comercial")
        self.c = Client(enforce_csrf_checks=True)

    # -------------------------------------------------------- utilidades
    def csrf(self, cliente=None):
        cliente = cliente or self.c
        cliente.get("/admin/login")
        return cliente.cookies["castillo_csrf"].value

    def post(self, ruta, datos, cliente=None, token=True):
        cliente = cliente or self.c
        cabeceras = {"HTTP_X_CSRFTOKEN": self.csrf(cliente)} if token else {}
        return cliente.post(ruta, json.dumps(datos), content_type="application/json", **cabeceras)

    def codigo_totp(self, codigo="CH0001"):
        u = Usuario.objects.get(cod_usuario=codigo)
        return pyotp.TOTP(totp.descifrar(u.des_totp_secreto)).now()

    def ingresar(self, codigo="CH0001", cliente=None):
        """Ingreso nivel 3: contraseña y luego el código TOTP de la app de autenticación."""
        paso = self.post("/admin/api/login", {"usuario": codigo, "clave": CLAVE}, cliente)
        self.assertEqual(paso.status_code, 200, paso.content)
        totp._usados.clear()   # cada prueba simula un ingreso en su propio periodo de 30 s
        r = self.post("/admin/api/login-totp", {"desafio": paso.json()["desafio"], "codigo": self.codigo_totp(codigo)}, cliente)
        self.assertEqual(r.status_code, 200, r.content)
        return r

    # -------------------------------------------------------- ingreso y sesión
    def test_ingreso_y_cookie_segura(self):
        r = self.ingresar()
        cookie = r.cookies["castillo_admin"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual((cookie["samesite"], cookie["path"]), ("Strict", "/admin"))
        self.assertEqual(self.c.get("/admin/api/yo").json()["usuario"], "CH0001")
        self.assertTrue(Auditoria.objects.filter(cod_accion="login_ok").exists())

    def test_totp_obligatorio(self):
        paso = self.post("/admin/api/login", {"usuario": "CH0001", "clave": CLAVE}).json()
        self.assertEqual(paso["paso"], "configurar")             # primera vez: muestra el QR
        self.assertTrue(paso["qr"].startswith("data:image/svg+xml"))
        self.assertNotIn("castillo_admin", self.c.cookies)          # la contraseña sola no abre sesión
        self.assertEqual(self.c.get("/admin/api/yo").status_code, 401)
        u = Usuario.objects.get(cod_usuario="CH0001")
        self.assertNotIn(paso["secreto"], u.des_totp_secreto)        # el secreto se guarda cifrado
        malo = self.post("/admin/api/login-totp", {"desafio": paso["desafio"], "codigo": "000000"})
        self.assertEqual(malo.status_code, 401)
        bueno = pyotp.TOTP(paso["secreto"]).now()
        self.assertEqual(self.post("/admin/api/login-totp", {"desafio": paso["desafio"], "codigo": bueno}).status_code, 200)
        self.assertEqual(Usuario.objects.get(cod_usuario="CH0001").flg_totp_activo, 1)
        # el mismo código no sirve dos veces (repetición)
        otro = Client(enforce_csrf_checks=True)
        paso2 = self.post("/admin/api/login", {"usuario": "CH0001", "clave": CLAVE}, otro).json()
        self.assertEqual(paso2["paso"], "totp")
        self.assertNotIn("secreto", paso2)                           # ya configurado: no se vuelve a mostrar
        self.assertEqual(self.post("/admin/api/login-totp", {"desafio": paso2["desafio"], "codigo": bueno}, otro).status_code, 401)

    @override_settings(TOTP_OBLIGATORIO=False)
    def test_totp_en_pausa(self):
        self.assertEqual(self.post("/admin/api/login", {"usuario": "CH0001", "clave": "otra clave cualquiera"}).status_code, 401)
        r = self.post("/admin/api/login", {"usuario": "CH0001", "clave": CLAVE})
        self.assertEqual(r.json(), {"ok": True, "paso": "listo"})            # el token solo viaja en la cookie
        self.assertTrue(r.cookies["castillo_admin"]["httponly"])
        self.assertEqual(self.c.get("/admin/api/yo").json()["usuario"], "CH0001")

    def test_totp_solo_se_pausa_en_desarrollo(self):
        codigo = "import os; os.environ.update(ENTORNO='{}', TOTP_OBLIGATORIO='false'); from config import settings; print(settings.TOTP_OBLIGATORIO)"
        for entorno, esperado in (("DE", "False"), ("QA", "True"), ("PR", "True")):
            r = subprocess.run([sys.executable, "-c", codigo.format(entorno)], capture_output=True, text=True, cwd=settings.BASE_DIR)
            self.assertEqual(r.stdout.strip(), esperado, r.stderr)

    def test_desafio_alterado(self):
        r = self.post("/admin/api/login-totp", {"desafio": "falso:abc", "codigo": "123456"})
        self.assertEqual(r.status_code, 401)

    def test_soporte_reinicia_totp(self):
        self.ingresar("CH0002", Client(enforce_csrf_checks=True))
        self.ingresar()
        comercial = Usuario.objects.get(cod_usuario="CH0002")
        self.assertEqual(self.post(f"/admin/api/usuarios/{comercial.id}", {"totp": False}).status_code, 200)
        comercial.refresh_from_db()
        self.assertEqual((comercial.flg_totp_activo, comercial.des_totp_secreto), (0, None))

    def test_hash_argon2id(self):
        self.assertTrue(Usuario.objects.get(cod_usuario="CH0001").des_clave_hash.startswith("argon2$argon2id$"))

    def test_mismo_mensaje_y_bloqueo(self):
        malo = self.post("/admin/api/login", {"usuario": "CH0001", "clave": "otra clave cualquiera"}).json()["error"]
        inexistente = self.post("/admin/api/login", {"usuario": "CH9999", "clave": "otra clave cualquiera"}).json()["error"]
        self.assertEqual(malo, inexistente)
        for _ in range(4):
            self.post("/admin/api/login", {"usuario": "CH0001", "clave": "otra clave cualquiera"})
        self.assertEqual(self.post("/admin/api/login", {"usuario": "CH0001", "clave": CLAVE}).status_code, 429)

    def test_csrf_obligatorio(self):
        r = self.post("/admin/api/login", {"usuario": "CH0001", "clave": CLAVE}, token=False)
        self.assertEqual(r.status_code, 403)

    def test_cerrar_sesion_es_logico(self):
        self.ingresar()
        self.post("/admin/api/logout", {})
        self.assertEqual(self.c.get("/admin/api/yo").status_code, 401)
        s = Sesion.objects.get()
        self.assertEqual(s.flg_activo, 0)   # no se borra: queda con FLG_ACTIVO = 0

    def test_sin_sesion(self):
        for ruta in ("/admin/api/dashboard", "/admin/api/clientes", "/admin/exportar.xlsx"):
            self.assertEqual(Client().get(ruta).status_code, 401, ruta)
        self.assertRedirects(Client().get("/admin/"), "/admin/login", fetch_redirect_response=False)

    def test_migra_hash_anterior(self):
        sal = secrets.token_bytes(16)
        legado = f"pbkdf2_sha256$1000${sal.hex()}${hashlib.pbkdf2_hmac('sha256', CLAVE.encode(), sal, 1000).hex()}"
        Usuario.objects.filter(cod_usuario="CH0001").update(des_clave_hash=legado)
        self.ingresar()
        self.assertTrue(Usuario.objects.get(cod_usuario="CH0001").des_clave_hash.startswith("argon2$"))

    # -------------------------------------------------------- permisos
    def test_comercial_no_cambia_ni_ve_usuarios(self):
        self.ingresar("CH0002")
        self.assertEqual(self.c.get("/admin/api/usuarios").status_code, 403)
        r = self.post("/admin/api/antenas", {"mac": "f0:9f:c2:00:00:09", "nombre": "Prueba"})
        self.assertEqual(r.status_code, 403)
        self.assertTrue(Auditoria.objects.filter(cod_accion="acceso_denegado").exists())
        self.assertEqual(self.c.get("/admin/api/dashboard").status_code, 200)

    def test_clave_temporal_solo_permite_cambiarla(self):
        Usuario.objects.filter(cod_usuario="CH0002").update(flg_debe_cambiar_clave=1)
        self.ingresar("CH0002")
        self.assertEqual(self.c.get("/admin/api/dashboard").status_code, 403)
        r = self.post("/admin/api/mi-clave", {"actual": CLAVE, "nueva": "otra frase distinta y larga"})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(self.c.get("/admin/api/dashboard").status_code, 200)

    # -------------------------------------------------------- cuentas
    def test_politica_y_codigos_genericos(self):
        self.ingresar()
        malos = [({"usuario": "ADMIN", "nombre": "Cuenta Genérica", "rol": "soporte", "clave": CLAVE}, "genéricas"),
                 ({"usuario": "CH0100", "nombre": "Ana Torres", "rol": "soporte", "clave": "123456789012"}, "números"),
                 ({"usuario": "CH0100", "nombre": "Ana Torres", "rol": "soporte", "clave": "corta"}, "12 caracteres")]
        for datos, texto in malos:
            r = self.post("/admin/api/usuarios", datos)
            self.assertEqual(r.status_code, 400)
            self.assertIn(texto, r.json()["error"])
        r = self.post("/admin/api/usuarios", {"usuario": "ch0100", "nombre": "Ana Torres", "rol": "comercial", "clave": CLAVE})
        self.assertEqual(r.status_code, 200, r.content)
        nueva = Usuario.objects.get(cod_usuario="CH0100")
        self.assertEqual((nueva.flg_debe_cambiar_clave, nueva.usr_creacion), (1, "CH0001"))

    def test_siempre_queda_un_soporte(self):
        self.ingresar()
        yo = Usuario.objects.get(cod_usuario="CH0001")
        r = self.post(f"/admin/api/usuarios/{yo.id}", {"activo": False})
        self.assertEqual(r.status_code, 400)

    # -------------------------------------------------------- datos
    def test_antena_y_excel(self):
        self.ingresar()
        r = self.post("/admin/api/antenas", {"mac": "F0-9F-C2-00-00-09", "nombre": "Perla", "zona": "Hotel"})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(valor(f"SELECT NOM_PUNTO_ACCESO FROM {tabla('PUNTO_ACCESO')} WHERE COD_MAC = ?",
                               ("f0:9f:c2:00:00:09",)), "Perla")
        r = self.c.get("/admin/exportar.xlsx?desde=2026-01-01&hasta=2026-01-31")
        self.assertEqual(r.status_code, 200)
        self.assertIn("CHBD015_RYT_Visitas_2026-01-01_a_2026-01-31.xlsx", r["Content-Disposition"])
        self.assertTrue(r.content.startswith(b"PK"))

    def test_nombres_del_estandar(self):
        self.assertEqual(tabla("VISITA"), "TB_DE_CHBD015_VISITA")
        self.assertEqual(Usuario._meta.db_table, "TB_DE_CHBD015_USUARIO")

    # -------------------------------------------------------- tablero dentro del ERP
    def pase(self, clave="clave-de-prueba", **cambios):
        d = {"uso": "consulta", "codigo": "CH0002", "ip": "10.0.0.5", "sistema": "redes", "vence": int(time.time()) + 30,
             "unico": secrets.token_urlsafe(18), **cambios}
        cuerpo = base64.urlsafe_b64encode(json.dumps(d).encode()).decode()
        return cuerpo + "." + hmac.new(clave.encode(), cuerpo.encode(), hashlib.sha256).hexdigest()

    def pedir_tablero(self, pase, **datos):
        return Client().post("/redes/api/v1/erp/tablero", json.dumps({"pase": pase, **datos}), content_type="application/json")

    def test_tablero_erp_cerrado_sin_clave(self):
        self.assertEqual(self.pedir_tablero(self.pase(clave="")).status_code, 403)

    @override_settings(PASE_ERP_CLAVE="clave-de-prueba")
    def test_tablero_erp(self):
        pase = self.pase()
        r = self.pedir_tablero(pase, anio="2026", mes="3")
        self.assertEqual(r.status_code, 200, r.content)
        d = r.json()
        self.assertEqual((d["resumen"]["rango"]["desde"], d["resumen"]["rango"]["hasta"]), ("2026-03-01", "2026-03-31"))
        self.assertNotIn("recientes", d["resumen"])                         # sin nombres de visitantes
        self.assertEqual(self.pedir_tablero(pase).status_code, 403)          # un pase sirve una sola vez
        for malo in (self.pase(clave="otra"), self.pase(vence=int(time.time()) - 1), self.pase(sistema="finanzas"),
                     self.pase(uso="ingreso"), self.pase(codigo="CH9999"), None, "x.y", "ñ"):
            self.assertEqual(self.pedir_tablero(malo).status_code, 403, malo)
        Usuario.objects.filter(cod_usuario="CH0002").update(flg_activo=0)
        self.assertEqual(self.pedir_tablero(self.pase()).status_code, 403)
