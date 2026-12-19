<!--
  Propiedad: Asociación Civil Castillo de Chancay
  Ruc: 20601172420
  Desarrollado por: David Coragua
  Versión: V1.0
-->
# Seguridad: OWASP ASVS 5.0 y Top 10:2025

**Sistema:** Plataforma de Redes y Telecomunicaciones (**CHBD015_RYT**) y portal WiFi «El Rey Invita».
**Tecnología:** Python 3.12.3 · Django 6.1.4 + REST Framework · React 19.3.1 + TypeScript · PostgreSQL 17.
**Nivel:** ASVS 5.0 **nivel 2** para la base de datos y la aplicación; **nivel 3** para el ingreso a la plataforma (contraseña + TOTP).
**Referencias:** OWASP ASVS 5.0 (estándar de seguridad de la Tabla 12) y la sección 14 del estándar EST-DAT-001
(OWASP Top 10:2025).
**Alcance:** controles **ya aplicados** en el código y lo que se configura en el servidor antes de pasar a producción.

## Dónde está cada control

| Archivo | Qué contiene |
|---|---|
| `config/settings.py` | Cabeceras, CSP, cookies, CSRF, hosts permitidos, algoritmos de contraseña, validadores y log |
| `nucleo/seguridad.py` | Tokens de sesión, límite de intentos, lectura segura de JSON, IP del cliente y limpieza del log |
| `nucleo/middleware.py` | Separación de puertos (portal / plataforma), `Permissions-Policy`, `CORP` y `Cache-Control: no-store` |
| `nucleo/vistas.py` | Errores genéricos (400, 403, 404, 500 y CSRF) |
| `panel/claves.py` | Argon2id, política de contraseñas y bloqueo de cuentas genéricas |
| `panel/autenticacion.py` | Ingreso nivel 3 (contraseña + TOTP), bloqueo, sesiones y cambio de contraseña |
| `panel/totp.py` | TOTP (RFC 6238), secreto cifrado con Fernet, QR local y protección contra códigos repetidos |
| `panel/erp.py` | Tablero para el ERP: pase HMAC-SHA256 de un solo uso (30 s), cuenta activa y solo totales, sin datos personales |
| `panel/api.py` | Autenticación de Django REST Framework con cookie + CSRF, permisos por rol y errores genéricos |
| `panel/views.py` | Vistas de la API (Django REST Framework), cookie de sesión y Excel |
| `base-de-datos/postgres/` | Roles de PostgreSQL con mínimo privilegio, sin `DELETE` y auditoría de solo anexar |
| `portal/registro.py`, `portal/validacion.py` | Alta del visitante: listas blancas, transacción y límite por IP |
| `panel/exportacion.py` | Excel sin fórmulas inyectadas |

## OWASP ASVS 5.0 por capítulo

