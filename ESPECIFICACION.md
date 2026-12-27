# Especificación funcional y técnica — Mesa de ayuda TI

| Control documental | Valor |
|---|---|
| Versión | 1.0 |
| Fecha | 27 de diciembre de 2026 |
| Proyecto | Mesa de ayuda para una empresa de 50 usuarios |
| Estado | Diseño base aprobado por el solicitante; implementación no iniciada |
| Alcance inmediato | Etapa 1 — Fundamentos, identidad y control de acceso |
| Referencia | Conversaciones de diseño y recorrido de un incidente |
| Próxima revisión | Al concluir la etapa 1, antes de pasar a la etapa 2 |

## 1. Propósito y alcance

Implementar una mesa de ayuda interna que permita registrar, clasificar, priorizar, asignar, atender, resolver y cerrar incidentes de TI, con trazabilidad, seguridad y medición del servicio. Se seguirá la práctica de gestión de incidentes de ITIL: restablecer el servicio normal lo antes posible y minimizar su impacto en el negocio.

El documento define el producto objetivo, no afirma que ya exista una aplicación implementada ni certifica cumplimiento ITIL u OWASP. Los SLA y objetivos de rendimiento son metas internas, no prescripciones de ITIL.

### 1.1 MVP objetivo

- Portal web para solicitantes, técnicos, supervisores y administradores.
- Autenticación, autorización por roles (RBAC) y comprobación del acceso a cada recurso.
- Incidentes con identificador único, clasificación, prioridad, asignación, estados y solución documentada.
- Comentarios públicos e internos y adjuntos privados.
- Seguimiento de SLA, notificaciones por correo y escalamiento.
- Historial funcional y auditoría de seguridad.
- Búsqueda, filtros e indicadores operativos; exportación CSV como mejora Should.
- Pruebas automatizadas, controles OWASP Top 10, respaldo, recuperación, monitoreo y despliegue reproducible.

### 1.2 Exclusiones

No incluye en el MVP: aplicaciones móviles nativas, IA, chatbot, asignación automática, CMDB, gestión avanzada de activos, gestión completa de cambios o problemas, catálogo de solicitudes de servicio, integración multicanal, microservicios ni Kubernetes. Base de conocimiento y SSO corporativo se evalúan posteriormente, salvo que una política de identidad corporativa obligue a adelantar SSO.

## 2. Etapa 1 — Fundamentos, identidad y control de acceso

> **Límite de trabajo:** esta etapa corresponde al sprint 1 del plan aprobado. Construye la base técnica segura, no una mesa de ayuda operativa. No se extenderá a funcionalidades de la etapa 2 sin cerrar primero esta etapa.

### 2.1 Objetivo y resultado esperado

Al finalizar, un entorno limpio de desarrollo y pruebas podrá levantarse de forma reproducible, aplicar las migraciones iniciales y permitir que usuarios de los cuatro roles se autentiquen y accedan únicamente a funciones autorizadas. Existirá evidencia automatizada de integridad, aislamiento de datos, seguridad básica y auditoría de administración de identidades.

**Duración indicativa:** 2 semanas desde el inicio efectivo. **Estimación:** 31 puntos de historia, sin equivalencia automática a horas. El plazo depende del equipo y su capacidad.

### 2.2 Dentro y fuera de la etapa

| Dentro de etapa 1 | Fuera de etapa 1 |
|---|---|
| Repositorio, configuración por ambiente, servicios base en Docker Compose, redes y volúmenes | Despliegue productivo para los 50 usuarios |
| Nginx, HTTPS, aplicación FastAPI y conexión a PostgreSQL | Worker funcional, envío de notificaciones de incidentes |
| SQLAlchemy, Alembic, esquema inicial y datos semilla de roles/permisos | Motor SLA, cálculo de prioridades y escalamiento |
| Usuarios, departamentos, autenticación local, sesiones y MFA privilegiado | Registro, asignación y resolución de incidentes desde el portal |
| Administración de usuarios y asignación de roles; pantallas mínimas de acceso | Comentarios, adjuntos, paneles, exportaciones y búsqueda de incidentes |
| Auditoría de eventos de identidad y roles; pruebas de seguridad básicas y CI inicial | Auditoría funcional completa de incidentes, prueba integral de recuperación y piloto |
| Contrato conceptual de tablas de incidentes, sin operaciones de negocio públicas | Base de conocimiento, SSO no obligatorio, automatización de asignación |

El modelo global se define en la sección 7. Las migraciones de esta etapa cubrirán al menos usuarios, departamentos, roles, permisos, asociaciones, sesiones y auditoría; las tablas de negocio pueden prepararse en migraciones si es conveniente, pero no se considera entregado ningún flujo de incidentes. En particular, las pruebas de acceso a incidentes se completarán en la etapa 2; en etapa 1 se probarán los permisos de identidad y el mecanismo de autorización con recursos de prueba.

### 2.3 Backlog de trabajo exclusivo de etapa 1

