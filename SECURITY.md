# Política de seguridad — etapa 1

## Excepción temporal de vulnerabilidades sin corrección

- **Fecha de aceptación:** 2026-12-27 (hora de Perú).
- **Fecha límite de revisión:** 2027-01-10; revisar antes si se publica una corrección, cambia la exposición o aparece evidencia de explotación.
- **Responsable de revisión:** responsable técnico/seguridad del proyecto (debe asignarse nominalmente).
- **Alcance:** imagen `mesa-etapa1-app:stage1` y su uso de desarrollo/pruebas de la etapa 1. Esta excepción no autoriza un despliegue en producción.

### Evidencia y motivo

En CI se detectaron 53 vulnerabilidades HIGH y 0 CRITICAL en paquetes de Debian, sin versión corregida informada por Trivy. Se actualizó la base oficial a `python:3.12.16-slim-trixie`, se ejecutó `apt-get update` y `apt-get upgrade` y se reconstruyó con `docker compose build --pull --no-cache`. APT informó 0 paquetes actualizados y 0 pendientes; Trivy volvió a detectar 53 HIGH y 0 CRITICAL en Debian 13.8, con la columna de versión corregida vacía.

Evidencia: [ejecución CI #8](https://github.com/R00CKIN/mesa-ayuda/actions/runs/52202499887/job/161427327462), commit `d0bc9d786bde48822bd91efd22244049459d9994`. El arranque, HTTPS, aislamiento del puerto de PostgreSQL y persistencia de los cuatro roles pasaron; falló el escaneo de Trivy.

No se puede instalar una corrección que todavía no está disponible para estos paquetes según el escáner y los repositorios de la distribución. La excepción evita bloquear la integración solamente por hallazgos sin parche; no significa que las vulnerabilidades sean falsos positivos, estén mitigadas o no sean explotables.

### Riesgo residual y controles

Las vulnerabilidades sin parche pueden permitir, según cada CVE y las condiciones de explotación, escalada de privilegios, exposición de información o afectación a disponibilidad e integridad. Se mantienen la ejecución de la aplicación como UID 10001 sin privilegios de root, la red privada de PostgreSQL sin puerto publicado y los controles existentes de autenticación, permisos y pruebas. Estos controles reducen la exposición, pero no garantizan ausencia de explotación.

CI ejecuta dos escaneos de la misma imagen:
1. Informe completo: todas las severidades, con y sin corrección (`ignore-unfixed: false`, `exit-code: 0` para hallazgos). Los errores operativos del escáner no quedan silenciados.
2. Bloqueo: HIGH y CRITICAL con corrección disponible (`ignore-unfixed: true`, `exit-code: 1`). No existe una lista de CVE excluidas permanentemente. Las vulnerabilidades con corrección disponible siguen bloqueando CI.

El filtro técnico del segundo paso afecta a todos los paquetes de la imagen, no solo a Debian. Cualquier nuevo HIGH o CRITICAL sin corrección debe revisarse en el informe completo y evaluarse individualmente; la aceptación documentada se refiere únicamente al conjunto observado en Debian. Las vulnerabilidades con parche deben resolverse, no ignorarse.

### Revisión y cierre

- Revisar el informe completo en cada ejecución y, a más tardar, en la fecha indicada.
- Consultar los avisos de Debian y Trivy; actualizar la base y reconstruir sin caché, verificando ambos escaneos.
- Si aparece una versión corregida HIGH/CRITICAL, el bloqueo debe fallar hasta actualizar o aplicar una solución validada. No desactivar el bloqueo.
- Retirar la excepción cuando dejen de existir los hallazgos sin parche; si siguen presentes al vencimiento, reevaluar y documentar explícitamente cualquier renovación antes de continuar.
- Evaluar de nuevo el riesgo antes de producción. No aprobar producción basándose solo en un CI verde.
