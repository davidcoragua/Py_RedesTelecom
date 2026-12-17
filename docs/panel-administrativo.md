<!--
  Propiedad: Asociación Civil Castillo de Chancay
  Ruc: 20601172420
  Desarrollado por: David Coragua
  Versión: V1.0
-->
# Plataforma de Redes y Telecomunicaciones

Dirección: **`https://<IP-del-servidor>:8088/admin`** (o `http://` si aún no tiene certificado). Se ingresa en dos
pasos (**ingreso nivel 3**): el **código de colaborador** con la contraseña y, luego, el **código de 6 dígitos** de la
app de autenticación del celular (Google Authenticator, Microsoft Authenticator o similar).

**Primer ingreso:** después de la contraseña aparece un código QR. Escanéalo con la app (o escribe la clave que aparece
debajo) y escribe el código de 6 dígitos que muestra. Desde entonces, la app genera un código nuevo cada 30 segundos.

La plataforma tiene su propio puerto. En el puerto del WiFi (80) la ruta `/admin` no existe, así que los visitantes
no pueden ni siquiera ver la pantalla de ingreso. El botón **Regresar al Reino** (al pie del menú) abre el Panel del
Reino (ERP).

## Secciones

| Sección | Qué muestra |
|---|---|
| **Inicio** | Indicadores comparados con el periodo anterior (conexiones, clientes únicos, clientes nuevos, % que acepta promociones y antenas activas), visitas por día, procedencia, horas pico, días de la semana, top 10 procedencias, antenas, dispositivos, fidelización, mapa de calor y actividad reciente |
| **Antenas WiFi** | Rendimiento de cada antena, mapa de calor antena × hora y administración de nombres |
| **Clientes** | Buscador por nombre, documento, correo o celular, con filtros. Cada cliente tiene una ficha con su historial y sus consentimientos. |
| **Usuarios y auditoría** | Solo para Soporte: cuentas de colaboradores y registro de actividad |

Todo se filtra por periodo (año y mes de la cabecera, Hoy, 7, 30 o 90 días, o un rango de fechas). El botón
**Exportar** descarga el Excel del periodo con el formato estándar del castillo (`CHBD015_RYT_Visitas_<desde>_a_<hasta>.xlsx`).
**Ctrl+K** abre «Buscar o ir a…».

## Roles con acceso

| Rol | Puede |
|---|---|
| **Soporte, Redes y Telecomunicaciones** | Todo. Además administra antenas, crea y desactiva cuentas, restablece contraseñas y revisa la auditoría. |
| **Área Comercial** | Inicio, antenas (solo consulta), clientes y descarga del Excel para campañas |

Los permisos se validan en el servidor, no solo ocultando botones en la pantalla.

## Cuentas de colaboradores

Cada persona tiene su propia cuenta con su **código de colaborador**. No se permiten cuentas genéricas ni
compartidas (`admin`, `root`, `sa`, `sistema`…).

**Primera cuenta:** se crea sola al arrancar si la base no tiene ninguna, con `ADMIN_USER` y `ADMIN_PASS` del `.env`.
Tiene el rol Soporte.

**Crear una cuenta (desde la plataforma, con una cuenta de Soporte):**
1. Ve a *Usuarios y auditoría → Colaboradores → Nuevo colaborador*.
2. Completa el código (ej. `CH0347`), el nombre y el área, y genera una contraseña temporal.
3. Entrégale la contraseña en persona. En su primer ingreso el sistema le obliga a crear una propia.

**Desde la terminal:**

```bash
.venv\Scripts\python manage.py crear_admin CH0347 "Luis Coragua" soporte
```

```bash
.venv\Scripts\python manage.py crear_admin CH0512 "María Torres" comercial
```

En *Usuarios y auditoría* también puedes restablecer contraseñas, desactivar la cuenta de quien deja el castillo
(su historial se conserva: nada se borra), cambiar el área de un colaborador y **reiniciar la verificación en dos
pasos** de quien perdió o cambió de celular: sus sesiones se cierran y en su próximo ingreso escanea un QR nuevo.

## Contraseñas

- **Mínimo 12 caracteres** y hasta 128. Una frase fácil de recordar es ideal (ej. tres o cuatro palabras).
- No se exige mezclar letras, números o símbolos, pero se rechazan las contraseñas **comunes**, las que tienen **solo
  números** y las que se **parecen a tu código o a tu nombre**.
- Se guardan con **Argon2id**: nadie, ni Soporte, puede ver tu contraseña.

## Seguridad

- La sesión se cierra tras **30 minutos sin uso** (`ADMIN_IDLE_MINUTES`) y, como máximo, a las 12 horas. La cookie es `HttpOnly`, `SameSite=Strict` y `Secure` con HTTPS.
- **Cerrar sesión** no borra el registro: la sesión queda inactiva (`FLG_ACTIVO = 0`) para la auditoría.
- Al cambiar tu contraseña se cierran tus sesiones abiertas en otros equipos.
- Tras 5 intentos fallidos, el acceso se bloquea 15 minutos.
- Protección CSRF de Django y cabeceras contra clickjacking.
- Siempre queda al menos una cuenta activa de Soporte: nadie puede desactivarse ni quitarse el área a sí mismo.
- Queda registro de auditoría: ingresos, intentos fallidos, bloqueos, accesos denegados, cambios de cuentas y antenas, y descargas de Excel, con fecha e IP.
- Detalle completo (OWASP ASVS 5.0 y Top 10:2025): [seguridad-owasp.md](seguridad-owasp.md).

## Dashboard dentro del ERP

El ERP muestra los totales de esta plataforma en **Tecnología › Redes y Telecomunicaciones**. Su servidor los pide a
`POST /redes/api/v1/erp/tablero` con un pase firmado (ver `panel/erp.py`).

- Se enciende poniendo la misma clave en `PASE_ERP_CLAVE` (aquí) y `PASE_REDES_CLAVE` (ERP).
- Cada persona necesita una cuenta activa aquí con su mismo código CH.
- Solo viajan totales, gráficos y antenas. Los datos de los visitantes se ven únicamente en esta plataforma.