| ID | Historia / trabajo | Puntos | Dependencias | Criterios de aceptación verificables |
|---|---|---:|---|---|
| HU-01 | Infraestructura reproducible | 5 | — | En ambiente limpio, los servicios base se inician con comprobaciones de salud; la aplicación responde por HTTPS de prueba; el puerto de PostgreSQL no se publica; los datos persisten tras recrear contenedores. Los secretos no están en el repositorio. |
| HU-02 | Modelo de datos y migraciones | 5 | HU-01 | Sobre una base vacía, migraciones y semillas se ejecutan sin errores; se comprueban claves únicas, claves foráneas y restricciones; repetir la aplicación de migraciones no altera datos; se documenta recuperación ante una migración fallida. |
| HU-03 | Autenticación segura | 8 | HU-02 | Inicio y cierre de sesión válidos; credenciales incorrectas reciben respuesta genérica; limitación de intentos, CSRF, cookies seguras, expiración y revocación comprobadas; hash Argon2id; MFA probado para cuentas privilegiadas y recuperación de acceso segura. |
| HU-04 | Roles y permisos | 8 | HU-02, HU-03 | Los cuatro roles cuentan con permisos explícitos; la autorización se ejecuta en servidor y deniega por defecto; se prueban permisos positivos y negativos, incluida manipulación de identificadores de recursos de prueba. El administrador no obtiene acceso implícito al contenido de incidentes. |
| HU-05 | Administración de usuarios | 5 | HU-03, HU-04 | Solo el administrador autorizado puede crear/desactivar cuentas y asignar roles; se impide dejar al sistema sin administrador activo; desactivar o cambiar privilegios invalida sesiones afectadas; estos cambios generan auditoría y no exponen secretos. |

Total: **31 puntos; cinco historias Must**. Las tareas de CI, seguridad y pruebas que sirven de fundamento están incorporadas de forma transversal; las historias integrales HU-17 y HU-18 se cierran en etapa 4 y no se contabilizan dos veces.

### 2.4 Secuencia de ejecución

1. Confirmar decisiones operativas indispensables: entorno de trabajo, mecanismo de identidad y MFA, manejo de secretos, responsable de administración y acceso a un repositorio.
2. Preparar infraestructura de desarrollo/pruebas, redes, configuración y comprobaciones de salud.
3. Diseñar y aplicar las migraciones y semillas iniciales.
4. Implementar autenticación y ciclo de sesiones.
5. Implementar RBAC, administración de usuarios y auditoría de identidad.
6. Integrar pruebas desde el primer cambio, ejecutar comprobaciones automáticas y documentar evidencias.
7. Demostrar resultados y solicitar aceptación de la etapa; no iniciar las funciones del siguiente sprint durante esta revisión.

### 2.5 Entregables al cierre (futuros)

- Repositorio versionado con la base del proyecto y configuración reproducible; variables requeridas documentadas sin secretos reales.
- Entorno de desarrollo y pruebas con Nginx, FastAPI y PostgreSQL; esquema inicial y migraciones.
- Pantallas mínimas de ingreso, cierre de sesión, acceso según rol y administración de usuarios.
- Matriz de permisos y mecanismo centralizado de autorización.
- Registro de auditoría para autenticación, cuentas y privilegios.
- Suite automatizada de pruebas unitarias, integración con PostgreSQL, API, autorización y al menos un flujo web de identidad; CI con escaneo inicial de dependencias y contenedores.
- Manual de instalación, configuración, ejecución de pruebas, administración inicial y manejo de fallos.
- Informe de ejecución de pruebas y riesgos abiertos, demostración y acta de aceptación.

### 2.6 Puerta de salida / definición de terminado de etapa 1

- [ ] HU-01 a HU-05 aceptadas, con resultados reproducibles.
- [ ] Un usuario de cada rol accede a sus funciones permitidas y las acciones no autorizadas son rechazadas.
- [ ] Una cuenta desactivada y una sesión revocada no pueden seguir accediendo; MFA de privilegiados verificado.
- [ ] No se exponen credenciales, tokens, trazas internas ni PostgreSQL a Internet; controles CSRF y HTTPS verificados en el entorno de pruebas.
- [ ] Auditoría de identidad y cambios de roles registra actor, acción, objetivo, fecha y resultado; no incluye secretos.
- [ ] Pruebas obligatorias y CI pasan con evidencia; sin vulnerabilidades críticas o altas conocidas sin resolver en el alcance implementado.
- [ ] Migraciones y entorno reconstruibles; documentación revisada.
- [ ] No existen flujos de incidentes habilitados para producción.
- [ ] Responsable del proyecto acepta el resultado, registra desviaciones y autoriza avanzar a etapa 2.

La meta global de cobertura (80 % general y 95 % para reglas críticas) se aplica progresivamente al código existente. En esta etapa se exigen casos positivos y negativos explícitos de autenticación y autorización, sin confundirlos con una validación completa del producto final.

## 3. Arquitectura y decisiones tecnológicas

### 3.1 Decisión principal

Monolito modular FastAPI + PostgreSQL + Docker Compose. Para 50 usuarios, concentra despliegue, observabilidad y reglas de negocio sin introducir complejidad de red y consistencia distribuida. Habrá módulos separados por responsabilidad y límites explícitos entre ellos. Nginx será la única entrada web; PostgreSQL y Worker permanecerán en redes privadas. El Worker podrá ejecutarse como proceso separado usando el mismo código de aplicación y la tabla de notificaciones persistentes; no constituye un microservicio independiente.

| Componente | Elección | Justificación |
|---|---|---|
| Backend | Python / FastAPI / Pydantic | Tipado, validación, OpenAPI y separación clara de módulos |
| Frontend | Jinja2, HTMX y Bootstrap | Formularios y paneles renderizados en servidor, menor costo de mantener un segundo aplicativo |
| ORM | SQLAlchemy 2 | Consultas parametrizadas, transacciones y persistencia relacional |
| Migraciones | Alembic | Evolución auditable de esquema |
| Base de datos | PostgreSQL | Restricciones, transacciones, índices, concurrencia y recuperación mediante WAL |
| Proxy | Nginx | Terminación HTTPS, límites de solicitudes y encaminamiento |
| Contenedores | Docker Compose | Entornos reproducibles con pocos servicios |
| Pruebas | Pytest, HTTPX, Playwright, Locust | Dominio, integración, API, UI y carga |
| Seguridad | Bandit, pip-audit, Trivy, OWASP ZAP | Análisis de código, dependencias, imágenes y aplicación |
| Versionado y CI | Git y GitHub Actions o equivalente | Revisión de cambios, pruebas y controles de despliegue |

