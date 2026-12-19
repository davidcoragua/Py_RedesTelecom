# Propiedad: Asociación Civil Castillo de Chancay
# Ruc: 20601172420
# Desarrollado por: David Coragua
# Versión: V1.0

"""python manage.py cargar_demo [--dias 90] [--visitantes 450]

Llena una base VACÍA del entorno DE (desarrollo) con datos ficticios para probar y capacitar:
antenas del castillo, visitantes, dispositivos, visitas, consentimientos y dos cuentas de prueba.

  · Solo funciona con ENTORNO=DE: el estándar EST-DAT-001 (sección 10) prohíbe datos reales en desarrollo y
    datos ficticios en producción.
  · Los nombres, documentos, correos y celulares son inventados (correo @example.com, reservado para pruebas).
  · Cuentas: CH0347 (Soporte) y CH0002 (Comercial), con la contraseña de DEMO_PASS o ADMIN_PASS del .env.
  · Siempre genera los mismos datos (semilla fija), así las capacitaciones y pruebas se pueden repetir.
"""
from __future__ import annotations

import os
import random
from datetime import datetime, timedelta, timezone, UTC
from types import SimpleNamespace

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from nucleo.bd import verificar_esquema
from panel.claves import error_politica
from panel.models import Usuario
from panel.usuarios import auditar, crear_o_actualizar
from portal.models import Consentimiento, Dispositivo, PuntoAcceso, Visita, Visitante

LIMA = timezone(timedelta(hours=-5))
USUARIO_DEMO = "DEMO"

ANTENAS = [("Explanada", "Exteriores", 30), ("Piscina Norte", "Piscinas", 22), ("Patio de Comidas", "Restaurantes", 16),
           ("Hotel Camelot", "Hotel", 14), ("Piscina Sur", "Piscinas", 10), ("Juegos Infantiles", "Exteriores", 6),
           ("Museo", "Interiores", 5)]
NOMBRES = ["Rosa", "Luis", "Carmen", "José", "María", "Jorge", "Ana", "Carlos", "Lucía", "Miguel", "Elena", "Diego",
           "Sofía", "Andrés", "Valeria", "Renato", "Camila", "Franco", "Ximena", "Nicolás", "Paola", "Bruno", "Milagros",
           "Joaquín", "Gianella", "Mateo", "Fiorella", "Adrián", "Daniela", "Sebastián", "Alessandra", "Rodrigo"]
APELLIDOS = ["Quispe", "Flores", "Sánchez", "Rojas", "García", "Huamán", "Mendoza", "Torres", "Ramírez", "Vega",
             "Castillo", "Chávez", "Morales", "Navarro", "Paredes", "Salazar", "Campos", "Aguilar", "Ríos", "León",
             "Silva", "Reyes", "Guerrero", "Cárdenas", "Herrera", "Medina", "Ortiz", "Valdivia"]
LOCALES = [("Chancay", 30), ("Huaral", 22), ("Lima", 26), ("Huacho", 14)]
REGIONES = [("Ica", 6), ("Cusco", 5), ("Arequipa", 5), ("Lambayeque", 4), ("Callao", 4), ("La Libertad", 3),
            ("Junín", 3), ("Lima Provincias", 3), ("Piura", 2)]
PAISES = [("Chile", 4), ("Argentina", 3), ("Colombia", 3), ("España", 2), ("Brasil", 2), ("México", 2),
          ("Estados Unidos", 2), ("Ecuador", 2)]
SISTEMAS = [("Mozilla/5.0 (Linux; Android 14; SM-A546E) AppleWebKit/537.36 Chrome/131.0 Mobile Safari/537.36", 46),
            ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 Version/18.1 Mobile Safari", 30),
            ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36", 16),
            ("Mozilla/5.0 (Macintosh; Intel Mac OS X 14_6) AppleWebKit/605.1.15 Version/18.0 Safari", 5),
            ("Mozilla/5.0 (X11; CrOS x86_64 16002.51.0) AppleWebKit/537.36 Chrome/131.0 Safari/537.36", 3)]
