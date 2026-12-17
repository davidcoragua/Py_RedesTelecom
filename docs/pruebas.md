<!--
  Propiedad: Asociación Civil Castillo de Chancay
  Ruc: 20601172420
  Desarrollado por: David Coragua
  Versión: V1.0
-->
# Pruebas

## Pruebas automáticas

```bash
.venv\Scripts\python manage.py test
```

Ejecuta **30 pruebas** (`portal/tests.py`, `panel/tests.py` y `nucleo/tests.py`) en PostgreSQL, sobre una base temporal
`test_CHBD015_RYT` que Django crea y borra al terminar, con el esquema del entorno **DE** (`TB_DE_CHBD015_*`). No tocan
la base real. Necesitan el `.env` de desarrollo (`DB_*` del rol `chbd015_ryt_app`, que en DE puede crear la base de
pruebas). Cubren:

| Módulo | Qué se prueba |
|---|---|
| Portal WiFi | La pantalla en cualquier dirección (UniFi y detección de portal cautivo), redirección de `/guest/s/<sitio>`, que la plataforma no exista en el puerto del WiFi, registro con campos de auditoría (`USR_CREACION = PORTAL`), segunda visita sin duplicar, validación, solo JSON y límite por IP. |
| Plataforma | Ingreso nivel 3 (sin el código TOTP no hay sesión, QR la primera vez, secreto cifrado, código incorrecto, código repetido, desafío alterado, reinicio del TOTP por Soporte), cookie `HttpOnly`/`SameSite=Strict`, hash Argon2id, mismo mensaje con código inexistente, bloqueo tras 5 intentos, CSRF obligatorio, cierre de sesión lógico (`FLG_ACTIVO = 0`), API sin sesión, cambio de hash antiguo a Argon2id, permisos del rol Comercial, contraseña temporal, política de contraseñas y códigos genéricos, que siempre quede un Soporte, antenas, Excel y nombres del estándar. |
| Pantalla de caída | Página del castillo en 404 y con la base caída (503, sin detalles técnicos), API en JSON, el puerto del WiFi no menciona la plataforma y service worker. |
| Tablero para el ERP | Pase firmado: clave, vencimiento, destino, uso, un solo uso, cuenta activa; sin datos personales. |
| Datos demo | `cargar_demo` llena una base vacía con datos ficticios y se niega a mezclar datos en una base que ya tiene. |

## Probar en tu computadora con datos demo (sin UniFi)

Usa siempre una base de **desarrollo** (entorno `DE`, solo datos ficticios), nunca la de producción.

**1. Prepara la base DE** (una sola vez; lo pide la contraseña de `postgres`):

```powershell
powershell -ExecutionPolicy Bypass -File base-de-datos\postgres\preparar_postgres.ps1 -Entorno DE
```

**2. Carga los datos demo** (solo en una base DE vacía):

```powershell
$env:DEMO_PASS="<tu clave de prueba>"; .venv\Scripts\python manage.py cargar_demo
```

Crea 7 antenas del castillo, 450 visitantes inventados (correos `@example.com`), sus visitas de los últimos 90 días y
dos cuentas: **CH0001** (Soporte) y **CH0002** (Comercial), ambas con la contraseña de `DEMO_PASS`. Siempre genera los
mismos datos, así las capacitaciones se pueden repetir. Solo funciona en el entorno `DE`. En el primer ingreso de cada
cuenta la plataforma muestra un QR para la app de autenticación (ingreso nivel 3).

**3. Arranca el sistema:**

```powershell
$env:PORT="5500"; $env:ADMIN_PORT="8088"; .venv\Scripts\python manage.py iniciar
```

Sin `UNIFI_URL` queda en **modo demo**: el portal funciona completo, los registros se guardan con
`EST_VISITA = 'demo'` y no se autoriza a nadie en la red.

**4. Abre:**
- **Portal:** `http://localhost:5500/guest/s/default/?id=11:22:33:44:55:66&ap=f0:9f:c2:10:00:01&ssid=El%20Rey%20Invita`
- **Plataforma:** `http://localhost:8088/admin` (código `CH0001` o `CH0002` y la contraseña de `DEMO_PASS`)

Los parámetros `id` (MAC del visitante), `ap` (MAC de la antena) y `ssid` son los que agrega UniFi en producción. Al
probar a mano puedes poner cualquier MAC válida.

## Probar con UniFi

Completa `UNIFI_URL`, `UNIFI_USER` y `UNIFI_PASS` en `.env` y arranca con `.venv\Scripts\python manage.py iniciar`.
Debe mostrar `✔ Conectado a UniFi`. Conéctate con un celular a la red **«El Rey Invita»**: UniFi te llevará al portal
y, al completar el formulario, tendrás internet.