### 3.2 Alternativas evaluadas

| Alternativa | Ventaja | Desventaja / decisión |
|---|---|---|
| Django + Django REST Framework | Autenticación, ORM y administración integrados; muy apropiado para CRUD | Más convenciones y acoplamiento; principal alternativa si domina el equipo Django |
| Flask | Sencillo y flexible | Requiere incorporar más piezas de seguridad, validación y estructura; no se elige |
| NestJS | Modularidad y TypeScript | Cambio de ecosistema; útil si el equipo domina Node.js |
| React SPA | Interacciones complejas y reutilización de frontend | Mayor mantenimiento y superficie de integración; no necesario inicialmente |
| MySQL | Maduro y suficiente para el caso | PostgreSQL se ajusta bien al diseño de integridad y recuperación |
| SQLite | Buen soporte para prototipos pequeños | Concurrencia de escrituras y operación centralizada limitadas; no producción |
| Microservicios / Kubernetes | Escalado y despliegue independiente | Costos operativos desproporcionados para este alcance |
| PostgreSQL administrado | Simplifica respaldos, actualizaciones y recuperación | Costos y dependencia del proveedor; reevaluar al elegir alojamiento |

### 3.3 Componentes y límites de confianza

```text
SOLICITANTE / SUPERVISOR / TÉCNICO / ADMINISTRADOR
                 navegador web
                      │ HTTPS
                      ▼
                 Nginx (proxy)
                      │ red privada
                      ▼
          FastAPI + Jinja2 / HTMX
       ┌────────────────────────────┐
       │ Identidad / RBAC           │
       │ Incidentes / clasificación│
       │ Prioridades / SLA          │
       │ Auditoría / reportes       │
       │ Notificaciones             │
       └────────────────────────────┘
           │ SQLAlchemy     │ adjuntos privados
           ▼                ▼
       PostgreSQL       Almacenamiento
           │
           ├── Worker (outbox y SLA) ──► SMTP
           │
           └── Copias cifradas externas / archivado WAL
```

Los navegadores no acceden a PostgreSQL. FastAPI aplica las reglas de negocio y permisos en cada operación. El Worker toma eventos confirmados de PostgreSQL, procesa alertas y envía correos; debe tener permisos mínimos. No se necesitan WebSockets para el MVP: el técnico ve los datos actualizados al consultar o refrescar su listado; el correo es un aviso, no la fuente de verdad.

### 3.4 Capas

1. Presentación: formularios, componentes visuales, páginas y paneles.
2. API: rutas, validación, autenticación y autorización.
3. Aplicación: casos de uso y coordinación de transacciones.
4. Dominio: prioridades, reglas de incidentes, transiciones y SLA.
5. Persistencia: repositorios SQLAlchemy y acceso a datos.
6. Infraestructura: almacenamiento de adjuntos, SMTP, Worker, auditoría y monitoreo.

### 3.5 Infraestructura y entornos

Dimensionamiento preliminar de producción: 2 vCPU, 4 GB RAM, 80 GB SSD y objetivo de 50 usuarios concurrentes. Debe comprobarse con carga representativa; 50 usuarios registrados no implican necesariamente 50 concurrentes. Un único servidor constituye un punto único de fallo. No se promete alta disponibilidad.

Entornos separados de desarrollo, pruebas y producción, con secretos y datos independientes; usar datos sintéticos fuera de producción. Imágenes versionadas, privilegios mínimos, volúmenes persistentes y redes internas. La ubicación local o nube está pendiente de confirmación. La infraestructura de etapa 1 es de desarrollo/pruebas.

## 4. Recorrido de un incidente (producto objetivo)

Ejemplo ficticio: Juan Pérez, de Contabilidad, no puede acceder al sistema de facturación; se clasifica como impacto medio y urgencia alta.

| Paso | Actor / componente | Resultado |
|---|---|---|
| 1 | Solicitante / navegador | Inicia sesión y completa asunto, descripción, categoría, impacto/urgencia reportados y evidencia opcional. |
| 2 | Nginx | Recibe HTTPS, limita la solicitud y la dirige al backend. |
| 3 | FastAPI | Comprueba sesión, CSRF, permiso para crear y validez de los datos; obtiene la identidad del servidor, no del formulario. |
| 4 | Dominio | Genera identificador único; calcula prioridad P2 provisional y plazos correspondientes. |
| 5 | PostgreSQL | Se guarda incidente registrado, SLA, historial, auditoría y evento de notificación en una transacción. Si falla una parte obligatoria, se revierte todo. |
| 6 | FastAPI / frontend | Tras confirmar la transacción, muestra número de ticket y estado. |
| 7 | Worker | Lee el evento pendiente, avisa al supervisor por correo; reintenta fallos sin perder el incidente. |
| 8 | Supervisor | Consulta su cola, valida clasificación/prioridad y asigna a Carlos Mendoza, técnico activo. |
| 9 | FastAPI / PostgreSQL | Comprueba permisos, versión y técnico; actualiza estado/responsable, historial, auditoría y outbox en una transacción. |
| 10 | Técnico | Accede al portal o recibe aviso; FastAPI consulta únicamente los incidentes propios o asignados autorizados y devuelve el nuevo P2. |
| 11 | Técnico | Diagnostica, registra avances y solución; el solicitante o supervisor valida el cierre. |

La visibilidad del ticket no depende de que el correo se haya enviado. El flujo completo se construye en etapas 2 y 3; no es un criterio de entrega funcional de etapa 1.

## 5. Proceso de incidentes y SLA

