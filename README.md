# Mesa de ayuda TI — Etapa 1

Base técnica de identidad para una empresa de 50 usuarios. Fuente de requisitos: [ESPECIFICACION.md](ESPECIFICACION.md), sección 2. El diseño general está aprobado; este entregable aún requiere aceptación de etapa 1. **No incluye incidentes, prioridad, SLA, Worker, correo, adjuntos, reportes ni SSO. No desplegar en producción.**

## Qué se incluye

- FastAPI y Jinja2, formularios renderizados en servidor y CSS local (sin CDN ni JavaScript necesario para esta etapa).
- PostgreSQL 17 en Docker Compose, migración Alembic inicial y semilla de cuatro roles, cuatro permisos de identidad y departamentos General/TI.
- Nginx, HTTPS local con certificado autofirmado, red interna y volumen de DB persistente.
- SQLAlchemy, autenticación Argon2id, cookies seguras, sesiones opacas revocables, MFA TOTP obligatorio de supervisores/administradores, CSRF, limitación de intentos, activación/recuperación de cuenta y auditoría.
- Gestión de usuarios (alta, cambio de roles, desactivación), protección de último administrador; acceso propio/administrativo a recursos de identidad.
- Suite Pytest, pruebas de integración contra PostgreSQL cuando se configure la base de pruebas, Playwright, análisis Bandit, pip-audit y CI con pruebas y escaneo de imagen Trivy. El informe de ejecución detalla qué se verificó realmente.

## 1. Windows 10/11: instalación local con Docker Desktop

### Requisitos

- Docker Desktop con backend WSL 2 y contenedores Linux. Instálalo desde su sitio oficial y abre Docker Desktop. No se necesita PostgreSQL, Python ni Nginx instalados en Windows para levantar la aplicación.
- PowerShell en una terminal normal. Extrae el ZIP en una carpeta de trabajo, por ejemplo `C:\Proyectos\mesa-ayuda`. Evita carpetas compartidas y no sincronices los secretos con servicios externos.
- Comprueba que Docker responde:

```powershell
docker version
docker compose version
```

### Configurar y levantar