HORAS = [(h, p) for h, p in zip(range(8, 23), (1, 2, 5, 6, 9, 12, 13, 15, 13, 9, 7, 5, 3, 1, 1))]   # el parque abre de 9 a 22


def _elegir(rnd: random.Random, opciones):
    valores, pesos = zip(*opciones)
    return rnd.choices(valores, pesos)[0]


def _iso(dt: datetime) -> datetime:
    return dt.astimezone(UTC)


def _mac(rnd: random.Random, prefijo: str = "") -> str:
    partes = prefijo.split(":") if prefijo else []
    while len(partes) < 6:
        partes.append(f"{rnd.randrange(256):02x}")
    return ":".join(partes)


class Command(BaseCommand):
    help = "Carga datos ficticios de demostración en una base vacía del entorno DE."

    def add_arguments(self, parser):
        parser.add_argument("--dias", type=int, default=90, help="Días hacia atrás con visitas (por defecto 90)")
        parser.add_argument("--visitantes", type=int, default=450, help="Cantidad de visitantes (por defecto 450)")

    def handle(self, dias, visitantes, **_):
        if settings.ENTORNO != "DE":
            raise CommandError("Los datos de demostración solo se cargan en el entorno DE (desarrollo).")
        clave = os.environ.get("DEMO_PASS") or os.environ.get("ADMIN_PASS") or ""
        error = error_politica(clave, SimpleNamespace(codigo="CH0347", nombre="Administrador de pruebas")) if clave else "falta la contraseña"
        if error:
            raise CommandError(f"Define DEMO_PASS (o ADMIN_PASS) con una contraseña válida para las cuentas demo: {error}")
        verificar_esquema()
        if Visitante.objects.exists() or Usuario.objects.exists():
            raise CommandError("La base DE ya tiene datos: los datos demo solo se cargan en una base vacía.")

        rnd = random.Random(2026)
        hoy = datetime.now(LIMA).replace(minute=0, second=0, microsecond=0)
        t0 = _iso(datetime.now(UTC))
        with transaction.atomic():
            crear_o_actualizar("CH0347", clave, "Administrador de pruebas", "soporte", quien=USUARIO_DEMO)
            crear_o_actualizar("CH0002", clave, "Comercial de pruebas", "comercial", quien=USUARIO_DEMO)

            antenas = PuntoAcceso.objects.bulk_create([
                PuntoAcceso(cod_mac=f"f0:9f:c2:10:00:{i:02x}", nom_punto_acceso=n, nom_zona=z, cod_sitio="default",
                            usr_creacion=USUARIO_DEMO, fhr_creacion=t0)
                for i, (n, z, _) in enumerate(ANTENAS, start=1)])
            peso_antena = [(a, p) for a, (_, _, p) in zip(antenas, ANTENAS)]

            documentos, personas = set(), []
            for _ in range(visitantes):
                tipo = _elegir(rnd, [("local", 72), ("region", 22), ("pais", 6)])
                lugar = _elegir(rnd, {"local": LOCALES, "region": REGIONES, "pais": PAISES}[tipo])
                doc_tipo = "PAS" if tipo == "pais" and rnd.random() < .7 else ("CE" if tipo == "pais" else "DNI")
                while True:
                    numero = {"DNI": f"{rnd.randrange(10_000_000, 79_999_999)}", "CE": f"{rnd.randrange(10**8, 10**9)}",
                              "PAS": f"{rnd.choice('ABCDEFGHJKLMNPRSTUVXYZ')}{rnd.randrange(10**6, 10**7)}"}[doc_tipo]
                    if (doc_tipo, numero) not in documentos:
                        documentos.add((doc_tipo, numero))
                        break
                nombre, apellido = rnd.choice(NOMBRES), f"{rnd.choice(APELLIDOS)} {rnd.choice(APELLIDOS)}"
                correo = f"{nombre}.{apellido.split()[0]}{rnd.randrange(10, 99)}@example.com"
                correo = correo.lower().translate(str.maketrans("áéíóúñ", "aeioun"))
                visitas = rnd.choices([1, 2, 3, 4, 5, 6], [60, 20, 9, 6, 3, 2])[0]
                personas.append((doc_tipo, numero, nombre, apellido, correo, f"+519{rnd.randrange(10**7, 10**8)}",
                                 tipo, lugar, rnd.random() < .62, visitas))

            # primera visita de cada persona repartida en el periodo, más visitas los fines de semana
            dias_peso = [((hoy - timedelta(days=d)).date(), 2.4 if (hoy - timedelta(days=d)).weekday() >= 5 else 1)
                         for d in range(dias)]
            registros = []
            for p in personas:
                fechas = sorted(_elegir(rnd, dias_peso) for _ in range(p[9]))
                momentos = [datetime(f.year, f.month, f.day, _elegir(rnd, HORAS), rnd.randrange(60), tzinfo=LIMA) for f in fechas]
                registros.append((p, sorted(momentos)))

            Visitante.objects.bulk_create([
                Visitante(cod_tipo_documento=p[0], num_documento=p[1], nom_nombres=p[2], nom_apellidos=p[3],
                          des_correo=p[4], num_celular=p[5], flg_acepta_promociones=int(p[8]), cant_visitas=p[9],
                          usr_creacion=USUARIO_DEMO, fhr_creacion=_iso(m[0]))
                for p, m in registros])
            por_doc = {(v.cod_tipo_documento, v.num_documento): v for v in Visitante.objects.all()}

            dispositivos = Dispositivo.objects.bulk_create([
                Dispositivo(cod_mac=_mac(rnd), visitante=por_doc[(p[0], p[1])], fhr_primera_conexion=_iso(m[0]),
                            fhr_ultima_conexion=_iso(m[-1]), usr_creacion=USUARIO_DEMO, fhr_creacion=_iso(m[0]))
                for p, m in registros])
            sistema = {d.visitante_id: _elegir(rnd, SISTEMAS) for d in dispositivos}

            visitas, consentimientos = [], []
            for (p, momentos), d in zip(registros, Dispositivo.objects.order_by("id")):
                v = por_doc[(p[0], p[1])]
                for m in momentos:
                    visitas.append(Visita(
                        visitante=v, dispositivo=d, punto_acceso=_elegir(rnd, peso_antena), cod_ssid="El Rey Invita",
                        cod_sitio="default", cod_ip=f"10.20.{rnd.randrange(1, 30)}.{rnd.randrange(2, 250)}",
                        des_user_agent=sistema[v.id], cod_tipo_procedencia=p[6], nom_procedencia=p[7],
                        cant_minutos=settings.MINUTOS_INVITADO, est_visita="autorizado" if rnd.random() < .97 else "error",
                        fhr_inicio=_iso(m), fhr_expira=_iso(m + timedelta(minutes=settings.MINUTOS_INVITADO)),
                        usr_creacion=USUARIO_DEMO, fhr_creacion=_iso(m)))
            Visita.objects.bulk_create(visitas, batch_size=500)
            for vi in Visita.objects.select_related("visitante").order_by("id"):
                for tipo, ok in (("terminos", 1), ("promociones", vi.visitante.flg_acepta_promociones)):
                    consentimientos.append(Consentimiento(
                        visitante_id=vi.visitante_id, visita=vi, cod_tipo_consentimiento=tipo, flg_aceptado=ok,
                        cod_version_terminos=settings.VERSION_TERMINOS, cod_ip=vi.cod_ip, fhr_registro=vi.fhr_inicio,
                        usr_creacion=USUARIO_DEMO, fhr_creacion=vi.fhr_inicio))
            Consentimiento.objects.bulk_create(consentimientos, batch_size=500)
            auditar("datos_demo", f"{len(personas)} visitantes y {len(visitas)} visitas de demostración", "terminal",
                    codigo=USUARIO_DEMO)

        self.stdout.write(self.style.SUCCESS(
            f"✔ Datos demo cargados: {len(antenas)} antenas, {len(personas)} visitantes, {len(visitas)} visitas "
            f"({dias} días). Cuentas: CH0347 (Soporte) y CH0002 (Comercial)."))