### 5.1 Estados y transiciones

| Estado origen | Destino permitido | Actor / condición |
|---|---|---|
| — | Registrado | Solicitante autenticado; datos válidos |
| Registrado | Clasificado y asignado | Supervisor; clasificación y técnico activo |
| Clasificado y asignado | En progreso | Técnico asignado o supervisor |
| En progreso | Pendiente | Técnico asignado o supervisor; razón de espera (usuario/proveedor) |
| Pendiente | En progreso | Técnico asignado o supervisor; reanudación |
| En progreso | Resuelto | Técnico asignado o supervisor; solución obligatoria |
| Resuelto | Cerrado | Solicitante propietario o supervisor; validación |
| Resuelto | En progreso | Solicitante propietario o supervisor; motivo obligatorio, conservar historia |

No se elimina un incidente desde la interfaz. La reasignación se limita al supervisor, no implica por sí sola una nueva respuesta SLA. Las transiciones inválidas se rechazan y todas las válidas se auditan. Reapertura de un ticket ya cerrado, cierre automático y plazo de validación no se definen como obligatorios en este diseño; requieren política del negocio. Se establecerá un procedimiento de escalamiento funcional y jerárquico, especialmente para P1.

### 5.2 Matriz impacto × urgencia

| Impacto / urgencia | Alta | Media | Baja |
|---|---|---|---|
| Alto | P1 | P2 | P3 |
| Medio | P2 | P3 | P4 |
| Bajo | P3 | P4 | P4 |

Impacto alto: servicio crítico, afectación general o proceso clave interrumpido. Medio: un departamento o grupo relevante afectado. Bajo: afectación individual o menor. Urgencia alta: no puede esperar sin impacto significativo; media: admite demora limitada; baja: existe alternativa razonable o escasa afectación inmediata. Supervisor valida y justifica cualquier corrección de impacto/urgencia; la prioridad se recalcula y no se sobrescribe sin trazabilidad.

| Prioridad | Ejemplo | Primera respuesta | Resolución objetivo |
|---|---|---:|---:|
| P1 Crítica | Caída general de servicio crítico | 15 min | 4 h |
| P2 Alta | Departamento sin acceso a sistema clave | 30 min | 8 h |
| P3 Media | Problema de software individual | 2 h | 24 h |
| P4 Baja | Incidente menor con alternativa | 4 h | 48 h |

Propuesta operativa: lunes a viernes 08:00–18:00, hora local de la empresa, calendario con festivos; P1 fuera de horario exige guardia si se promete atención continua. Las horas laborables, pausa de resolución (por ejemplo, espera de solicitante autorizada), efectos de cambio de prioridad y reapertura, umbrales de alertas, y calendario de guardia se acuerdan antes de HU-12. No se presentarán los plazos como compromiso firme hasta validarlos. Una respuesta automática de recepción no constituye primera respuesta humana. Preservar fechas originales y versiones de política.

## 6. Identidad, autorización y seguridad de acceso

### 6.1 Matriz de roles

| Permiso | Solicitante | Técnico | Supervisor | Administrador |
|---|:---:|:---:|:---:|:---:|
| Crear incidentes | Sí | Sí | Sí | Sí |
| Consultar propios | Sí | Sí | Sí | Sí |
| Consultar asignados | No | Sí | Sí | No |
| Consultar todos | No | No | Sí | No |
| Resolver asignados | No | Sí | Sí | No |
| Asignar o reasignar | No | No | Sí | No |
| Validar clasificación y prioridad | No | No | Sí | No |
| Validar cierre propio | Sí | Sí* | Sí | Sí* |
| Reportes globales | No | No | Sí | No |
| Consultar auditoría autorizada | No | No | Sí | Sí |
| Administrar usuarios y roles | No | No | No | Sí |
| Configurar políticas SLA | No | No | No | Sí |

(*) Por su condición de solicitante de un ticket propio, no por su rol privilegiado. El supervisor puede cerrar incidentes globalmente con justificación. El técnico registra comentarios internos solo en incidentes asignados, y el supervisor en los que gestiona. El administrador técnico no tiene acceso automático a contenido global. La auditoría visible al administrador se limita a los eventos necesarios para seguridad y administración; los datos de incidentes se minimizan/redactan. Se admiten varios roles por persona, pero se verifica también propiedad/asignación de cada recurso; denegación por defecto. Los cambios de privilegios se reflejan inmediatamente mediante revocación de sesiones afectadas.

### 6.2 Autenticación

Base de trabajo: cuentas locales provisionadas por administrador, no registro público; Argon2id con parámetros calibrados, sesiones revocables del lado servidor almacenadas mediante identificadores opacos protegidos, cookies Secure/HttpOnly/SameSite, expiración absoluta e inactividad, rotación de sesión tras autenticación y elevación, CSRF, respuestas genéricas y limitación de intentos. MFA obligatorio para supervisor y administrador; privilegiados adicionales según permisos. Recuperación de cuenta con tokens de uso único, caducidad y validación; revocar sesiones al desactivar cuentas o cambiar privilegios.

Si la empresa posee Entra ID, Google Workspace u otro IdP OIDC, validar si es obligatorio usarlo antes de construir HU-03. Si no, mantener local + MFA y posponer SSO. Parámetros concretos de sesión, recuperación, MFA y proveedor de correo se documentarán antes de aceptar etapa 1, no se asumirán como ya configurados.

## 7. Modelo relacional de datos

UUID para entidades principales, UTC mediante TIMESTAMPTZ, FK explícitas, unicidad y restricciones de validación. Email normalizado único; códigos de ticket generados bajo restricción única, sin depender de valores manipulables por el navegador. Las asociaciones N:M poseen clave compuesta. Se desactivan usuarios y catálogos en lugar de eliminar referencias históricas.