Abre PowerShell dentro de la carpeta que contiene `compose.yaml`.

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\Configurar.ps1
docker compose config --quiet
docker compose up -d --build
docker compose ps -a
docker compose logs migrate
```

El script genera tres secretos aleatorios y crea `.env` sin sobrescribirlo. Conserva ese archivo en lugar seguro: la clave MFA cifra las semillas TOTP. No copies `.env` en el repositorio ni lo adjuntes a un reporte. Las contraseñas de DB solo se inicializan al crear el volumen por primera vez; no cambies a mano los valores con un volumen existente.

Servicios: `db` (PostgreSQL, sin puerto publicado), `migrate` (termina con código 0), `cert` (termina con código 0), `app` (puerto interno 8000), `nginx` (8443 publicado exclusivamente en 127.0.0.1). Los servicios de una sola ejecución finalizados correctamente son normales. Espera a que los demás estén saludables.

### HTTPS local

```powershell
docker compose cp nginx:/tls/localhost.crt .\localhost.crt
curl.exe --cacert .\localhost.crt https://localhost:8443/health
```

Respuesta esperada: `{"status":"ok"}`. Este certificado solo corresponde al entorno local y vence a los 90 días. Para confiar en él en el navegador, revisa primero que sea la copia del certificado recién generado y, si lo deseas, impórtalo **solo al almacén del usuario actual**:

```powershell
certutil -addstore -user Root .\localhost.crt
```

Abre https://localhost:8443/login. Si Windows o el navegador impide confiar en el certificado, no desactives la validación global; utiliza una CA local aprobada o configura un certificado de desarrollo confiable. Para retirar el certificado, consulta su huella con `certutil -dump .\localhost.crt` y elimina exclusivamente esa huella con `certutil -delstore -user Root HUELLA`. Nunca uses el certificado autofirmado para una producción real.

### Crear el primer administrador

Ejecuta **una sola vez**, mientras no haya usuarios. Reemplaza el correo y nombre por los reales. No hay credenciales predeterminadas.

```powershell
docker compose exec app python -m app.cli bootstrap --email admin@empresa.com --name "Administrador TI"
```

La consola muestra un código de un solo uso, válido 30 minutos. No lo registres en tickets o correo abierto. En la página de inicio elige «Tengo un código de activación o recuperación», introduce el código y crea una contraseña de 12 a 128 caracteres. Después inicia sesión, abre tu autenticador TOTP (por ejemplo, Microsoft Authenticator, Google Authenticator o una app compatible) y agrega manualmente la clave mostrada: 6 dígitos, intervalo 30 segundos, SHA-1. No compartas la clave. Ingresa el código del autenticador; se crea una sesión nueva después de MFA.

Desde «Administrar usuarios» crea los otros tres perfiles, asigna uno o varios roles, selecciona departamento y entrega el código de activación a la persona por un canal privado, tras verificar su identidad. Cada usuario establece su propia contraseña. El supervisor también configura TOTP al primer acceso. No existe registro público.

### Verificar el flujo y permisos

- Solicitante/técnico: inicio, perfil propio y cierre de sesión.
- Supervisor: lo anterior, más bitácora de identidad.
- Administrador: lo anterior, más alta, roles, desactivación y recuperación de usuarios.
- URL protegida de administración: `/admin/users`. Bitácora: `/audit`. API autenticada: `/api/me` y `/api/users/{uuid}/profile` (solo el titular o administrador). No existen rutas de incidentes.
- Usuario normal que abre URLs privilegiadas: HTTP 403; una sesión ausente/revocada: HTTP 401. El acceso a la página inicial redirige a login o MFA.
- Desactivar un usuario o modificar sus roles invalida su sesión anterior. No es posible desactivar o retirar el rol del último administrador activo.

### Recuperación de cuenta

El administrador, después de verificar al titular por un canal independiente, emite un código desde la gestión de usuarios. El código nuevo invalida el anterior, caduca a los 30 minutos y se almacena como SHA-256 de un token criptográficamente aleatorio. Al consumirlo se revocan sesiones anteriores; el código no desactiva el MFA existente. No se envía correo en etapa 1.

Si se pierde el autenticador de una cuenta privilegiada, **solo un operador autorizado con control de Docker**, tras confirmar identidad por un procedimiento corporativo, puede ejecutar:

```powershell
docker compose exec app python -m app.cli reset-mfa --email admin@empresa.com
```

La operación pide confirmación, invalida contraseña y sesiones, elimina el MFA previo, registra auditoría y exige código de recuperación, nueva contraseña e inscripción TOTP. El acceso a Docker equivale a acceso administrativo a la infraestructura: no debe otorgarse a usuarios habituales.

### Detener, reiniciar y solucionar problemas

```powershell
docker compose stop
docker compose up -d
docker compose logs --tail 100 app nginx migrate db
docker compose exec db psql -U mesa_owner -d mesa -c "SELECT count(*) FROM roles;"
docker compose down
```

`down` conserva los volúmenes. **No ejecutes `docker compose down -v` salvo que desees borrar deliberadamente todos los datos y el certificado local**. Si 8443 está ocupado cambia únicamente el puerto de host en `compose.yaml`, conserva 127.0.0.1 y usa la URL nueva. Si el certificado falla comprueba su vigencia y el volumen TLS. No borres el volumen de DB para corregir errores de login.

Migraciones: `migrate` aplica `upgrade head` antes de iniciar la aplicación y concede permisos limitados a mesa_app. Para inspeccionar, `docker compose run --rm migrate python -m alembic current`. Si falla una migración, detén el servicio app, revisa el error, conserva/restaura una copia coherente previa y reintenta con el código corregido. La migración inicial tiene downgrade destructivo, no ejecutarlo sobre datos reales. Una prueba de restauración integral pertenece a etapa 4; aquí solo se define el procedimiento de desarrollo.

## 2. Ejecutar pruebas automatizadas en Windows

Instala Python 3.12 si deseas pruebas locales. Desde PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
.\.venv\Scripts\python.exe -m pytest -q --cov=app --cov-report=term-missing
.\.venv\Scripts\python.exe -m bandit -r app -ll -ii
.\.venv\Scripts\python.exe -m pip_audit -r requirements.txt --no-deps
```