| Capítulo | Qué se aplicó | Dónde |
|---|---|---|
| **V1 Codificación y sanitización** | Las plantillas de Django escapan todo dato; en JavaScript todo dato de la base pasa por `esc()` antes de mostrarse. Celdas de Excel que empiezan con `= + - @` se neutralizan. | plantillas, `panel/static/panel/*.js`, `panel/exportacion.py` |
| **V2 Validación** | El servidor vuelve a validar todo con listas blancas: nombres, DNI `\d{8}`, CE `\d{9,12}`, pasaporte, correo, celular E.164, MAC y procedencia (3 valores). La base refuerza con `CHECK` y claves foráneas. | `portal/validacion.py`, `base-de-datos/CHBD015_RYT.sql` |
| **V3 Seguridad del navegador** | CSP con `SECURE_CSP` de Django 6 (`script-src 'self'`, sin scripts en línea, `frame-ancestors 'none'`, `object-src 'none'`). CSRF de Django: token en `<meta name="csrf-token">` y cabecera `X-CSRFToken` en cada POST. Cookies `HttpOnly` y `SameSite=Strict`. `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy` y `Permissions-Policy`. | `config/settings.py`, `nucleo/middleware.py` |
| **V4 API y HTTP** | La API solo acepta JSON con tamaño máximo (4 KB en la plataforma, 16 KB en el portal); nunca se deserializan objetos. Métodos HTTP restringidos por vista. `ALLOWED_HOSTS` limitado al propio servidor y a los nombres del `.env`. | `nucleo/seguridad.py`, `panel/views.py`, `portal/views.py` |
| **V5 Archivos** | No hay subida de archivos. Los estáticos solo los sirve WhiteNoise desde `staticfiles/` (sin rutas `../`); los de la plataforma no salen por el puerto del WiFi. | `config/settings.py`, `nucleo/middleware.py` |
| **V6 Autenticación** | **Ingreso nivel 3:** contraseña + código TOTP de 6 dígitos obligatorio (RFC 6238, apps Google/Microsoft Authenticator). Sin el código no se crea la sesión; el paso intermedio es un desafío firmado de 5 minutos. Secreto de 160 bits cifrado con Fernet (llave fuera de la base); el QR se dibuja en el servidor; un código no se acepta dos veces; los fallos de TOTP cuentan para el bloqueo. Soporte puede reiniciar el TOTP de una cuenta (queda en la auditoría). Contraseñas: mínimo 12 y máximo 128 caracteres, sin reglas de composición; se rechazan contraseñas comunes, solo numéricas o parecidas al código o nombre. Bloqueo tras 5 intentos por IP o código en 15 minutos. Mismo mensaje en todos los fallos y hash de relleno para no revelar qué códigos existen. Sin cuentas genéricas (`admin`, `root`, `sa`…). | `panel/claves.py`, `panel/autenticacion.py` |
| **V7 Sesiones** | Token aleatorio de 256 bits, nuevo en cada ingreso; en la base solo su SHA-256. Cierre por inactividad (`ADMIN_IDLE_MINUTES`, 30 min por defecto) y duración máxima de 12 h. Cerrar sesión la deja inactiva (`FLG_ACTIVO = 0`). Al cambiar la contraseña se cierran las demás sesiones. | `panel/autenticacion.py`, `nucleo/seguridad.py` |
| **V8 Autorización** | Roles en el servidor: Soporte (todo) y Comercial (consulta y Excel). Con contraseña temporal solo se puede cambiarla. Toda acción denegada queda en la auditoría. Siempre queda una cuenta activa de Soporte. | `panel/views.py`, `panel/usuarios.py` |
| **V11 Criptografía** | Contraseñas con **Argon2id**. Los hashes PBKDF2 de la base anterior se aceptan una vez y se vuelven a guardar con Argon2id. Tokens con `secrets`. | `panel/claves.py` |
| **V12 Comunicación segura** | TLS 1.2 o superior en la plataforma (Cheroot con `ADMIN_TLS_CERT` y `ADMIN_TLS_KEY`); HSTS de un año en conexiones HTTPS; cookies `Secure` con HTTPS. El portal queda en HTTP porque los celulares detectan el portal cautivo solo así. | `nucleo/management/commands/iniciar.py`, `config/settings.py` |
| **V13 Configuración** | `DEBUG` apagado por defecto. Secretos fuera del código: `.env` (nunca se sube) y `datos/.llave_secreta`. Cabecera `Server` sin nombre ni versión. Dependencias con versión fija en `requirements.txt`. | `config/settings.py`, `.gitignore`, `requirements.txt` |
| **V14 Protección de datos** | Datos personales según la Ley N.° 29733, con consentimiento registrado. `Cache-Control: no-store` en páginas y API. El log no guarda nombres, documentos ni correos. Nada se borra físicamente (`FLG_ACTIVO`). | `nucleo/middleware.py`, `portal/registro.py` |
| **V15 Código y dependencias seguras** | Consultas parametrizadas (ORM de Django o SQL con `?`); los nombres de tabla salen de `objeto_bd()`, nunca del usuario. Pocas dependencias, todas con versión fija y revisión mensual. Nada se carga desde internet (letras, íconos y gráficos locales). | `nucleo/bd.py`, `panel/metricas.py`, `requirements.txt` |
| **V16 Registro y errores** | Log rotativo `datos/logs/portal.log` (5 archivos de 2 MB). Auditoría en `TB_<ENTORNO>_CHBD015_AUDITORIA`: ingresos, fallos, bloqueos, accesos denegados, cambios y exportaciones. El texto del usuario se limpia antes de escribirse (sin saltos de línea falsos). Errores genéricos al usuario; el detalle solo en el log. | `config/settings.py`, `panel/usuarios.py`, `nucleo/vistas.py` |

## EST-DAT-001 sección 14 · OWASP Top 10:2025