### 7.1 Relaciones principales

```text
departments 1 ─── N users
users       N ─── N roles          vía user_roles
roles       N ─── N permissions    vía role_permissions
users       1 ─── N sessions
users       1 ─── N incidents      como solicitante
users       1 ─── N incidents      como técnico, opcional
categories  1 ─── N incidents      y categoría padre opcional
incidents   1 ─── N comments
incidents   1 ─── N attachments
incidents   1 ─── N incident_history
incidents   1 ─── N incident_sla    historial de periodos/versiones
sla_policies 1 ── N incident_sla
users       1 ─── N audit_logs     actor puede ser sistema/desconocido
incidents   1 ─── N notification_outbox (eventos relacionados)
```

### 7.2 Diccionario de entidades

| Entidad | Campos y restricciones principales | Etapa de uso |
|---|---|---|
| departments | id, nombre único, activo, fechas | 1 |
| users | id, email, nombre, password_hash, department_id FK, activo, fechas | 1 |
| roles | id, nombre único, descripción | 1 |
| permissions | id, código único, descripción | 1 |
| user_roles | user_id FK, role_id FK, PK compuesta | 1 |
| role_permissions | role_id FK, permission_id FK, PK compuesta | 1 |
| sessions | id/digest de sesión, user_id FK, creación, último uso, expiración, revocación | 1 |
| audit_logs | id, actor_id opcional, acción, entidad, entity_id, fecha, resultado, datos anteriores/nuevos permitidos, correlation_id | 1–2 |
| categories | id, nombre, parent_id FK opcional, activo | 2 |
| incidents | id, ticket_number, título, descripción, solicitante, responsable, categoría, impacto, urgencia, prioridad, estado, resolución, fechas, versión | 2 |
| comments | id, incident_id FK, author_id FK, contenido, visibilidad, fecha | 2 |
| attachments | id, incident_id FK, uploader_id, storage_key único, checksum, MIME, tamaño, estado de análisis, fecha | 2 |
| incident_history | id, incident_id FK, actor_id FK, acción, valores anteriores/nuevos, motivo, fecha | 2 |
| sla_policies | id, prioridad, versión, vigencia, calendario, tiempos, reglas de pausa | 3 |
| incident_sla | id, incident_id FK, policy_id FK, inicio, vencimientos, pausas, resultado, periodo | 3 |
| notification_outbox | id, event_key único por destinatario/evento, incident_id opcional, destinatario, tipo, estado, intentos, siguiente intento, fecha | 3 |

Se añadirán tablas o registros auxiliares para credenciales MFA y recuperación con secretos protegidos y expiración, y para intervalos de pausa SLA cuando sean necesarios. No se publican esquemas ejecutables ni migraciones en este documento.

### 7.3 Entidad principal: incidents

| Campo | Tipo lógico | Restricción |
|---|---|---|
| id | UUID | PK |
| ticket_number | VARCHAR | Único; ejemplo INC-2026-000042 |
| title | VARCHAR(200) | Obligatorio |
| description | TEXT | Obligatorio |
| requester_id | UUID | FK, obligatorio |
| assignee_id | UUID | FK, opcional al registro |
| category_id | UUID | FK; validar al clasificar |
| impact | SMALLINT | 1 a 3 |
| urgency | SMALLINT | 1 a 3 |
| priority | SMALLINT | 1 a 4 (P1 más crítica) |
| status | VARCHAR | Estado permitido |
| resolution | TEXT | Obligatorio para resuelto/cerrado |
| created_at, updated_at | TIMESTAMPTZ | Obligatorios |
| first_response_at, resolved_at, closed_at | TIMESTAMPTZ | Opcionales según estado |
| version | INTEGER | Control optimista de concurrencia |

La codificación de impacto/urgencia será 1=bajo/a, 2=medio/a, 3=alto/a; prioridad 1 es P1. No se deduce prioridad por suma: se aplica la matriz. Índices en código, solicitante, técnico, estado, prioridad, categoría y fechas de consulta, además de claves FK según patrones de acceso. Auditar cambios en la misma transacción que la operación y usar versión para rechazar ediciones simultáneas obsoletas (solicitar recarga). El SLA mantendrá referencia a política versionada, con historial de periodos; no se recalcula retroactivamente sin política y evidencia.

## 8. Auditoría y trazabilidad

Separar historial funcional visible según permisos y auditoría de seguridad restringida. Incluir actor (usuario/sistema/desconocido según evento), fecha UTC, acción, entidad, resultado, valores permitidos antes/después, motivo y correlación. Registrar autenticación exitosa/fallida, revocaciones, cambios de usuarios/permisos, estados, prioridad, asignaciones, reaperturas, exportaciones y configuración. Alertar eventos anómalos.

Auditoría de solo inserción para las cuentas de ejecución; cuenta de migraciones separada; copias externas protegidas. No constituye inmutabilidad absoluta frente a un administrador de base privilegiado; limitar accesos y conservar copias verificables. Nunca registrar contraseñas, tokens, secretos, archivos o contenido innecesariamente sensible. Para cambios críticos, fallo del registro obligatorio revierte el cambio. Eventos de denegación o fallos de autenticación se registran por un mecanismo independiente que no dependa de confirmar una transacción fallida; alertar si el registro no está disponible. Retención inicial propuesta: 12 meses, sujeta a política de datos y necesidades legales.

## 9. Seguridad — OWASP Top 10:2025

La siguiente matriz es objetivo de diseño, no evidencia de cumplimiento ni certificación. Verificar con OWASP ASVS, revisión del modelo de amenazas, pruebas de abuso y validación independiente antes de producción.

