# FCC–UNMSM · Contexto del proyecto

Actualizado el **21 de noviembre de 2026** (Lima). Los cambios de esta jornada están en [Avance del sábado 21](avance_sabado_21.md).

## Alcance y estado

El sistema de programación académica de la Facultad de Ciencias Contables tiene como frente activo **F4.1 · Instrumento de disponibilidad docente (Módulo 1)**. La referencia funcional actual es el **F-03, «Propuesta de asignaturas para la carga académica 2026-II»**. El proyecto reúne una ficha para el docente y un portal para el responsable.

La ficha y el portal están implementados y probados localmente. Para el **hito H4** queda validar la versión actual del instrumento y el recorrido de guardado, envío y recepción con el área responsable. Las **guías F4.3** están pospuestas por indicación del usuario. El piloto con docentes y la prueba de restauración de respaldos corresponden a **F5**. El **Módulo 2 · Programación académica** permanece en pausa.

## Ficha docente

La ficha usa una página con desplazamiento vertical, índice en escritorio, selector en móvil y enlaces de corrección. El primer guardado habilita las demás secciones. El borrador admite campos pendientes y se recupera al volver a abrir la ficha.

| Sección | Comportamiento vigente |
| --- | --- |
| Datos del docente | Nombre y código de solo lectura. El docente completa categoría, dedicación DE, TC o TP, horas de dedicación enteras, teléfono y correo. |
| A. Asignaturas propuestas | Tabla por prioridad con turno MAÑANA, TARDE o NOCHE y plan 2018, 2022, 2023, 2025 o 2026. Muestra cinco filas para DE y TC y cuatro para TP. El envío exige turno y plan para las propuestas nuevas. El catálogo puede configurarse por periodo y usa el compartido cuando el periodo carece de oferta propia. |
| B. Horario tentativo | Disponibilidad general de lunes a viernes, con tres franjas por turno y contador de días distintos. Solo se habilitan los turnos guardados en A. Si se retira un turno de las propuestas, se señalan las franjas que el docente debe desmarcar. Las cinco jornadas para DE y TC y las cuatro para TP son referencias del formato. |
| 2. Carga no lectiva | Aplica a DE y TC. Reúne Investigación, CERSEU y Gestión administrativa. Calcula THI y THCNL y muestra como THGA el total de gestión que declara el docente. Los campos, topes y validaciones vigentes se detallan en el [avance del sábado 21](avance_sabado_21.md). |
| Revisión, envío y ficha recibida | El resumen muestra la información guardada y enlaza las observaciones con su sección. El envío crea una revisión de solo lectura con número y fecha. La ficha recibida se mantiene disponible si se abre un nuevo borrador o cambia el catálogo. |

Las alternativas semanales por asignatura siguen disponibles en la consulta histórica de las revisiones que las registraron. El formulario actual recoge el horario general en B. El último guardado (`actualizada_en`) y el envío se registran por separado y se presentan en hora de Lima. Cambiar a TP oculta la carga no lectiva. Al volver a DE o TC se recupera lo guardado.

**DE** significa dedicación exclusiva, **TC** tiempo completo y **TP** tiempo parcial.

## Portal del responsable

- **Preparar recopilación.** Permite usar un periodo existente o crear uno nuevo, convocar docentes, registrar a un docente nuevo, activar o desactivar convocatorias y buscar o registrar asignaturas en el catálogo compartido. El acceso del docente requiere una cuenta vinculada.
- **Seguimiento.** Muestra convocados, recibidos y pendientes. Permite buscar por nombre o código, filtrar por estado y consultar exactamente la revisión enviada. El CSV aplica los filtros y usa la última revisión recibida.
- **Estado e historial.** Permite abrir, cerrar y reabrir una recopilación con los permisos correspondientes. El cierre bloquea las escrituras docentes y conserva la consulta de lo recibido. La reapertura requiere un motivo. El historial registra las escrituras y las transiciones de estado con actor, fecha, periodo y objeto.

## Entorno local y demostración