Por defecto usa SQLite temporal por prueba para verificación rápida; jamás usa la DB de la aplicación. Se omite el caso específico de permisos PostgreSQL y navegador sin configurar.

Para PostgreSQL **usa una base exclusivamente desechable cuyo nombre empiece por mesa_test**. El fixture elimina y recrea el esquema public en cada prueba; jamás apuntar a una base con datos. Docker Desktop puede levantar un contenedor separado, unido solo al loopback:

```powershell
$testPassword = [Guid]::NewGuid().ToString("N")
docker run --rm -d --name mesa-test-pg -e POSTGRES_PASSWORD=$testPassword -e POSTGRES_DB=mesa_test -p 127.0.0.1:55432:5432 postgres:17-alpine
docker exec mesa-test-pg pg_isready -U postgres -d mesa_test
$env:TEST_DATABASE_URL = "postgresql+psycopg://postgres:${testPassword}@127.0.0.1:55432/mesa_test"
.\.venv\Scripts\python.exe -m pytest -q --cov=app --cov-report=term-missing
Remove-Item Env:TEST_DATABASE_URL
docker stop mesa-test-pg
```

Espera a que `pg_isready` confirme disponibilidad antes de ejecutar la suite. Para el flujo de navegador real (se inicia un servidor HTTPS efímero con certificado de pruebas, sin tocar Compose):

```powershell
.\.venv\Scripts\python.exe -m playwright install chromium
$env:RUN_BROWSER = "1"
.\.venv\Scripts\python.exe -m pytest -q
Remove-Item Env:RUN_BROWSER
```

Pruebas de CI: el workflow de GitHub Actions incluye PostgreSQL 17, browser, cobertura general >=80%, Bandit, pip-audit, arranque Compose, curl HTTPS, persistencia, red y Trivy. No está ejecutado hasta conectar/subir a un repositorio de GitHub autorizado.

## 3. Parámetros y límites

| Parámetro | Valor local |
|---|---|
| Contraseña | 12–128 caracteres, Argon2id 64 MiB / 3 iteraciones / paralelismo 2 |
| Sesión | 8 h absoluta, 30 min de inactividad, token opaco aleatorio almacenado como digest |
| MFA | TOTP, 5 min para completar login, ventana ±1 paso, rechazo de repetición, semilla cifrada Fernet |
| Login | 5 intentos por cuenta y 30 por IP por ventana de 5 min (incluye éxitos; ajustar en entorno real) |
| MFA / recuperación | 5 por cuenta / 10 por IP por ventana de 5 min |
| Recuperación | Código 30 min, uso único, revocación al consumir; entrega verificada por administrador |
| Auditoría | Últimos 100 eventos visibles para roles autorizados; tabla append-only para la cuenta app; no incluye contraseña, token ni semilla |

Los cambios de identidad se serializan con bloqueo transaccional PostgreSQL para evitar carreras en revocación, último administrador y MFA; válido como punto de partida para 50 cuentas, pero se debe medir carga. El bloqueo y permisos de BD se prueban contra PostgreSQL, no se infieren de SQLite. El volumen de BD es persistente; no es respaldo. No implementa limpieza/retención automatizada, alertas, pruebas de carga u operación productiva. La app no expone OpenAPI/Swagger en esta etapa. Frontend mínimo Jinja2/CSS: HTMX y Bootstrap no son necesarios para estas pantallas y se difieren deliberadamente.

**Pendientes antes de aceptar etapa 1:** confirmar identidad corporativa/SSO (si es obligatorio, revisar); probar Docker Desktop/Compose y PostgreSQL 17 en Windows; validar política real de recuperación y gestión de secretos, certificados, CI y escaneo de imágenes; revisar resultados de pruebas y autorizar formalmente siguiente etapa. El informe de pruebas acompaña el código.