| Categoría OWASP | Controles | Evidencia prevista |
|---|---|---|
| A01 Broken Access Control | RBAC y validación de recurso/propiedad por operación; mínimo privilegio | Pruebas de escalada horizontal/vertical, IDOR y acceso directo a rutas |
| A02 Security Misconfiguration | HTTPS, redes privadas, configuración por ambiente, errores seguros y cabeceras | Pruebas de configuración y puertos, ZAP |
| A03 Software Supply Chain Failures | Dependencias/versiones controladas, artefactos de confianza, SBOM y revisión CI | pip-audit, Trivy, registro de dependencias y revisión |
| A04 Cryptographic Failures | TLS, Argon2id, gestión de secretos y cifrado de respaldos | Inspección de configuración, hash y prueba de restauración segura |
| A05 Injection | SQL parametrizado, validación, escape de salida, protección XSS | Casos de SQLi/XSS en entradas, Bandit/ZAP |
| A06 Insecure Design | Modelado de amenazas, límites, transiciones, concurrencia y política de archivos | Revisión de diseño y casos de abuso |
| A07 Authentication Failures | MFA, sesiones seguras/revocables, límites, recuperación de cuenta | Pruebas de autenticación, revocación y fijación de sesión |
| A08 Software or Data Integrity Failures | CI protegida, verificación de imágenes/artefactos, integridad de archivos, migraciones revisadas | Pruebas de integridad y cadena de entrega |
| A09 Security Logging and Alerting Failures | Auditoría filtrada, alarmas, correlación de eventos, monitoreo | Prueba de alerta y registros sin secretos |
| A10 Mishandling of Exceptional Conditions | Rollback, límites, manejo centralizado, timeouts y fallos seguros | Inyección de fallas y verificación de ausencia de trazas sensibles |

Adjuntos (etapa 2): hasta 10 MB por archivo inicialmente, permitir PDF, PNG, JPG y TXT, verificar MIME y contenido real, poner en cuarentena hasta análisis antimalware satisfactorio, almacenar fuera del directorio web, usar identificadores no controlados por cliente y comprobar el permiso actual antes de descargar. Limitar también cuota total y frecuencia; no procesar contenido activo en el navegador sin protección. No permitir adjuntos si el análisis requerido no está disponible. Los valores de cuota final y retención se acordarán con la empresa.

Notificaciones (etapa 3): outbox en transacción de negocio, reintentos con espera incremental, límite y estado fallido visible; envío al menos una vez, clave de evento y deduplicación razonable (SMTP no garantiza entrega exactamente una vez). No incluir datos sensibles en asuntos o cuerpos.

## 10. Pruebas, requisitos no funcionales y continuidad

| Prueba | Herramienta / método | Casos mínimos |
|---|---|---|
| Unidad | Pytest | Nueve combinaciones de prioridad, transiciones, reglas de acceso, calendario y pausas SLA |
| Integración | Pytest + PostgreSQL | Migraciones, FK, restricciones, rollback, concurrencia, outbox |
| API | HTTPX | Sesiones, CSRF, roles, aislamiento de recursos, validación, estados de error |
| End-to-end | Playwright | Usuario registra, supervisor asigna, técnico resuelve, usuario cierra; flujo de identidad desde etapa 1 |
| Código/dependencias/imágenes | Bandit, pip-audit, Trivy | Escaneo en CI; revisión de hallazgos |
| Dinámica | OWASP ZAP y casos de abuso manuales | Pruebas autorizadas del entorno de pruebas, sin datos reales |
| Rendimiento | Locust | 50 usuarios concurrentes con mezcla representativa y medición de errores y latencia |
| Recuperación | Restauración aislada | Base, adjuntos, configuración y consistencia; comprobar RPO/RTO |

Metas: cobertura general >=80 %, reglas críticas >=95 %, cero vulnerabilidades críticas o altas conocidas sin resolver como condición de salida, P95 <=500 ms de operaciones habituales (excluye archivos grandes y correo asíncrono; validar con carga y ambiente declarados). Las pruebas comienzan en etapa 1; cobertura no sustituye calidad. CI bloquea promoción ante pruebas obligatorias fallidas o hallazgos críticos/altos sin resolver.

| Continuidad | Objetivo inicial |
|---|---|
| Disponibilidad mensual | 99,5 % (objetivo, no garantía) |
| RPO | 1 h |
| RTO | 4 h |
| Copias completas | Diarias, cifradas y externas |
| WAL | Archivado continuo externo |
| Restauración | Prueba mensual y antes del piloto |
| Monitoreo | Disponibilidad, errores, disco, CPU, RAM, DB, backups, cola y seguridad |

La estrategia debe incluir adjuntos y configuración, no solo base de datos, y una restauración coherente entre ellos. Un volumen persistente no sustituye un respaldo. Los objetivos dependen de alojamiento, almacenamiento externo y recursos operativos confirmados.

## 11. Registro de riesgos inicial

Escala probabilidad (P) e impacto (I): 1 a 5. P×I: bajo 1–4, medio 5–9, alto 10–15, crítico 16–25. Estimaciones previas a controles; reevaluar al cerrar cada etapa. Responsables por función, aún no asignados a personas.