| Acceso | Uso |
| --- | --- |
| [Aplicación local · 5173](http://127.0.0.1:5173/) | Login, ficha y portal. El entorno local usa PostgreSQL. |
| [Demo temporal · 5174](http://127.0.0.1:5174/) | Recorrido de prueba con docente y responsable, catálogo ficticio y SQLite en memoria. |
| [Administración Django · 8000](http://127.0.0.1:8000/admin/) | Administración local de datos, cuentas y permisos. |

Desde la raíz del repositorio:

```powershell
docker compose up -d db backend frontend
node .\demo-temporal.mjs iniciar
node .\demo-temporal.mjs detener
```

Los dos comandos de la demo sirven para iniciar y cerrar pruebas. Al iniciar, el comando muestra las credenciales vigentes de ambos roles. La demo vence a las **dos horas** y al cerrarse descarta sus datos, cuentas y sesiones. Si ya hay una instancia activa, `iniciar` devuelve sus accesos. Los cambios de código se incorporan cuando se crea una instancia nueva. Para probar ambos roles en paralelo, usar perfiles de navegador separados o una ventana privada para uno de ellos.

La ruta de la ficha es `/disponibilidad`. Admite `recopilacion`, `paso` (`datos`, `asignaturas`, `horario`, `carga`, `revision`) y `vista=recibida`. Si Docker no está en el PATH de Windows, se puede usar el ejecutable de Docker Desktop en `$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin\docker.exe`.

## Arquitectura y mantenimiento

React 19 con Vite en el frontend, Django con Python 3.12 en el backend y PostgreSQL 16, orquestados por [Docker Compose](compose.yaml). El proyecto también contiene el servicio `worker_programacion` del Módulo 2. La identidad usa guinda, dorado y Roboto con recursos y licencia en [frontend/public/identidad](frontend/public/identidad).

| Ruta del repositorio | Responsabilidad |
| --- | --- |
| [frontend/src/App.jsx](frontend/src/App.jsx) y [componentes](frontend/src/components) | Sesión, ficha del docente, navegación, revisión, ficha recibida y portal del responsable. |
| [backend/disponibilidad/views.py](backend/disponibilidad/views.py) | API, permisos, borrador, envío, consulta de revisiones, seguimiento y exportación. |
| [Carga no lectiva](backend/disponibilidad/carga_f03.py), [Horario tentativo](backend/disponibilidad/horario_tentativo.py) y [Preparación](backend/disponibilidad/gestion_preparacion.py) | Reglas y metadatos del F-03 y del portal del responsable. |
| [Modelos](backend/disponibilidad/models.py), [rutas](backend/config/urls.py) y [pruebas](backend/disponibilidad/tests.py) | Persistencia, contratos de API y regresiones del Módulo 1. |
| [backend/programacion](backend/programacion) | Programación académica, Módulo 2 en pausa. |

La API docente usa el prefijo `/api/disponibilidad/{recopilacion}/` para el borrador, cursos, horario, carga F-03 (`carga-no-lectiva/f03/`), revisión, envío, nueva revisión y ficha recibida. La gestión usa `/api/gestion/`. La sesión se consulta y administra en `/api/sesion/`. Mantener la autenticación, CSRF, la separación de permisos y la auditoría transaccional. Para pruebas se usa una base independiente o la demo temporal. Antes de editar, revisar `git status --short` y conservar el trabajo local.

## Evidencias y pendientes

- El 16 de noviembre se comprobó la integración de ambos roles con datos ficticios, incluidos envío, cierre, reapertura, consulta de revisiones y preparación de recopilaciones. El [CSV de la prueba integrada](evidencias/integracion-2026-11-16/disponibilidad-16.csv) corresponde a las alternativas semanales históricas.
- El 21 de noviembre se verificó el ajuste de la carga no lectiva con **59 pruebas de Django** en una base separada, ESLint, compilación de Vite y pruebas de interfaz en escritorio y móvil con respuestas de API simuladas. El detalle está en el [avance de la jornada](avance_sabado_21.md).
- El CSV actual exporta los bloques de las alternativas históricas. Queda pendiente definir la exportación de la cuadrícula B y su uso como insumo de programación.
- Para la validación del F-03 quedan por confirmar las cantidades exigidas de asignaturas y días, el catálogo oficial de categorías y la obligatoriedad de contacto, fecha, resoluciones e indicadores Sí/No. El H4 se evalúa con fichas DE, TC y TP, guardado parcial, envío, recepción y conservación de revisiones anteriores.

## Seguimiento del informe PPP

Para el informe PPP, distinguir la fecha prevista de F4.1 (semana 10, del 2 al 7 de noviembre), la integración local del 16 y el ajuste al F-03 del 21. La conciliación de los borradores y revisiones, las validaciones y las diferencias entre el prototipo y el análisis forman parte del avance documentado. La fecha de cierre de F4.1 sigue pendiente.