| Riesgo | Control obligatorio del estándar | Cómo se cumple | Estado |
|---|---|---|---|
| A01 Control de acceso roto | Mínimo privilegio; acceso a datos vía VW/SP | Roles en el servidor y puertos separados. En PostgreSQL la aplicación entra con `chbd015_ryt_app` (sin `DELETE` ni `TRUNCATE`, sin cambiar estructura; la auditoría solo admite `INSERT`). Data Analítica usa `chbd015_ryt_lectura`, que solo lee `VW_PR_CHBD015_REGISTRO_VISITA`. `PUBLIC` sin permisos. | Aplicado |
| A02 Configuración insegura | Sin usuarios por defecto ni contraseñas de fábrica; DE/QA/PR separados | La aplicación nunca usa `postgres`; roles con contraseñas aleatorias de 32 caracteres. Cuentas genéricas prohibidas; `ADMIN_PASS` débil impide crear la cuenta inicial; `ENTORNO` en el nombre de cada tabla; `DEBUG` apagado. | Aplicado |
| A03 Cadena de suministro | Versiones soportadas y parches | Python 3.12.3, Django 6.1.4, REST Framework 3.18.3, React 19.3.1; dependencias fijas en `requirements.txt` y `frontend/package-lock.json`. | Aplicado (revisión mensual) |
| A04 Fallas criptográficas | TLS en tránsito; contraseñas con bcrypt/Argon2 | Argon2id; secretos TOTP cifrados (Fernet/AES); TLS 1.2+ en la plataforma y `DB_SSLMODE` hacia PostgreSQL. | Aplicado (TLS: instalar certificado) |
| A05 Inyección | Consultas parametrizadas, validar entradas | ORM de Django o SQL con parámetros; listas blancas; `LIKE` escapado; Excel sin fórmulas. | Aplicado |
| A06 Diseño inseguro | Clasificación y datos personales antes de crear la tabla | Cada tabla clasificada en [base-de-datos/README.md](../base-de-datos/README.md). | Aplicado |
| A07 Fallas de autenticación | Sin cuentas compartidas; MFA para DBA; secretos fuera del código | Cuenta personal por colaborador con MFA (TOTP) obligatorio para todos, no solo para el DBA; secretos en `.env`. El DBA entra a PostgreSQL con `chbd015_ryt_owner` solo para desplegar. | Aplicado |
| A08 Integridad de software y datos | Despliegue con script versionado; respaldos; auditoría | El DBA despliega el esquema versionado `base-de-datos/postgres/CHBD015_RYT.sql`; la aplicación solo verifica que exista; campos de auditoría en toda tabla; migración `migrar_legado` en una transacción. | Aplicado (respaldos: configurar) |
| A09 Registro y alertas | Log de accesos y cambios; logs sin datos personales | Auditoría y log rotativo sin datos personales; alertas de intentos fallidos en la campana de la plataforma. | Aplicado |
| A10 Condiciones excepcionales | Errores genéricos; rollback completo; fail closed | Errores sin SQL ni rutas (también en la API); transacciones atómicas; si faltan tablas la aplicación no arranca; ante error se niega el acceso. | Aplicado |

## Pruebas

`.venv\Scripts\python manage.py test` ejecuta 32 pruebas automáticas en PostgreSQL que incluyen controles de seguridad: TOTP obligatorio, código repetido, desafío alterado, CSRF,
bloqueo, mismo mensaje con código inexistente, Argon2id, cookie de sesión, roles, contraseña temporal, política de
contraseñas, cierre de sesión lógico y separación de puertos (ver [pruebas.md](pruebas.md)). Se recomienda además un
escaneo de **OWASP ZAP** contra `http://<servidor>/` y `https://<servidor>:8088/admin`, y **Bandit** sobre el código.

## Lista de verificación antes de pasar a PR

- [ ] Doble autenticación activa: en desarrollo está en pausa con `TOTP_OBLIGATORIO=false`; en QA y PR siempre se exige.

La firma Desarrollo y la revisa Tecnología antes de cada pase a producción.

- [ ] `.env` con `ENTORNO=PR` y contraseñas reales (`UNIFI_PASS`; `ADMIN_PASS` de 12 caracteres o más).
- [ ] `ADMIN_USER` es un código de colaborador real (no `admin`, `root` ni `sa`).
- [ ] Certificado instalado en la plataforma (`ADMIN_TLS_CERT` y `ADMIN_TLS_KEY`); se abre con `https://`.
- [ ] Firewall: puerto 80 abierto a la red de invitados «El Rey Invita»; puerto 8088 **solo** para la red de oficina.
- [ ] Usuario de UniFi exclusivo para el portal, local y con permisos mínimos.
- [ ] Datos migrados con `migrar_legado` (si aplica) y cuenta genérica antigua desactivada.
- [ ] Base preparada con `preparar_postgres.ps1 -Entorno PR`; contraseñas de `chbd015_ryt_owner` y `chbd015_ryt_lectura` en el gestor de Tecnología.
- [ ] `pg_hba.conf`: solo el servidor de la aplicación y el DBA llegan a CHBD015_RYT; `DB_SSLMODE=require` si la base está en otro equipo.
- [ ] Permisos NTFS de la carpeta `datos/` (llaves y logs): solo la cuenta del servicio y Tecnología.
- [ ] Respaldo diario de CHBD015_RYT (`pg_dump -Fc`) y de `datos/.llave_totp`, retención 1 año, con prueba de restauración.
- [ ] Cada colaborador configuró su app de autenticación (ingreso nivel 3).
- [ ] Dependencias revisadas (`pip list --outdated`) y pruebas automáticas en verde.
- [ ] Tablas registradas en la hoja TABLAS del estándar EST-DAT-001 con VALIDACIÓN = OK.
- [ ] Revisión mensual de `datos/logs/portal.log` y de la auditoría de la plataforma.

Firmas: Desarrollo ____________________ · Tecnología ____________________ · Fecha ____________