| ID | Riesgo | P | I | Nivel | Mitigación / responsable |
|---|---|---:|---:|---|---|
| R1 | Acceso no autorizado a incidentes | 3 | 5 | 15 Alto | RBAC y pruebas negativas; desarrollo/seguridad |
| R2 | Pérdida de información | 3 | 5 | 15 Alto | Copias externas, WAL y restauración; operaciones |
| R3 | Crecimiento no controlado del alcance | 4 | 4 | 16 Crítico | Etapas y aprobación de cambios; responsable del proyecto |
| R4 | Robo de credenciales | 3 | 4 | 12 Alto | MFA, Argon2id, sesiones y alertas; seguridad |
| R5 | Incumplimiento de SLA | 3 | 4 | 12 Alto | Calendario, alertas y escalamiento; supervisor |
| R6 | Caída del servidor | 2 | 5 | 10 Alto | Monitoreo, recuperación y evaluar redundancia; operaciones |
| R7 | Ediciones simultáneas conflictivas | 3 | 3 | 9 Medio | Transacciones y versiones; desarrollo |
| R8 | Baja adopción | 4 | 3 | 12 Alto | Formularios claros, entrenamiento y piloto; supervisor |
| R9 | Dependencias comprometidas | 2 | 4 | 8 Medio | SBOM, escaneo y actualizaciones; desarrollo/seguridad |
| R10 | Fallos en notificaciones | 2 | 3 | 6 Medio | Outbox, reintentos, alertas y bandeja; operaciones |
| R11 | Adjuntos maliciosos o exposición de datos sensibles | 3 | 4 | 12 Alto | Cuarentena, análisis, permisos, retención y minimización; seguridad |

R11 explicita un riesgo ya implícito en el diseño de adjuntos. En etapa 1, atender primero R1 (infraestructura de autorización), R3, R4 y R9; iniciar R2 y R6 con decisiones de infraestructura y persistencia.

## 12. Backlog global priorizado y criterios de aceptación

Must = imprescindible para producción; Should = importante, no bloqueante si se difiere de manera explícita; Could = mejora posterior; Won't = excluido (sección 1.2). Las historias se ordenan por etapa y dependencia. Criterios de etapa 1 ampliados en sección 2.3; ninguna historia se considera ejecutada.

| ID | Historia | Prioridad | Etapa | Puntos | Criterio de aceptación |
|---|---|---|---:|---:|---|
| HU-01 | Infraestructura reproducible | Must | 1 | 5 | Despliegue limpio, HTTPS, salud y DB no pública. |
| HU-02 | Modelo de datos y migraciones | Must | 1 | 5 | Migraciones iniciales y restricciones verificadas. |
| HU-03 | Autenticación segura | Must | 1 | 8 | Acceso válido, rechazo inválido, MFA y sesiones revocables. |
| HU-04 | Roles y permisos | Must | 1 | 8 | Denegación de acciones no autorizadas y prueba de aislamiento; completar prueba sobre tickets en etapa 2. |
| HU-05 | Administración de usuarios | Must | 1 | 5 | Crear/desactivar usuarios, gestionar roles y revocar sesiones; auditoría. |
| HU-06 | Registro de incidentes | Must | 2 | 5 | Crear ticket con código único, fecha, estado, propietario e historial/auditoría en una transacción. |
| HU-07 | Clasificación y prioridad | Must | 2 | 5 | Las 9 combinaciones coinciden con la matriz; correcciones autorizadas y auditadas. |
| HU-08 | Asignación | Must | 2 | 5 | Supervisor asigna/reasigna a técnico activo; el técnico ve solo tickets permitidos; historial. |
| HU-09 | Ciclo de vida | Must | 2 | 8 | Transiciones válidas, rechazo de inválidas, resolución obligatoria, cierre y reapertura justificada, protección de concurrencia. |
| HU-10 | Comentarios y adjuntos | Must | 2 | 8 | Permisos, visibilidad interna, límites de archivos, análisis y descarga autorizada. |
| HU-11 | Auditoría funcional | Must | 2 | 8 | Cambios críticos registran actor, fecha, entidad y valores permitidos; rollback si falla auditoría obligatoria. |
| HU-12 | Motor SLA | Must | 3 | 8 | Vencimientos por prioridad/calendario, pausas permitidas, incumplimientos y versiones verificados. |
| HU-13 | Alertas y escalamiento | Must | 3 | 8 | Eventos y umbrales generan avisos, fallos SMTP reintentan sin perder tickets. |
| HU-14 | Búsqueda y filtros | Must | 3 | 5 | Búsqueda por estado, prioridad, categoría y fechas sin revelar recursos ajenos. |
| HU-15 | Panel de indicadores | Should | 3 | 5 | Valores concuerdan con datos y periodo de prueba, según permisos. |
| HU-16 | Exportación CSV | Should | 3 | 3 | Solo datos autorizados; neutralizar fórmulas y auditar exportaciones. |
| HU-17 | Controles OWASP integrales | Must | 4 | 8 | Verificación de controles y ausencia de vulnerabilidades críticas/altas conocidas sin resolver. |
| HU-18 | Pruebas y CI/CD integral | Must | 4 | 8 | Pruebas obligatorias, puertas CI, evidencia de cobertura y rendimiento. |
| HU-19 | Respaldos y recuperación | Must | 4 | 5 | Restauración aislada e integridad comprobada con RPO/RTO medidos. |
| HU-20 | Aceptación y capacitación | Must | 4 | 5 | Representantes de cada rol completan flujos y validan piloto; autorización antes de producción. |
| HU-21 | Base de conocimiento | Could | 5 | 5 | Publicación aprobada, búsqueda y visibilidad autorizada. |
| HU-22 | SSO corporativo | Could | 5 | 8 | Integración con IdP compatible y permisos locales verificados; adelantar si es requisito obligatorio. |

### 12.1 Hoja de ruta

