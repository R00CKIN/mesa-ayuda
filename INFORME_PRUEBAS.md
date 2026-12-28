# Informe de pruebas — Etapa 1

**Fecha:** 27/12/2026. **Estado:** implementación entregada para revisión; aceptación de etapa 1 pendiente. No se ha iniciado etapa 2.

## Resultados finales

Entorno Linux, Python 3.12, dependencias instaladas desde requirements-test.txt. PostgreSQL real 16.2 ejecutado temporalmente por TCP con base aislada UTF-8 (no es la versión 17 de Compose). SQLite temporal como segunda ruta de prueba. No se usó información real.

Comando final (se había levantado una base descartable mesa_test):

```text
TEST_DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:55439/mesa_test .venv/bin/python -m pytest -q --cov=app --cov-report=term-missing
29 passed, 4 skipped, 1 warning in 15.33s
TOTAL 596 statements, 46 missed, 92% coverage
```

| Grupo | Resultado |
|---|---|
| Cuatro perfiles, acceso propio y administrativo, rechazo IDOR, acceso a auditoría, inexistencia de incidentes | Pasa SQLite y PostgreSQL |
| Credenciales, cookies, CSRF, Origin, cierre y revocación, caducidad, límite de intentos, respuestas de validación sin secretos | Pasa SQLite y PostgreSQL |
| MFA privilegiado, inscripción, rotación de sesión, rechazo del código repetido, semilla cifrada | Pasa SQLite y PostgreSQL |
| Alta, recuperación válida/expirada/reutilizada, cambio de roles, desactivación, último administrador | Pasa SQLite y PostgreSQL |
| Migración desde cero y repetición, semillas y restricciones únicas/FK | Pasa SQLite y PostgreSQL |
| SQL nativo: rol runtime no puede modificar auditoría, borrar usuarios o modificar roles | Pasa PostgreSQL; omitido intencionalmente en SQLite |
| Rol runtime: login, gestión de usuarios, fallo de auditoría provoca rollback y error sin detalles | Pasa PostgreSQL; omitido intencionalmente en SQLite |
| Bootstrap y recuperación operativa de MFA | Pasa SQLite |
| Generación TLS persistente y permiso del archivo de clave; flujo HTTP real sobre TLS con certificado verificado (Uvicorn/HTTPX) | Pasa (flujo HTTPS sobre ambos motores) |
| Bandit: análisis de app con umbral medio/alto | 0 hallazgos; salida 0 |
| pip-audit de requirements.txt | 29 dependencias analizadas, 0 vulnerabilidades conocidas reportadas |
| Python compileall; lectura YAML de Compose; revisión estática de puertos y servicios | Pasa (no equivale a docker compose config/up) |
| Playwright Chromium: login/logout por navegador | 2 casos omitidos en la repetición final por bloqueo del navegador; antes se intentaron y fallaron |

Cobertura por módulo: seguridad 97%, main 91%, identidad 85%, CLI 84%, configuración y modelos 100%, TLS 92%, db 100%. Es cobertura de sentencias, no de todas las ramas ni prueba de cobertura del 95% para cada regla crítica.

## Incidencias y fallos durante las pruebas

1. Primera ejecución rápida: 12 aprobadas, una omitida (permiso nativo PG). 
2. Primer intento de PostgreSQL: 12 errores durante preparación; la instancia creada con --no-locale usó SQL_ASCII y psycopg devolvió bytes al detectar versión. Se reinicializó la base desechable con UTF-8; se resolvió y se repitió toda la suite. El gestor pgserver también falló por sockets Unix no permitidos; se usaron directamente sus binarios mediante TCP local.
3. Ejecución con RUN_BROWSER=1: 25 aprobadas, 2 fallidas, 1 omitida. Los dos casos de Playwright no pudieron arrancar Chromium: el ejecutable del sistema apuntaba a un binario inexistente. La instalación de Chromium headless de Playwright devolvió HTTP 403 desde su CDN. Los casos quedan presentes y activables en Windows/CI; **no se declaran aprobados**. El flujo equivalente de HTTP real por TLS con certificado verificado sí pasó.
4. Aviso no bloqueante de Starlette por deprecación del transporte HTTPX en TestClient. Revisar adaptación futura a httpx2 con pruebas antes de cambiar dependencias.

## HU-01 a HU-05 y puerta de etapa

| Historia | Evidencia | Estado |
|---|---|---|
| HU-01 | Compose, Dockerfile, configuración HTTPS, red privada y volúmenes definidos; TLS local y YAML verificados | Implementada; arranque real Docker/Nginx y persistencia al recrear pendientes |
| HU-02 | Migraciones y semillas probadas en DB vacía real y SQLite, repetición/constraints | Aprobada en pruebas; confirmar PostgreSQL 17 de Compose |
| HU-03 | Código y pruebas de autenticación, MFA, recuperación, revocación, caducidad, cookies y CSRF | Aprobada en suite; procedimiento real de identidad y navegador pendientes |
| HU-04 | Matriz local y protección del recurso de perfil, roles y permisos; pruebas negativas | Aprobada dentro del alcance de identidad; tickets quedan para etapa 2 |
| HU-05 | Administración, última cuenta, revocación y auditoría transaccional, grants DB | Aprobada en suite; demostración de navegador pendiente |

## Pendientes estrictamente de etapa 1

- Ejecutar Docker Compose en Windows o CI con Docker real: build, config, arranque, salud, Nginx mediante HTTPS, persistencia tras recreación, aislamiento de PostgreSQL y uso del rol de ejecución en contenedor.
- Ejecutar el navegador Playwright Chromium; completar el flujo de usuario y la revisión de interfaz.
- Ejecutar el workflow CI en GitHub y Trivy contra las imágenes reales; pip-audit no cubre sistema operativo de contenedores. No se afirma que no existan vulnerabilidades críticas/altas en las imágenes.
- Confirmar IdP corporativo, política de entrega/verificación de recuperación, administración de secretos, retención y responsables. La base local con MFA es el supuesto del diseño. Las imágenes de Docker se fijan por versión mayor/canal y no por digest; revisar y fijar digest después de comprobar el entorno de destino.
- Aceptación formal de etapa 1 por el responsable, con demostración y revisión de las desviaciones. No se debe abrir producción ni iniciar etapa 2 hasta cumplir la puerta.

No se ha implementado gestión de incidentes, SLA, correo, adjuntos, informes ni otras funciones futuras. Las pruebas reflejan exclusivamente la etapa 1. No se certifica cumplimiento de OWASP, ITIL ni seguridad productiva.