| Etapa | Semanas tentativas | Puntos | Resultado / condición de avance |
|---|---|---:|---|
| **1 Fundamentos e identidad** | **1–2** | **31** | **Puerta de salida de sección 2.6; no hay flujo de incidentes operativo.** |
| 2 Gestión de incidentes | 3–4 | 39 | Registro, matriz, asignación, estados, comentarios y auditoría funcional; demostrar usuario → técnico y resolución. |
| 3 Servicio y seguimiento | 5–6 | 29 | SLA, avisos, escalamiento, filtros y reportes Should; validar calendario y SMTP. |
| 4 Calidad final y piloto | 7–8 | 26 | Seguridad integral, carga, recuperación, aceptación y aprobación de salida a producción. |
| Total MVP + Should | 8 | 125 | 18 historias Must (117 puntos) y 2 Should (8 puntos). |
| 5 Evolución | Por definir | 13 | 2 Could opcionales. |

La propuesta de ocho semanas no es compromiso contractual, y los puntos no prueban que el equipo pueda terminar en ese tiempo. Las puertas de seguridad se aplican desde etapa 1; la etapa 4 consolida evidencia final en lugar de postergar seguridad.

## 13. Indicadores y operación

| Indicador | Definición operacional |
|---|---|
| Incidentes abiertos y P1 | Tickets no resueltos/cerrados al corte; contar P1 dentro de ese conjunto |
| Tiempo de primera respuesta | Diferencia entre registro y primera respuesta humana, en calendario SLA |
| Tiempo medio de resolución | Promedio de tiempos hasta restablecimiento documentado, con reglas SLA aplicadas |
| Cumplimiento SLA | Porcentaje de objetivos aplicables cumplidos entre los finalizados/vencidos del periodo; separar respuesta y resolución |
| Reaperturas | Proporción de incidentes resueltos del periodo que se reabren; definir ventana de medición |
| Carga y antigüedad | Incidentes abiertos por técnico/estado y tiempo desde creación |
| Tendencia | Registrados vs. resueltos por periodo y prioridad |

Los indicadores solo usan datos autorizados, permiten filtros por fechas y prioridad, y sus definiciones deben acordarse antes del panel. Cualquier valor visto en demostraciones anteriores es ficticio, no rendimiento observado.

## 14. Definición de terminado global

- Criterios de aceptación y revisión técnica superados; cambios versionados.
- Pruebas unitarias, integración, API y UI relevantes pasan; controles de seguridad y permisos verificados.
- Auditoría cuando corresponda, documentación, migraciones y recuperación comprobadas.
- Sin vulnerabilidades críticas/altas conocidas pendientes.
- Evidencias y desviaciones documentadas; aceptación en ambiente de pruebas.
- Antes de producción: responsables, horarios/SLA, datos, continuidad, monitoreo, piloto y capacitación confirmados.

## 15. Decisiones y supuestos pendientes

El solicitante aprobó el diseño general. No se registraron selecciones específicas de infraestructura, identidad corporativa, calendarios ni compromisos de servicio. Se conservan las propuestas originales como base, no como hechos ya validados.

| Decisión | Base de trabajo / pendiente | Momento límite |
|---|---|---|
| Arquitectura y frontend | Monolito FastAPI, Jinja2 + HTMX; sin cambios | Aprobado como diseño |
| Alojamiento | Local vs nube, servidor/OS, red, certificados, dominio y responsables | Antes de definir despliegue final; entorno de desarrollo en etapa 1 |
| Identidad | Cuentas locales + MFA como base; confirmar políticas e IdP corporativo | Antes de HU-03 |
| Secretos y recuperación de cuentas | Canal, gestión de secretos, parámetros de sesiones/MFA y responsable | Etapa 1 |
| SLA | Tabla propuesta; confirmar plazos, horario, festivos, guardia P1, pausas, reaperturas y escalamiento | Antes de HU-12 |
| Correo | SMTP, remitente, credenciales, alertas y responsables | Antes de HU-13 |
| Datos | Retención de 12 meses propuesta, protección y minimización, tratamiento de adjuntos | Antes de piloto; requisitos de adjuntos antes de HU-10 |
| Capacidad | Dimensionamiento preliminar y estimación de sprints sin mediciones | Validar rendimiento antes de producción |
| Asignación | Manual por supervisor en MVP, no algoritmo | Base del diseño; revisar en piloto |
| Organización | Equipo, responsables, aprobador de cada etapa y presupuesto | Antes de planificar ejecución |

### 15.1 Precisiones incorporadas al consolidar

La etapa 1 se interpreta como el sprint 1 (31 puntos); se delimita el esquema inicial, la aplicación de seguridad y CI desde esa etapa y el cierre de los flujos de tickets en etapa 2. Se explicita el cambio de roles con revocación de sesiones, la diferencia entre pruebas de permisos de infraestructura y pruebas de tickets, el acceso a tickets propios cuando un técnico/administrador actúa como solicitante, el tratamiento de auditoría sensible, la relación versionada del SLA y el riesgo de adjuntos. Se incorpora una puerta de aceptación antes de avanzar. Estas son precisiones de diseño, no trabajos ejecutados.

## 16. Referencias de diseño

Referencias incluidas en el diseño original para consulta durante implementación; no se afirma haber realizado una nueva comprobación externa ni una auditoría:

- PeopleCert — ITIL: https://www.peoplecert.org/
- OWASP Top 10:2025: https://owasp.org/Top10/2025/
- OWASP ASVS: https://owasp.org/www-project-application-security-verification-standard/
- FastAPI: https://fastapi.tiangolo.com/
- PostgreSQL: https://www.postgresql.org/docs/
- Docker: https://docs.docker.com/
- Pytest: https://docs.pytest.org/

---

**Estado final de esta especificación:** diseño base aprobado y consolidado. Etapa 1 delimitada para ejecución futura. No se ha escrito código de aplicación, creado infraestructura ni ejecutado pruebas. Las decisiones pendientes se resolverán en el momento indicado para evitar bloquear innecesariamente el trabajo o dar por aprobados compromisos operativos no confirmados.
