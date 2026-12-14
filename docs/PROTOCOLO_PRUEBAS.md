# Protocolo y plan de pruebas del SGR (Evaluaciones 3 y 4)

Generado con `python manage.py protocolo_pruebas` el 13-12-2026. No se edita a mano: los datos de los casos, defectos y responsables están en `delegaciones_app/protocolo.py` y los resultados salen de ejecutar las pruebas automáticas.

## 1. Entorno de ejecución

| Campo | Valor |
|---|---|
| Fecha | 13-12-2026 |
| Python | 3.13.14 |
| Django | 5.2.20 |
| Base de datos de pruebas | sqlite3 (base temporal creada por el runner de Django) |
| Suite completa | 1018 pruebas, 0 con falla |

## Plan de pruebas (Evaluación 4)

### Objetivo

Verificar que el SGR cumple los requerimientos funcionales y no funcionales acordados con la Municipalidad de La Serena antes de la entrega: que cada perfil hace solo lo que le corresponde, que el cálculo de metas y del semáforo es correcto, que los flujos críticos funcionan en un navegador real y que el sistema responde con volumen de datos y varios usuarios.

### Alcance

Se prueba:

- Funcionalidades principales: ingreso y permisos por perfil, actividades y evidencias, revisión, metas y cumplimiento, Tubo, semáforo, dashboard, tablero, panel del funcionario, mensajes y mantenedores.
- Integración con la base de datos: modelos, migraciones, restricciones, cálculo de indicadores y auditoría (y la API interna de vistas y formularios).
- Interfaz y experiencia: recorridos en el navegador, mensajes explícitos, gráficos con tabla equivalente y diseño responsivo.

Fuera del alcance:

- Servicios externos (por ejemplo, el correo del municipio).
- El envío real de correo: en las pruebas se usa el backend de memoria de Django.
- La infraestructura de AWS (EC2, Nginx, Gunicorn, MySQL): la prueba de carga no se ejecuta contra el servidor de la evaluación.

### Estrategia

| Tipo de prueba | Herramienta | Justificación técnica | Dónde está |
|---|---|---|---|
| Unitarias y de integración | Django TestCase (manage.py test) | Ya existen y verifican cada regla de negocio y cada vista con la base de pruebas; se ejecutan en segundos en cada cambio. | delegaciones_app/test_*.py, gestion_app/test_*.py, api/test*.py |
| Funcionales y de regresión automatizadas | Selenium 4 (Chrome y Firefox sin interfaz) | Recorren los flujos críticos como lo haría un usuario, con el HTML, el JavaScript y los formularios reales, y detectan si un cambio rompe algo que ya funcionaba; por ejemplo, el porcentaje que no subía al confirmar una tarea del Tubo (DEF-14). | delegaciones_app/test_selenium.py (CP-SEL-001 a CP-SEL-009); docs/PRUEBAS_SELENIUM.md |
| Carga y rendimiento | cargar_volumen, test_carga.py y Locust | La comisión pidió ver el sistema con volumen; el semáforo y el dashboard agregan muchos datos, así que se mide que las consultas no crezcan con los datos (N+1) y cómo responde con 10, 25 y 50 usuarios simultáneos. | delegaciones_app/test_carga.py (CP-CAR-001 a CP-CAR-010); pruebas_carga/; docs/PRUEBAS_DE_CARGA.md |
| Manuales | Lista de verificación en el entorno desplegado | Lo que no conviene automatizar: correo real, respaldo en el servidor y revisión visual en distintos anchos. | Casos manuales de este protocolo |

### Herramientas

| Uso | Herramienta |
|---|---|
| Automatización | Django test runner, Selenium 4 (Selenium Manager descarga el driver) y Locust 2. |
| Gestión de pruebas y defectos | GitHub Issues con las etiquetas «defecto» y «critico», «mayor» o «menor». Mientras no se creen los issues, el mismo registro está en docs/DEFECTOS.md, generado desde este protocolo. |
| Evidencia | Capturas de Selenium en docs/resultados/selenium/ y CSV de Locust en docs/resultados/carga/. |

### Recursos

- Equipo de desarrollo y pruebas: los cuatro integrantes del grupo (responsable por área en la sección de casos).
- Equipo de desarrollo con Python 3.13, Chrome y Firefox (Firefox lo puede descargar Selenium Manager).
- Base de pruebas temporal de Django y, para la carga, una base SQLite separada con cargar_volumen.

### Cronograma por sprint

| Sprint | Actividades de prueba | Fechas | Responsable |
|---|---|---|---|
| Sprint 0 a Sprint 3 | Pruebas unitarias y de integración junto a cada historia; suite completa antes de cada entrega. | Por definir por el grupo | Por definir por el grupo |
| Sprint 4 «Calidad y entrega», semana 1 | Diseño de los casos E2E y de carga; datos de volumen con cargar_volumen. | Por definir por el grupo | Por definir por el grupo |
| Sprint 4, semana 2 | Automatización con Selenium y Locust; ejecución y registro de defectos. | Por definir por el grupo | Por definir por el grupo |
| Sprint 4, semana 3 | Corrección de defectos, regresión completa, informe de resultados y entrega. | Por definir por el grupo | Por definir por el grupo |

### Criterios de éxito

| Criterio | Resultado | Detalle |
|---|---|---|
| Todos los casos pasan | No cumple | Casos fallidos: CP-47 |
| Sin defectos críticos abiertos | Cumple | Ninguno |
| Funcionalidad crítica completamente probada: Inicio de sesión y permisos por perfil | Cumple | CP-01 Aprobado, CP-07 Aprobado, CP-08 Aprobado, CP-35 Aprobado, CP-36 Aprobado, CP-37 Aprobado |
| Funcionalidad crítica completamente probada: Registro de actividad con evidencia | Cumple | CP-23 Aprobado, CP-38 Aprobado |
| Funcionalidad crítica completamente probada: Aprobación y cálculo del porcentaje | Cumple | CP-10 Aprobado, CP-12 Aprobado, CP-13 Aprobado, CP-39 Aprobado |
| Funcionalidad crítica completamente probada: Tubo y confirmación de tareas | Cumple | CP-20 Aprobado, CP-21 Aprobado, CP-40 Aprobado |
| Funcionalidad crítica completamente probada: Panel del funcionario | Cumple | CP-41 Aprobado, CP-42 Aprobado, CP-43 Aprobado |

## 2. Indicadores de cobertura y resultados

| Indicador | Cantidad |
|---|---|
| Planificados | 48 |
| Ejecutados | 46 |
| Aprobados | 45 |
| Fallidos | 1 |
| Bloqueados | 0 |
| No ejecutados (manuales pendientes) | 2 |
| Defectos registrados | 37 |
| Defectos corregidos | 32 |
| Casos reejecutados tras corrección | 20 |
| Pruebas automáticas que respaldan casos | 147 |
| Requerimientos de la guía cubiertos | 13 |

### Cobertura por requerimiento de la guía

| Requerimiento | Descripción | RF | Casos | Estado |
|---|---|---|---|---|
| REQ-01 | Autenticación, roles y permisos | RF-001, RF-002 | CP-01, CP-29, CP-35, CP-36, CP-37 | Aprobado |
| REQ-02 | Contraseña temporal, cambio obligatorio en el primer ingreso y recuperación | RF-051 | CP-02, CP-03, CP-04, CP-05 | Con pendientes |
| REQ-03 | CRUD con validaciones de delegaciones, territorios, usuarios, cargos, roles, vecinos, juntas de vecinos, hitos, tipos y subtipos, metas y trimestres | RF-001 a RF-007, RF-055 a RF-058 | CP-25, CP-26, CP-27, CP-28 | Aprobado |
| REQ-04 | Actividades, gestiones sociales y evidencias; ingreso opcional al Tubo | RF-009, RF-012, RF-015, RF-059 | CP-23, CP-38 | Aprobado |
| REQ-05 | Metas por funcionario y trimestre con cantidad, ponderación y tope de 120 %; solo registros aprobados que ponderan | RF-007, RF-023, RF-024, RF-045 | CP-12, CP-13, CP-18, CP-39 | Aprobado |
| REQ-06 | Verificación: pendiente, aprobada, rechazada o más antecedentes; lo aprobado no se modifica | RF-013, RF-014, RF-052 | CP-09, CP-10, CP-11 | Aprobado |
| REQ-07 | Tubo de seguimiento y Tubo de cartas; toda la delegación consulta, cada uno modifica lo suyo no cerrado | RF-016 a RF-018, RF-053 | CP-20, CP-21, CP-40 | Aprobado |
| REQ-08 | Dashboard y semáforo por funcionario y delegación, con filtros y gráficos | RF-027 a RF-029, RF-060 | CP-30, CP-31, CP-32, CP-41, CP-42 | Con pendientes |
| REQ-09 | Fechas y códigos automáticos, autocompletado, búsqueda dinámica por código, RUT o nombre, filtros | RF-011, RF-032, RF-054, RF-062 | CP-19, CP-22, CP-24, CP-33 | Aprobado |
| REQ-10 | Reglas del cliente: delegado, nombre y teléfono, 7 diarias, cierre semanal, gestión previa, felicitaciones, ausencias | RF-040 a RF-047 | CP-14, CP-15, CP-16, CP-17, CP-43 | Aprobado |
| REQ-11 | Seguridad: hash, validación en servidor, autorización por rol y propiedad, sesiones, tokens, acceso a evidencias | RNF-004, RF-061 | CP-06, CP-07, CP-08 | Aprobado |
| REQ-12 | Entorno reproducible: respaldo y recuperación de datos y archivos | RNF-012 | CP-34 | Aprobado |
| REQ-13 | Evaluación 4: rendimiento con volumen de datos y usuarios simultáneos | RNF-002 | CP-44, CP-45, CP-46, CP-47, CP-48 | Con fallas |

## Informe de resultados (Evaluación 4)

Suite completa: 1018 pruebas, 0 con falla. Resultados por navegador de Selenium: [resultados/selenium/resumen.md](resultados/selenium/resumen.md). Mediciones de carga: [PRUEBAS_DE_CARGA.md](PRUEBAS_DE_CARGA.md).

| Caso | Nombre | Tipo | Estado | Resultado obtenido |
|---|---|---|---|---|
| CP-36 | Ingreso en el navegador | Funcional E2E (Selenium) | Aprobado | Coincide con lo esperado: 2 de 2 pruebas automáticas aprobadas. |
| CP-37 | Opciones de administración según el perfil, en el navegador | Funcional E2E (Selenium) | Aprobado | Coincide con lo esperado: 1 de 1 pruebas automáticas aprobadas. |
| CP-38 | Registrar actividad con evidencia e ingresarla al Tubo, en el navegador | Funcional E2E (Selenium) | Aprobado | Coincide con lo esperado: 1 de 1 pruebas automáticas aprobadas. |
| CP-39 | Aprobar y ver subir el porcentaje de la delegación | Regresión E2E (Selenium) | Aprobado | Coincide con lo esperado: 2 de 2 pruebas automáticas aprobadas. |
| CP-40 | Confirmar una tarea del Tubo y ver subir su ítem | Regresión E2E (Selenium) | Aprobado | Coincide con lo esperado: 2 de 2 pruebas automáticas aprobadas. |
| CP-41 | Panel del funcionario con metas, días restantes y gráficos | Funcional E2E (Selenium) | Aprobado | Coincide con lo esperado: 2 de 2 pruebas automáticas aprobadas. |
| CP-42 | Mensaje del Delegado al funcionario | Funcional E2E (Selenium) | Aprobado | Coincide con lo esperado: 1 de 1 pruebas automáticas aprobadas. |
| CP-43 | Tope de 7 ingresos diarios, en el navegador | Funcional E2E (Selenium) | Aprobado | Coincide con lo esperado: 1 de 1 pruebas automáticas aprobadas. |
| CP-44 | Carga de datos en volumen | Preparación de carga | Aprobado | Coincide con lo esperado: 5 de 5 pruebas automáticas aprobadas. |
| CP-45 | Consultas sin N+1 y tiempo de respuesta con volumen | Rendimiento | Aprobado | Coincide con lo esperado: 2 de 2 pruebas automáticas aprobadas. |
| CP-46 | Carga con 10 usuarios simultáneos (Locust) | Carga | Aprobado | 564 peticiones, 0 fallas; p95 global 350 ms; la página más lenta (Profesional: panel) 400 ms; ingreso 1.400 ms. |
| CP-47 | Carga con 25 y 50 usuarios simultáneos (Locust) | Carga | Fallido | Sin fallas en ninguna corrida. Con 25: todas las páginas cumplen salvo el ingreso (p95 3.700 ms). Con 50: el servidor de un proceso se satura (9,6 peticiones/s) y superan el límite los paneles, el tablero (8.500 ms), las actividades y el Tubo (DEF-16). Después de paginar (DEF-16), con 50 usuarios: las actividades bajan de 5.800 a 1.300 ms de p95 y de 575 a 62 KB, pero los paneles siguen sobre el límite (p95 6.000 ms) con el servidor de un proceso (usuarios_50_paginado_stats.csv). |
| CP-48 | Listado de actividades paginado | Rendimiento | Aprobado | Coincide con lo esperado: 3 de 3 pruebas automáticas aprobadas. |

Defectos de esta etapa (detalle en [DEFECTOS.md](DEFECTOS.md)):

| Defecto | Severidad | Caso | Descripción | Estado |
|---|---|---|---|---|
| DEF-14 | mayor | CP-40 | Al confirmar «Realizada» una tarea ingresada al Tubo desde una actividad, el porcentaje de la delegación no subía. | Corregido y verificado |
| DEF-15 | mayor | CP-45 | Paneles, semáforo, dashboard y tablero hacían una consulta por funcionario (N+1): el semáforo del Coordinador llegaba a 737 consultas. | Corregido y verificado |
| DEF-16 | mayor | CP-47 | El listado de actividades no tiene paginación: con el volumen de prueba la página del Delegado pesa 575 KB y crece con cada actividad. | Corregido y verificado |
| DEF-17 | menor | CP-37 | Al entrar por URL a una página no permitida, el sistema redirige al inicio con el aviso de permiso en vez de responder 403. | Corregido y verificado |
| DEF-18 | menor | CP-41 | La alerta «Avance bajo el umbral» mostraba los porcentajes con punto decimal («0.00 % frente a 25.81 %»), distinto del resto de la interfaz. | Corregido y verificado |
| DEF-19 | mayor | CP-36 | En la suite completa las 9 pruebas Selenium quedaban «no ejecutadas»: la clase fallaba en setUpClass con IntegrityError UNIQUE (django_content_type.app_label, django_content_type.model). Solas pasaban. | Corregido y verificado |
| DEF-20 | menor | CP-41 | El ritmo necesario decía «1 por semana (1 por día)» cuando faltaban 2 actividades en 24 días. | Corregido y verificado |
| DEF-21 | menor | CP-17 | En la misma pantalla aparecían tres porcentajes esperados distintos (75,00 %, 74,86 % y 74,73 %) sin explicación. | Corregido y verificado |
| DEF-22 | menor | CP-41 | La tarjeta «Aprobadas: N, suman al avance de las metas» del panel del Profesional contaba actividades de otros períodos. | Corregido y verificado |
| DEF-23 | menor | CP-23 | El «Recorrido» de la ficha de actividad no mostraba cuándo se ingresó al Tubo. | Corregido y verificado |
| DEF-24 | menor | CP-38 | Se informó que la lista «Tarea del tubo de trabajo vinculada» del formulario de actividad venía con una tarea elegida por defecto. | No reproducido |
| DEF-25 | mayor | CP-45 | Exportar un informe a Excel tardaba más de 100 s con 23.000 filas y superaba el tiempo límite de Gunicorn (30 s), que responde 502. | Corregido y verificado |
| DEF-26 | menor | CP-44 | Después de cargar_volumen --borrar, el comando no se podía volver a ejecutar si alguna cuenta de carga tenía eventos en la auditoría. | Corregido y verificado |
| DEF-27 | menor | CP-44 | La prueba CP-CAR-002 fallaba en MySQL: contaba 56 actividades en un solo día y el máximo es 7. | Corregido y verificado |
| DEF-28 | mayor | CP-21 | Por la API, un Profesional podía marcar su propia tarea del Tubo como «Realizada», algo que la web le prohíbe. | Corregido y verificado |
| DEF-29 | critico | CP-08 | Por la API, un Profesional podía mover sus tareas y actividades a otra delegación, cambiar el responsable de la tarea y vincular un vecino de otra delegación, cuyo nombre aparecía en la respuesta. | Corregido y verificado |
| DEF-30 | mayor | CP-07 | Cambiar la contraseña o desactivar al funcionario no cerraba las sesiones de la API: los tokens anteriores seguían sirviendo y se podían renovar. | Corregido y verificado |
| DEF-31 | mayor | CP-06 | El límite de solicitudes de la API (10 por minuto a /api/token/) se saltaba enviando una cabecera X-Forwarded-For distinta en cada solicitud. | Corregido y verificado |
| DEF-32 | mayor | CP-08 | GET /api/v1/funcionarios/ entregaba a un Profesional el nombre, cargo, delegación y estado de los funcionarios de todas las delegaciones. | Corregido y verificado |
| DEF-33 | menor | CP-07 | Swagger, ReDoc y el esquema OpenAPI se veían sin iniciar sesión, con todas las rutas de la API. | Corregido y verificado |
| DEF-34 | mayor | CP-45 | La matriz de cumplimiento por cargos tarda unos 7 s y hace unas 3.200 consultas con 481 funcionarios. | Abierto |
| DEF-35 | mayor | CP-48 | Informes, Tubo de seguimiento, solicitudes y alertas muestran todos los registros en una sola página. | Abierto |
| DEF-36 | menor | CP-32 | En el celular, la tabla del semáforo hace que toda la página se desplace 246 px hacia el lado. | Abierto |
| DEF-37 | menor | CP-36 | En Microsoft Edge, el campo de contraseña del ingreso muestra dos íconos de ojo. | Abierto |

## 3. Resumen de casos

| Código | Nombre | Req. | Prioridad | Tipo | Perfil | Estado | Defecto |
|---|---|---|---|---|---|---|---|
| CP-01 | Ingreso con credenciales válidas e inválidas | REQ-01 | Alta | Funcional positiva y negativa | Cualquiera | Aprobado | - |
| CP-02 | Crear usuario con contraseña temporal | REQ-02 | Alta | Funcional positiva | Administrador | Aprobado | - |
| CP-03 | Cambio obligatorio en el primer ingreso | REQ-02 | Alta | Seguridad | Profesional con contraseña temporal | Aprobado | - |
| CP-04 | Recuperación de contraseña con token que vence | REQ-02 | Alta | Seguridad | Sin sesión | Aprobado | - |
| CP-05 | Envío real del correo de recuperación (SMTP) | REQ-02 | Media | Configuración | Sin sesión | No ejecutado | - |
| CP-06 | Bloqueo de ingreso por intentos fallidos | REQ-11 | Alta | Seguridad | Sin sesión | Aprobado | DEF-09, DEF-12, DEF-31 |
| CP-07 | Contraseñas con hash, sesión que vence y vistas protegidas | REQ-11 | Alta | Seguridad | Cualquiera | Aprobado | DEF-30, DEF-33 |
| CP-08 | Autorización por perfil y control de acceso a evidencias | REQ-11 | Alta | Permisos | Profesional y usuario sin sesión | Aprobado | DEF-13, DEF-29, DEF-32 |
| CP-09 | Solicitar más antecedentes | REQ-06 | Alta | Funcional positiva y negativa | Delegado (revisor) y Profesional (autor) | Aprobado | - |
| CP-10 | Completar antecedentes y aprobar | REQ-06 | Alta | Funcional positiva | Profesional (autor) y Delegado | Aprobado | DEF-07 |
| CP-11 | Bloqueo posterior a la aprobación | REQ-06 | Alta | Funcional negativa | Profesional (autor) y Coordinador | Aprobado | - |
| CP-12 | Tope de cumplimiento de 120 % | REQ-05 | Alta | Cálculo / límite | Sistema | Aprobado | - |
| CP-13 | Solo cuentan registros aprobados que ponderan | REQ-05 | Alta | Cálculo | Sistema | Aprobado | - |
| CP-14 | Límite diario de siete actividades | REQ-10 | Alta | Límite | Profesional | Aprobado | - |
| CP-15 | Cierre semanal | REQ-10 | Alta | Límite | Profesional | Aprobado | - |
| CP-16 | Felicitaciones con respaldo formal | REQ-10 | Alta | Cálculo | Delegado (informa) y Coordinador (decide) | Aprobado | - |
| CP-17 | Ausencias ajustan el semáforo | REQ-10 | Alta | Cálculo | Delegado | Aprobado | DEF-21 |
| CP-18 | Meta única por funcionario e ítem del trimestre | REQ-05 | Media | Validación | Coordinador | Aprobado | - |
| CP-19 | Búsqueda dinámica por código, RUT o nombre | REQ-09 | Alta | Funcional positiva y negativa | Profesional de la delegación | Aprobado | - |
| CP-20 | Tubo de cartas | REQ-07 | Alta | Funcional positiva | Profesional | Aprobado | DEF-02, DEF-06, DEF-10, DEF-11 |
| CP-21 | Permisos del Tubo | REQ-07 | Alta | Permisos | Profesional compañero, responsable, Delegado y Coordinador | Aprobado | DEF-04, DEF-05, DEF-28 |
| CP-22 | Filtros del Tubo y RUT válido | REQ-09 | Media | Validación / filtros | Profesional | Aprobado | - |
| CP-23 | Actividad y gestión social ingresan o no al Tubo | REQ-04 | Alta | Funcional positiva | Delegado o Administrador (registro y aprobación) y Profesional | Aprobado | DEF-03, DEF-23 |
| CP-24 | Autocompletado desde el registro de vecinos | REQ-09 | Media | Funcional positiva y negativa | Profesional | Aprobado | - |
| CP-25 | Vecinos: RUT, unicidad y ámbito | REQ-03 | Alta | Validación / permisos | Coordinador y Delegado | Aprobado | - |
| CP-26 | Membresía y dirigencia en juntas de vecinos | REQ-03 | Alta | Validación | Coordinador o Delegado | Aprobado | - |
| CP-27 | Hitos con responsables | REQ-03 | Media | Funcional positiva y negativa | Coordinador | Aprobado | - |
| CP-28 | Territorios, tipos y subtipos de atención | REQ-03 | Media | Validación / permisos | Coordinador y Delegado | Aprobado | - |
| CP-29 | Permisos de los perfiles sobre las tablas nuevas | REQ-01 | Alta | Permisos | Todos | Aprobado | - |
| CP-30 | Dashboard con gráficos y tabla de datos | REQ-08 | Alta | Funcional positiva | Coordinador | Aprobado | - |
| CP-31 | Filtros y ámbito del dashboard | REQ-08 | Alta | Filtros / permisos | Delegado y Coordinador | Aprobado | - |
| CP-32 | Interfaz responsiva, legible y con identidad municipal | REQ-08 | Media | Usabilidad | Todos | No ejecutado | DEF-36 |
| CP-33 | Regresión: formulario del Tubo con calendario | REQ-09 | Baja | Regresión | Profesional | Aprobado | DEF-01 |
| CP-34 | Respaldo y recuperación | REQ-12 | Alta | Recuperación | Administrador del servidor | Aprobado | - |
| CP-35 | Matriz de accesos por perfil | REQ-01 | Alta | Permisos / seguridad | Administrador, Coordinador, Delegado, Profesional, sin sesión, sin perfil y funcionario desactivado | Aprobado | DEF-08 |
| CP-36 | Ingreso en el navegador | REQ-01 | Alta | Funcional E2E (Selenium) | Profesional | Aprobado | DEF-19, DEF-37 |
| CP-37 | Opciones de administración según el perfil, en el navegador | REQ-01 | Alta | Funcional E2E (Selenium) | Profesional | Aprobado | DEF-17 |
| CP-38 | Registrar actividad con evidencia e ingresarla al Tubo, en el navegador | REQ-04 | Alta | Funcional E2E (Selenium) | Profesional | Aprobado | DEF-24 |
| CP-39 | Aprobar y ver subir el porcentaje de la delegación | REQ-05 | Alta | Regresión E2E (Selenium) | Delegado | Aprobado | - |
| CP-40 | Confirmar una tarea del Tubo y ver subir su ítem | REQ-07 | Alta | Regresión E2E (Selenium) | Delegado | Aprobado | DEF-14 |
| CP-41 | Panel del funcionario con metas, días restantes y gráficos | REQ-08 | Alta | Funcional E2E (Selenium) | Profesional | Aprobado | DEF-18, DEF-20, DEF-22 |
| CP-42 | Mensaje del Delegado al funcionario | REQ-08 | Media | Funcional E2E (Selenium) | Delegado y Profesional | Aprobado | - |
| CP-43 | Tope de 7 ingresos diarios, en el navegador | REQ-10 | Alta | Funcional E2E (Selenium) | Profesional | Aprobado | - |
| CP-44 | Carga de datos en volumen | REQ-13 | Media | Preparación de carga | Administrador del servidor | Aprobado | DEF-26, DEF-27 |
| CP-45 | Consultas sin N+1 y tiempo de respuesta con volumen | REQ-13 | Alta | Rendimiento | Profesional, Delegado y Coordinador | Aprobado | DEF-15, DEF-25, DEF-34 |
| CP-46 | Carga con 10 usuarios simultáneos (Locust) | REQ-13 | Alta | Carga | 6 Profesionales, 3 Delegados y 1 Coordinación virtuales | Aprobado | - |
| CP-47 | Carga con 25 y 50 usuarios simultáneos (Locust) | REQ-13 | Media | Carga | 25 y 50 usuarios virtuales con la misma mezcla | Fallido | DEF-16 |
| CP-48 | Listado de actividades paginado | REQ-13 | Alta | Rendimiento | Coordinador | Aprobado | DEF-35 |

## 4. Fichas de los casos de prueba

### CP-01 · Ingreso con credenciales válidas e inválidas

| Campo | Detalle |
|---|---|
| Código | CP-01 |
| Nombre | Ingreso con credenciales válidas e inválidas |
| Requerimiento asociado | REQ-01: Autenticación, roles y permisos (RF-001, RF-002) |
| Prioridad | Alta |
| Tipo de prueba | Funcional positiva y negativa (automatizada) |
| Precondiciones | Usuario activo registrado. |
| Perfil de usuario | Cualquiera |
| Datos de prueba | Usuario válido / contraseña correcta e incorrecta. |
| Pasos | 1. Abrir /login/. 2. Ingresar usuario y contraseña correctos. 3. Cerrar sesión e ingresar con contraseña incorrecta. |
| Resultado esperado | Con credenciales correctas llega al panel de su perfil; con incorrectas ve un mensaje genérico y no ingresa. |
| Resultado obtenido | Coincide con lo esperado: 3 de 3 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_unit_autenticacion.ValidarCredencialesTests.test_login_con_usuario_y_contrasena_validos; test_unit_autenticacion.ValidarCredencialesTests.test_login_con_contrasena_incorrecta; test_unit_seguridad.AccesoPorPerfilTests.test_el_login_lleva_al_panel_de_cada_perfil |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-02 · Crear usuario con contraseña temporal

| Campo | Detalle |
|---|---|
| Código | CP-02 |
| Nombre | Crear usuario con contraseña temporal |
| Requerimiento asociado | REQ-02: Contraseña temporal, cambio obligatorio en el primer ingreso y recuperación (RF-051) |
| Prioridad | Alta |
| Tipo de prueba | Funcional positiva (automatizada) |
| Precondiciones | Sesión de administrador. |
| Perfil de usuario | Administrador |
| Datos de prueba | Usuario «nuevo.e3», cargo y rol funcionario; contraseña vacía o escrita. |
| Pasos | 1. Ir a Administración → Funcionarios y usuarios → Agregar. 2. Completar los datos dejando la contraseña vacía. 3. Guardar y leer el aviso. 4. Repetir escribiendo una contraseña. |
| Resultado esperado | Se crea la cuenta; el sistema muestra una sola vez la contraseña temporal generada; en ambos casos la cuenta queda marcada para cambiarla; la clave no queda en la auditoría. |
| Resultado obtenido | Coincide con lo esperado: 4 de 4 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.ContrasenaTemporalTests.test_crear_sin_contrasena_genera_una_temporal_y_la_muestra_una_vez; test_evaluacion3.ContrasenaTemporalTests.test_una_contrasena_escrita_al_crear_tambien_es_temporal; test_evaluacion3.ContrasenaTemporalTests.test_la_contrasena_temporal_es_aleatoria_y_robusta; test_evaluacion3.ContrasenaTemporalTests.test_restablecer_desde_la_edicion_genera_otra_temporal |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-03 · Cambio obligatorio en el primer ingreso

| Campo | Detalle |
|---|---|
| Código | CP-03 |
| Nombre | Cambio obligatorio en el primer ingreso |
| Requerimiento asociado | REQ-02: Contraseña temporal, cambio obligatorio en el primer ingreso y recuperación (RF-051) |
| Prioridad | Alta |
| Tipo de prueba | Seguridad (automatizada) |
| Precondiciones | Cuenta creada con contraseña temporal. |
| Perfil de usuario | Profesional con contraseña temporal |
| Datos de prueba | Clave temporal; nueva clave «Personal-Segura-2026» y una débil «123». |
| Pasos | 1. Ingresar con la clave temporal. 2. Intentar abrir Actividades, Tareas y el Dashboard. 3. Intentar una clave débil. 4. Cambiarla por una válida. 5. Abrir Actividades. |
| Resultado esperado | Toda página redirige a «Cambia tu contraseña temporal»; la clave débil se rechaza; tras el cambio el sistema se usa normalmente y el cambio queda auditado; se puede salir sin cambiarla. |
| Resultado obtenido | Coincide con lo esperado: 4 de 4 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.ContrasenaTemporalTests.test_el_primer_ingreso_obliga_a_cambiar_la_contrasena; test_evaluacion3.ContrasenaTemporalTests.test_cambiar_la_contrasena_libera_la_cuenta_y_queda_auditado; test_evaluacion3.ContrasenaTemporalTests.test_la_nueva_contrasena_debe_cumplir_las_reglas; test_evaluacion3.ContrasenaTemporalTests.test_con_contrasena_temporal_se_puede_cerrar_la_sesion |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-04 · Recuperación de contraseña con token que vence

| Campo | Detalle |
|---|---|
| Código | CP-04 |
| Nombre | Recuperación de contraseña con token que vence |
| Requerimiento asociado | REQ-02: Contraseña temporal, cambio obligatorio en el primer ingreso y recuperación (RF-051) |
| Prioridad | Alta |
| Tipo de prueba | Seguridad (automatizada) |
| Precondiciones | Cuenta activa con correo. |
| Perfil de usuario | Sin sesión |
| Datos de prueba | Correo registrado y uno desconocido. |
| Pasos | 1. En /login/ elegir «¿Olvidaste tu contraseña?». 2. Ingresar el correo. 3. Abrir el enlace y fijar la nueva clave. 4. Reusar el enlace. 5. Probar un enlace vencido y un correo desconocido. |
| Resultado esperado | Llega un correo con enlace de un solo uso que vence; la respuesta no revela si el correo existe; recuperar quita la marca de clave temporal. |
| Resultado obtenido | Coincide con lo esperado: 5 de 5 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_unit_seguridad.RecuperarContrasenaTests.test_flujo_completo_de_recuperacion; test_unit_seguridad.RecuperarContrasenaTests.test_el_enlace_no_sirve_dos_veces; test_unit_seguridad.RecuperarContrasenaTests.test_el_enlace_vence; test_unit_seguridad.RecuperarContrasenaTests.test_un_correo_desconocido_no_envia_nada_ni_lo_revela; test_evaluacion3.ContrasenaTemporalTests.test_recuperar_por_correo_quita_la_marca_temporal |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-05 · Envío real del correo de recuperación (SMTP)

| Campo | Detalle |
|---|---|
| Código | CP-05 |
| Nombre | Envío real del correo de recuperación (SMTP) |
| Requerimiento asociado | REQ-02: Contraseña temporal, cambio obligatorio en el primer ingreso y recuperación (RF-051) |
| Prioridad | Media |
| Tipo de prueba | Configuración (manual) |
| Precondiciones | Variables EMAIL_* configuradas en el .env del servidor. |
| Perfil de usuario | Sin sesión |
| Datos de prueba | Correo real de una cuenta demo. |
| Pasos | 1. Ejecutar python manage.py sendtestemail <correo>. 2. Solicitar la recuperación desde /recuperar/. 3. Revisar la bandeja de entrada. |
| Resultado esperado | El correo llega con el enlace y la vigencia; el enlace funciona. |
| Resultado obtenido | Pendiente: caso manual, lo ejecuta el equipo en el entorno desplegado. |
| Estado final | No ejecutado |
| Responsable | Por asignar |
| Fecha de ejecución | - |
| Evidencia | - |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-06 · Bloqueo de ingreso por intentos fallidos

| Campo | Detalle |
|---|---|
| Código | CP-06 |
| Nombre | Bloqueo de ingreso por intentos fallidos |
| Requerimiento asociado | REQ-11: Seguridad: hash, validación en servidor, autorización por rol y propiedad, sesiones, tokens, acceso a evidencias (RNF-004, RF-061) |
| Prioridad | Alta |
| Tipo de prueba | Seguridad (automatizada) |
| Precondiciones | LOGIN_MAX_INTENTOS = 3 en la prueba (5 por defecto). |
| Perfil de usuario | Sin sesión |
| Datos de prueba | Usuario existente con clave incorrecta y luego correcta. |
| Pasos | 1. Ingresar tres veces con clave incorrecta. 2. Ingresar con la clave correcta. 3. Ingresar con otra cuenta. 4. Detrás del proxy (LOGIN_IP_HEADER), fallar desde una IP e ingresar desde otra. 5. Sin LOGIN_IP_HEADER, cambiar la cabecera X-Real-IP en cada intento. |
| Resultado esperado | El cuarto intento se rechaza aunque la clave sea correcta y queda en la auditoría; otra cuenta no se ve afectada; un ingreso correcto reinicia el contador. Detrás del proxy el bloqueo es por usuario e IP real: quien falla desde otra IP no bloquea al dueño; sin configurar, la cabecera no se usa. |
| Resultado obtenido | Coincide con lo esperado: 6 de 6 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.BloqueoDeIngresoTests.test_tras_los_intentos_fallidos_se_bloquea_aunque_la_clave_sea_correcta; test_evaluacion3.BloqueoDeIngresoTests.test_el_bloqueo_no_afecta_a_otra_cuenta; test_evaluacion3.BloqueoDeIngresoTests.test_un_ingreso_correcto_reinicia_el_contador; test_evaluacion3.CacheCompartidaTests.test_en_el_servidor_la_cache_es_compartida_por_los_procesos; test_evaluacion3.BloqueoDeIngresoTests.test_detras_del_proxy_el_bloqueo_usa_la_ip_real; test_evaluacion3.BloqueoDeIngresoTests.test_sin_configurar_no_se_confia_en_la_cabecera |
| Defecto asociado | DEF-09, DEF-12, DEF-31 |
| Corrección | settings.py: caché en archivos compartida por todos los procesos del servidor (CACHE_DIR, por defecto .cache/).; cuentas.py y settings.py: con LOGIN_IP_HEADER (por ejemplo HTTP_X_REAL_IP, que Nginx sobrescribe) el bloqueo usa la IP real; sin configurar no se confía en la cabecera.; api/limites.py cuenta por la IP de cuentas._ip (LOGIN_IP_HEADER o REMOTE_ADDR). En el servidor, Nginx toma la IP real de CF-Connecting-IP solo desde las IP de Cloudflare y la entrega en X-Real-IP. |
| Reejecución | DEF-09: Aprobado; DEF-12: Aprobado; DEF-31: Aprobado |

### CP-07 · Contraseñas con hash, sesión que vence y vistas protegidas

| Campo | Detalle |
|---|---|
| Código | CP-07 |
| Nombre | Contraseñas con hash, sesión que vence y vistas protegidas |
| Requerimiento asociado | REQ-11: Seguridad: hash, validación en servidor, autorización por rol y propiedad, sesiones, tokens, acceso a evidencias (RNF-004, RF-061) |
| Prioridad | Alta |
| Tipo de prueba | Seguridad (automatizada) |
| Precondiciones | Usuarios creados. |
| Perfil de usuario | Cualquiera |
| Datos de prueba | Usuario de prueba. |
| Pasos | 1. Revisar el campo password del usuario en la base. 2. Dejar la sesión inactiva 30 minutos. 3. Abrir vistas internas sin sesión. 4. Buscar /admin/. |
| Resultado esperado | La clave se guarda como hash con algoritmo y sal; la sesión vence a los 30 min; sin sesión se pide ingresar; Django Admin no está publicado. |
| Resultado obtenido | Coincide con lo esperado: 4 de 4 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.ContrasenaTemporalTests.test_la_contrasena_se_guarda_como_hash; test_unit_seguridad.CierreDeSesionTests.test_la_sesion_vence_a_los_30_minutos_sin_actividad; test_integracion.AccesoAutenticadoTests.test_vistas_internas_exigen_inicio_de_sesion; test_unit_seguridad.AccesoPorPerfilTests.test_django_admin_no_esta_publicado |
| Defecto asociado | DEF-30, DEF-33 |
| Corrección | CHECK_REVOKE_TOKEN y CHECK_USER_IS_ACTIVE en SIMPLE_JWT; AutenticacionJWT rechaza a un funcionario desactivado; la renovación revisa la cuenta de nuevo.; /api/docs/ y /api/redoc/ piden iniciar sesión en la web; /api/schema/ acepta sesión o token. API_DOCS=False las oculta. |
| Reejecución | DEF-30: Aprobado; DEF-33: Aprobado |

### CP-08 · Autorización por perfil y control de acceso a evidencias

| Campo | Detalle |
|---|---|
| Código | CP-08 |
| Nombre | Autorización por perfil y control de acceso a evidencias |
| Requerimiento asociado | REQ-11: Seguridad: hash, validación en servidor, autorización por rol y propiedad, sesiones, tokens, acceso a evidencias (RNF-004, RF-061) |
| Prioridad | Alta |
| Tipo de prueba | Permisos (automatizada) |
| Precondiciones | Evidencia cargada. |
| Perfil de usuario | Profesional y usuario sin sesión |
| Datos de prueba | Archivo PDF de evidencia; archivo de 6 MB. |
| Pasos | 1. Como Profesional abrir mantenedores críticos, perfiles y auditoría. 2. Abrir el archivo de una evidencia propia. 3. Abrirlo sin sesión. 4. Subir un archivo de más de 5 MB. 5. Exportar a CSV y Excel registros con textos que empiezan con =, +, - o @. |
| Resultado esperado | El Profesional no entra a operaciones críticas; el archivo se sirve solo a quien ve la actividad; sin sesión se pide ingresar; el archivo pesado se rechaza; los textos con forma de fórmula se exportan como texto. |
| Resultado obtenido | Coincide con lo esperado: 7 de 7 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_unit_seguridad.AccesoPorPerfilTests.test_el_funcionario_no_entra_a_operaciones_criticas; test_integracion.EvidenciaArchivoTests.test_el_autor_abre_el_archivo_en_el_navegador; test_integracion.EvidenciaArchivoTests.test_sin_sesion_se_pide_iniciar_sesion; test_integracion.EvidenciaTamanoTests.test_subir_evidencia_rechaza_un_archivo_demasiado_pesado; test_evaluacion3.ExportacionSeguraTests.test_el_csv_neutraliza_los_textos_que_parecen_formula; test_evaluacion3.ExportacionSeguraTests.test_el_excel_guarda_como_texto_lo_que_parece_formula; test_evaluacion3.ExportacionSeguraTests.test_la_exportacion_de_organizaciones_neutraliza_formulas |
| Defecto asociado | DEF-13, DEF-29, DEF-32 |
| Corrección | informes.py: texto_seguro antepone un apóstrofo en el CSV (también en la exportación de organizaciones) y el Excel guarda esas celdas como texto.; OpcionesSegunPerfilMixin limita los registros que cada perfil puede elegir, igual que las listas de CompromisoForm y ActividadForm en la web. Un id ajeno responde 400 con el mismo mensaje que un id inexistente.; FuncionarioViewSet.get_queryset: Delegado y Profesional ven a los funcionarios activos de su delegación y a sí mismos, como el filtro del Tubo. |
| Reejecución | DEF-13: Aprobado; DEF-29: Aprobado; DEF-32: Aprobado |

### CP-09 · Solicitar más antecedentes

| Campo | Detalle |
|---|---|
| Código | CP-09 |
| Nombre | Solicitar más antecedentes |
| Requerimiento asociado | REQ-06: Verificación: pendiente, aprobada, rechazada o más antecedentes; lo aprobado no se modifica (RF-013, RF-014, RF-052) |
| Prioridad | Alta |
| Tipo de prueba | Funcional positiva y negativa (automatizada) |
| Precondiciones | Actividad pendiente con evidencia, meta de 2 actividades. |
| Perfil de usuario | Delegado (revisor) y Profesional (autor) |
| Datos de prueba | Detalle vacío y «Falta la foto del lugar intervenido». |
| Pasos | 1. Como delegado abrir la actividad. 2. Pulsar «Solicitar más antecedentes» sin detalle. 3. Repetir con detalle. 4. Revisar el avance de la meta. |
| Resultado esperado | Sin detalle no se registra; con detalle la actividad y la evidencia quedan «más antecedentes», la decisión queda auditada y la actividad no suma. |
| Resultado obtenido | Coincide con lo esperado: 3 de 3 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.MasAntecedentesTests.test_solicitar_antecedentes_exige_indicar_que_falta; test_evaluacion3.MasAntecedentesTests.test_la_solicitud_deja_la_actividad_en_espera_y_sin_puntaje; test_evaluacion3.MasAntecedentesTests.test_el_boton_de_antecedentes_aparece_para_el_revisor |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-10 · Completar antecedentes y aprobar

| Campo | Detalle |
|---|---|
| Código | CP-10 |
| Nombre | Completar antecedentes y aprobar |
| Requerimiento asociado | REQ-06: Verificación: pendiente, aprobada, rechazada o más antecedentes; lo aprobado no se modifica (RF-013, RF-014, RF-052) |
| Prioridad | Alta |
| Tipo de prueba | Funcional positiva (automatizada) |
| Precondiciones | Actividad con antecedentes solicitados. |
| Perfil de usuario | Profesional (autor) y Delegado |
| Datos de prueba | Nueva foto PNG; lugar «Plaza de Armas». |
| Pasos | 1. Como autor subir una evidencia nueva (o modificar la actividad). 2. Como delegado aprobar. 3. Revisar el avance. |
| Resultado esperado | La actividad vuelve a «pendiente»; al aprobarla suma 1 al avance de la meta. |
| Resultado obtenido | Coincide con lo esperado: 3 de 3 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.MasAntecedentesTests.test_completar_los_antecedentes_vuelve_a_revision_y_al_aprobar_suma; test_evaluacion3.MasAntecedentesTests.test_corregir_la_actividad_la_devuelve_a_revision; test_evaluacion3.MasAntecedentesTests.test_el_autor_ve_la_alerta_y_el_estado_en_su_lista |
| Defecto asociado | DEF-07 |
| Corrección | actividades.html muestra «Completar antecedentes solicitados» y alertas.py agrega la alerta con el detalle pedido por el verificador. |
| Reejecución | DEF-07: Aprobado |

### CP-11 · Bloqueo posterior a la aprobación

| Campo | Detalle |
|---|---|
| Código | CP-11 |
| Nombre | Bloqueo posterior a la aprobación |
| Requerimiento asociado | REQ-06: Verificación: pendiente, aprobada, rechazada o más antecedentes; lo aprobado no se modifica (RF-013, RF-014, RF-052) |
| Prioridad | Alta |
| Tipo de prueba | Funcional negativa (automatizada) |
| Precondiciones | Actividad aprobada. |
| Perfil de usuario | Profesional (autor) y Coordinador |
| Datos de prueba | Actividad aprobada. |
| Pasos | 1. Intentar modificarla. 2. Intentar eliminarla. 3. Intentar subirle evidencia. 4. Intentar cambiar su estado. |
| Resultado esperado | Ninguna operación se permite: la actividad aprobada ya suma al avance y no se modifica. |
| Resultado obtenido | Coincide con lo esperado: 3 de 3 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_integracion.ActividadVistasTests.test_actividad_aprobada_no_se_edita_ni_se_elimina; test_integracion.ActividadVistasTests.test_actividad_aprobada_no_admite_nuevas_evidencias; test_unit_actividades.ActividadEstadoUnitTests.test_una_actividad_aprobada_no_cambia_de_estado |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-12 · Tope de cumplimiento de 120 %

| Campo | Detalle |
|---|---|
| Código | CP-12 |
| Nombre | Tope de cumplimiento de 120 % |
| Requerimiento asociado | REQ-05: Metas por funcionario y trimestre con cantidad, ponderación y tope de 120 %; solo registros aprobados que ponderan (RF-007, RF-023, RF-024, RF-045) |
| Prioridad | Alta |
| Tipo de prueba | Cálculo / límite (automatizada) |
| Precondiciones | Meta de 2 actividades, más actividades aprobadas que la meta; felicitaciones aplicadas. |
| Perfil de usuario | Sistema |
| Datos de prueba | Avance 3 de 2 (150 %). |
| Pasos | 1. Aprobar las actividades. 2. Calcular el indicador. 3. Aplicar felicitaciones. |
| Resultado esperado | El cumplimiento queda en 120 %, también con felicitaciones; el ponderado usa el ponderador de la meta. |
| Resultado obtenido | Coincide con lo esperado: 3 de 3 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_unit_reglas_nuevas.CumplimientoConAjustesTests.test_el_tope_por_defecto_es_120; test_unit_reglas_nuevas.CumplimientoConAjustesTests.test_la_felicitacion_no_supera_el_tope; test_integracion.MedicionTests.test_rn005_tope_por_defecto_120_y_ponderado |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-13 · Solo cuentan registros aprobados que ponderan

| Campo | Detalle |
|---|---|
| Código | CP-13 |
| Nombre | Solo cuentan registros aprobados que ponderan |
| Requerimiento asociado | REQ-05: Metas por funcionario y trimestre con cantidad, ponderación y tope de 120 %; solo registros aprobados que ponderan (RF-007, RF-023, RF-024, RF-045) |
| Prioridad | Alta |
| Tipo de prueba | Cálculo (automatizada) |
| Precondiciones | Actividades aprobadas con y sin contacto, gestión previa e interna. |
| Perfil de usuario | Sistema |
| Datos de prueba | Ver casos. |
| Pasos | 1. Aprobar una actividad sin nombre o teléfono. 2. Aprobar una gestión previa. 3. Aprobar una actividad del delegado (interna). |
| Resultado esperado | Se conservan en el historial pero no suman al avance de la meta. |
| Resultado obtenido | Coincide con lo esperado: 5 de 5 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_unit_reglas_nuevas.PuntajeDeActividadTests.test_una_actividad_aprobada_sin_contacto_no_suma_al_avance; test_unit_reglas_nuevas.PuntajeDeActividadTests.test_sin_nombre_o_telefono_del_usuario_no_puntua; test_unit_reglas_nuevas.PuntajeDeActividadTests.test_la_gestion_previa_conserva_el_historial_sin_puntaje; test_unit_reglas_nuevas.PuntajeDeActividadTests.test_la_actividad_de_una_tarea_interna_es_otra_gestion; test_unit_reglas_nuevas.PuntajeDeActividadTests.test_una_actividad_suelta_marcada_como_interna_es_otra_gestion |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-14 · Límite diario de siete actividades

| Campo | Detalle |
|---|---|
| Código | CP-14 |
| Nombre | Límite diario de siete actividades |
| Requerimiento asociado | REQ-10: Reglas del cliente: delegado, nombre y teléfono, 7 diarias, cierre semanal, gestión previa, felicitaciones, ausencias (RF-040 a RF-047) |
| Prioridad | Alta |
| Tipo de prueba | Límite (automatizada) |
| Precondiciones | 7 actividades registradas por el mismo autor ese día. |
| Perfil de usuario | Profesional |
| Datos de prueba | Octava actividad del día. |
| Pasos | 1. Registrar la octava actividad del día. 2. Registrar una actividad de otro autor el mismo día. |
| Resultado esperado | La octava se rechaza; el límite es por autor y por día. |
| Resultado obtenido | Coincide con lo esperado: 2 de 2 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_unit_reglas_nuevas.PuntajeDeActividadTests.test_el_octavo_ingreso_del_dia_se_rechaza; test_unit_reglas_nuevas.PuntajeDeActividadTests.test_el_limite_diario_es_por_autor_y_por_dia |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-15 · Cierre semanal

| Campo | Detalle |
|---|---|
| Código | CP-15 |
| Nombre | Cierre semanal |
| Requerimiento asociado | REQ-10: Reglas del cliente: delegado, nombre y teléfono, 7 diarias, cierre semanal, gestión previa, felicitaciones, ausencias (RF-040 a RF-047) |
| Prioridad | Alta |
| Tipo de prueba | Límite (automatizada) |
| Precondiciones | Hoy martes o posterior. |
| Perfil de usuario | Profesional |
| Datos de prueba | Actividad con fecha de la semana anterior. |
| Pasos | 1. El lunes registrar una actividad de la semana anterior. 2. El martes intentar lo mismo. 3. Corregir una actividad rechazada antigua sin cambiar su día. |
| Resultado esperado | El lunes se acepta; desde el martes se rechaza el ingreso tardío; la corrección de una ya registrada se permite. |
| Resultado obtenido | Coincide con lo esperado: 4 de 4 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_unit_reglas_nuevas.ReglasNuevasTests.test_el_lunes_permite_la_semana_anterior; test_unit_reglas_nuevas.ReglasNuevasTests.test_desde_martes_la_semana_anterior_se_cierra; test_unit_actividades.ActividadFormUnitTests.test_no_se_ingresa_una_actividad_de_una_semana_cerrada; test_unit_actividades.ActividadFormUnitTests.test_corregir_una_actividad_rechazada_antigua_la_devuelve_a_pendiente |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-16 · Felicitaciones con respaldo formal

| Campo | Detalle |
|---|---|
| Código | CP-16 |
| Nombre | Felicitaciones con respaldo formal |
| Requerimiento asociado | REQ-10: Reglas del cliente: delegado, nombre y teléfono, 7 diarias, cierre semanal, gestión previa, felicitaciones, ausencias (RF-040 a RF-047) |
| Prioridad | Alta |
| Tipo de prueba | Cálculo (automatizada) |
| Precondiciones | Felicitaciones informadas con respaldo. |
| Perfil de usuario | Delegado (informa) y Coordinador (decide) |
| Datos de prueba | Cuatro felicitaciones aplicadas. |
| Pasos | 1. Informar felicitaciones con respaldo. 2. Aplicar algunas y dejar otras informadas. 3. Revisar el cumplimiento. |
| Resultado esperado | Solo cuentan las aplicadas; cada una suma 10 con máximo 3. |
| Resultado obtenido | Coincide con lo esperado: 3 de 3 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_unit_reglas_nuevas.CumplimientoConAjustesTests.test_solo_cuentan_los_ajustes_aplicados; test_unit_reglas_nuevas.CumplimientoConAjustesTests.test_cada_felicitacion_aplicada_suma_10; test_unit_reglas_nuevas.CumplimientoConAjustesTests.test_se_aplican_como_maximo_tres_felicitaciones |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-17 · Ausencias ajustan el semáforo

| Campo | Detalle |
|---|---|
| Código | CP-17 |
| Nombre | Ausencias ajustan el semáforo |
| Requerimiento asociado | REQ-10: Reglas del cliente: delegado, nombre y teléfono, 7 diarias, cierre semanal, gestión previa, felicitaciones, ausencias (RF-040 a RF-047) |
| Prioridad | Alta |
| Tipo de prueba | Cálculo (automatizada) |
| Precondiciones | Funcionario con meta en el período. |
| Perfil de usuario | Delegado |
| Datos de prueba | Ausencia de varios días. |
| Pasos | 1. Registrar la ausencia desde el semáforo. 2. Revisar lo esperado al día. 3. Borrar la ausencia. |
| Resultado esperado | Los días de ausencia se descuentan de lo esperado y el indicador se recalcula; al borrarla vuelve a su valor. |
| Resultado obtenido | Coincide con lo esperado: 2 de 2 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_unit_reglas_nuevas.EsperadoConAusenciasTests.test_las_ausencias_se_descuentan_de_los_dias_computables; test_unit_reglas_nuevas.RecalculoDelSemaforoTests.test_registrar_y_borrar_una_ausencia_recalcula |
| Defecto asociado | DEF-21 |
| Corrección | Se mantiene el ajuste por ausencias. El encabezado explica que el esperado baja con las ausencias; cada fila, la delegación y la alerta «Avance bajo el umbral» muestran la diferencia frente a su propio esperado («−X puntos frente a 74,73 %») y, si la persona tiene ausencias, «(descuenta N días de ausencia)». La alerta usa el esperado de la fila del semáforo. |
| Reejecución | DEF-21: Aprobado |

### CP-18 · Meta única por funcionario e ítem del trimestre

| Campo | Detalle |
|---|---|
| Código | CP-18 |
| Nombre | Meta única por funcionario e ítem del trimestre |
| Requerimiento asociado | REQ-05: Metas por funcionario y trimestre con cantidad, ponderación y tope de 120 %; solo registros aprobados que ponderan (RF-007, RF-023, RF-024, RF-045) |
| Prioridad | Media |
| Tipo de prueba | Validación (automatizada) |
| Precondiciones | Meta ya asignada. |
| Perfil de usuario | Coordinador |
| Datos de prueba | Mismo ítem y funcionario. |
| Pasos | 1. Asignar otra vez el mismo ítem al mismo funcionario. |
| Resultado esperado | El formulario lo rechaza y la base de datos lo impide con una restricción única. |
| Resultado obtenido | Coincide con lo esperado: 1 de 1 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.MembresiasHitosYCatalogosTests.test_la_meta_de_un_funcionario_no_se_duplica |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-19 · Búsqueda dinámica por código, RUT o nombre

| Campo | Detalle |
|---|---|
| Código | CP-19 |
| Nombre | Búsqueda dinámica por código, RUT o nombre |
| Requerimiento asociado | REQ-09: Fechas y códigos automáticos, autocompletado, búsqueda dinámica por código, RUT o nombre, filtros (RF-011, RF-032, RF-054, RF-062) |
| Prioridad | Alta |
| Tipo de prueba | Funcional positiva y negativa (automatizada) |
| Precondiciones | Tarea AGR-E3-0001 de «María Pérez», RUT 12.345.678-5. |
| Perfil de usuario | Profesional de la delegación |
| Datos de prueba | AGR-E3, 12.345.678-5, 123456785, 12345678, maría, 99999999. |
| Pasos | 1. Abrir Tubo. 2. Escribir cada texto en «Buscar mientras escribes». 3. Observar que los resultados cambian sin recargar. |
| Resultado esperado | Cada búsqueda válida encuentra la tarea; el texto sin coincidencias no; la búsqueda al escribir devuelve solo el bloque de resultados. |
| Resultado obtenido | Coincide con lo esperado: 2 de 2 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.TuboTests.test_busca_por_codigo_rut_o_nombre; test_evaluacion3.TuboTests.test_la_busqueda_al_escribir_devuelve_solo_los_resultados |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-20 · Tubo de cartas

| Campo | Detalle |
|---|---|
| Código | CP-20 |
| Nombre | Tubo de cartas |
| Requerimiento asociado | REQ-07: Tubo de seguimiento y Tubo de cartas; toda la delegación consulta, cada uno modifica lo suyo no cerrado (RF-016 a RF-018, RF-053) |
| Prioridad | Alta |
| Tipo de prueba | Funcional positiva (automatizada) |
| Precondiciones | Delegación con una tarea y una carta. |
| Perfil de usuario | Profesional |
| Datos de prueba | Carta «Solicita uso de multicancha». |
| Pasos | 1. Abrir la pestaña Tubo de cartas. 2. Registrar una carta. 3. Volver al Tubo de trabajo. |
| Resultado esperado | La carta recibe un folio CAR- generado, queda con historial y se ve solo en el Tubo de cartas. |
| Resultado obtenido | Coincide con lo esperado: 3 de 3 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.TuboTests.test_el_tubo_de_cartas_separa_las_cartas; test_evaluacion3.TuboTests.test_registrar_una_carta_genera_su_folio; test_evaluacion3.TuboTests.test_las_cartas_no_cambian_el_item_del_tubo_y_el_informe_las_distingue |
| Defecto asociado | DEF-02, DEF-06, DEF-10, DEF-11 |
| Corrección | CompromisoForm: «tipo» opcional con valor por defecto «solicitud» y sin cambio posible al editar (clean_tipo).; Se completaron los datos de la prueba con estado «ingresado».; models.py (Indicador.calcular_avance): el ítem tipo tubo cuenta solo las tareas del Tubo de trabajo.; informes.py: columnas «Tubo» (Trabajo o Cartas) y «RUT», al final para no mover las columnas existentes. |
| Reejecución | DEF-02: Aprobado; DEF-06: Aprobado; DEF-10: Aprobado; DEF-11: Aprobado |

### CP-21 · Permisos del Tubo

| Campo | Detalle |
|---|---|
| Código | CP-21 |
| Nombre | Permisos del Tubo |
| Requerimiento asociado | REQ-07: Tubo de seguimiento y Tubo de cartas; toda la delegación consulta, cada uno modifica lo suyo no cerrado (RF-016 a RF-018, RF-053) |
| Prioridad | Alta |
| Tipo de prueba | Permisos (automatizada) |
| Precondiciones | Tarea de otro funcionario de la delegación; tarea realizada. |
| Perfil de usuario | Profesional compañero, responsable, Delegado y Coordinador |
| Datos de prueba | Ver casos. |
| Pasos | 1. Como compañero consultar el Tubo e intentar modificar la tarea ajena. 2. Como responsable (Profesional) llevar su tarea a En proceso e intentar marcarla Realizada. 3. Como Delegado confirmarla como Realizada e intentar cambiarle otro estado. 4. Como responsable (Profesional) intentar cambiar el plazo; como Delegado cambiarlo con motivo. 5. Abrir la ficha de la tarea y revisar su historial. 6. Como responsable intentar modificar su tarea realizada. 7. Como coordinación reabrirla. 8. Abrir o confirmar una tarea de otra delegación. |
| Resultado esperado | Todos consultan la tarea y su historial; solo el responsable modifica lo suyo no cerrado; Realizada la confirman el Delegado de la delegación o la coordinación, nunca el Profesional; el plazo lo cambian el Delegado (con motivo, en el historial) o la coordinación, no el Profesional; la realizada solo la reabre coordinación; otra delegación responde 404. |
| Resultado obtenido | Coincide con lo esperado: 10 de 10 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.TuboTests.test_toda_la_delegacion_consulta_pero_solo_el_responsable_modifica; test_evaluacion3.TuboTests.test_una_tarea_realizada_queda_cerrada_para_su_responsable; test_evaluacion3.ConfirmacionHistorialEIngresoTardioTests.test_el_profesional_avanza_su_tarea_pero_no_la_marca_realizada; test_evaluacion3.ConfirmacionHistorialEIngresoTardioTests.test_el_delegado_confirma_la_tarea_del_profesional_de_su_delegacion; test_evaluacion3.ConfirmacionHistorialEIngresoTardioTests.test_el_delegado_no_confirma_tareas_de_otra_delegacion; test_evaluacion3.ConfirmacionHistorialEIngresoTardioTests.test_la_ficha_de_la_tarea_muestra_su_historial; test_evaluacion3.ConfirmacionHistorialEIngresoTardioTests.test_puede_confirmar_tarea_segun_el_perfil; test_evaluacion3.ConfirmacionHistorialEIngresoTardioTests.test_el_profesional_no_cambia_el_plazo_y_el_delegado_si; test_unit_delegaciones.ModificarEnSuPaginaTests.test_cambiar_el_estado_exige_ser_responsable; test_unit_delegaciones.ModificarEnSuPaginaTests.test_modificar_una_tarea_de_otra_delegacion_responde_404 |
| Defecto asociado | DEF-04, DEF-05, DEF-28 |
| Corrección | La página conserva «Tubo de trabajo»; las pestañas distinguen «Tubo de trabajo (seguimiento)» y «Tubo de cartas». El nombre del menú se decidió después con el equipo: «Tubo» (ver cambios de requisito).; agenda.html: el parámetro tubo solo se agrega en el Tubo de cartas.; TareaSerializer.validate exige puede_confirmar_tarea para llevar una tarea a «Realizada» (403). Se agregan las acciones POST /api/v1/tareas/{id}/confirmar/ y /plazo/, con las mismas reglas que la ficha de la tarea en la web. |
| Reejecución | DEF-04: Aprobado; DEF-05: Aprobado; DEF-28: Aprobado |

### CP-22 · Filtros del Tubo y RUT válido

| Campo | Detalle |
|---|---|
| Código | CP-22 |
| Nombre | Filtros del Tubo y RUT válido |
| Requerimiento asociado | REQ-09: Fechas y códigos automáticos, autocompletado, búsqueda dinámica por código, RUT o nombre, filtros (RF-011, RF-032, RF-054, RF-062) |
| Prioridad | Media |
| Tipo de prueba | Validación / filtros (automatizada) |
| Precondiciones | Tareas de dos funcionarios. |
| Perfil de usuario | Profesional |
| Datos de prueba | Filtro por funcionario; RUT 12.345.678-9 (inválido). |
| Pasos | 1. Filtrar por funcionario. 2. Ingresar una tarea con RUT inválido. |
| Resultado esperado | El filtro deja solo las tareas del funcionario; el RUT inválido se rechaza y uno válido se guarda sin puntos. |
| Resultado obtenido | Coincide con lo esperado: 2 de 2 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.TuboTests.test_filtra_por_funcionario_responsable; test_evaluacion3.TuboTests.test_el_rut_del_solicitante_se_valida_y_se_normaliza |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-23 · Actividad y gestión social ingresan o no al Tubo

| Campo | Detalle |
|---|---|
| Código | CP-23 |
| Nombre | Actividad y gestión social ingresan o no al Tubo |
| Requerimiento asociado | REQ-04: Actividades, gestiones sociales y evidencias; ingreso opcional al Tubo (RF-009, RF-012, RF-015, RF-059) |
| Prioridad | Alta |
| Tipo de prueba | Funcional positiva (automatizada) |
| Precondiciones | Período abierto, ítem del cargo; actividad de un Profesional con evidencia pendiente. |
| Perfil de usuario | Delegado o Administrador (registro y aprobación) y Profesional |
| Datos de prueba | Actividad con «Ingresar al Tubo» y sin marcar, al registrar y al aprobar; plazo anterior a hoy; gestión social igual. |
| Pasos | 1. Como Profesional, registrar una actividad propia marcando «Ingresar al Tubo» con plazo: la tarea queda a su cargo. 2. Como Delegado o Administrador, registrar una actividad marcando «Ingresar al Tubo» con plazo. 3. Como Delegado, aprobar la actividad del Profesional marcando «Ingresar al Tubo»; repetir sin marcar, al rechazar y con un plazo anterior a hoy. 4. Como Delegado, ingresar al Tubo desde su ficha una actividad ya aprobada sin tarea; intentarlo como Profesional, con una pendiente y con el período cerrado. 5. Repetir con gestiones sociales. |
| Resultado esperado | Cualquier perfil, también el Profesional, ve la casilla al registrar su actividad y, marcada, crea una tarea vinculada con nombre, teléfono, plazo y el ítem «tubo» del período, a cargo del autor; si ya la ingresó, al aprobar la casilla no aparece. Al aprobar, marcada por Administrador, Coordinador o Delegado, se crea la tarea a cargo del autor de la actividad; al aprobar, el revisor queda en el historial y la auditoría guarda el folio. Sin marcar, al rechazar, con tarea ya vinculada o con plazo anterior a hoy no se crea tarea. Una actividad aprobada sin tarea ingresa después desde su ficha, con un plazo que no nace vencido; el Profesional, una pendiente o una de período cerrado no. Al registrar, solo se puede vincular una tarea abierta del Tubo de trabajo (no cartas ni realizadas). |
| Resultado obtenido | Coincide con lo esperado: 12 de 12 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.IngresoAlTuboTests.test_el_profesional_ve_la_casilla_e_ingresa_al_tubo; test_evaluacion3.IngresoAlTuboTests.test_el_delegado_y_el_administrador_ingresan_al_registrar; test_evaluacion3.IngresoAlTuboTests.test_una_actividad_sin_marcar_no_ingresa_al_tubo; test_evaluacion3.IngresoAlTuboAlAprobarTests.test_aprobar_con_la_casilla_crea_la_tarea_del_autor; test_evaluacion3.IngresoAlTuboAlAprobarTests.test_aprobar_sin_la_casilla_o_rechazar_con_ella_no_crea_tarea; test_evaluacion3.IngresoAlTuboAlAprobarTests.test_con_tarea_vinculada_no_hay_casilla_ni_segunda_tarea; test_evaluacion3.IngresoAlTuboAlAprobarTests.test_un_plazo_anterior_a_hoy_no_aprueba; test_evaluacion3.IngresoAlTuboAlAprobarTests.test_puede_ingresar_al_tubo_segun_el_perfil; test_evaluacion3.IngresoAlTuboTests.test_una_gestion_social_puede_ingresar_al_tubo; test_evaluacion3.ConfirmacionHistorialEIngresoTardioTests.test_una_actividad_aprobada_ingresa_despues_al_tubo; test_evaluacion3.ConfirmacionHistorialEIngresoTardioTests.test_el_ingreso_tardio_exige_perfil_actividad_aprobada_y_plazo_valido; test_evaluacion3.ConfirmacionHistorialEIngresoTardioTests.test_solo_se_vinculan_tareas_abiertas_del_tubo_de_trabajo |
| Defecto asociado | DEF-03, DEF-23 |
| Corrección | actividad_form.html: subtipo en «Qué se hizo»; hito, ingreso y plazo del Tubo en «Vinculación».; views._recorrido arma los pasos en orden de fecha y agrega «Ingresada al Tubo como <folio>» con la fecha y quien lo decidió (el primer historial de la tarea); si la actividad se vinculó a una tarea existente, dice «Vinculada a la tarea <folio> del Tubo». |
| Reejecución | DEF-03: Aprobado; DEF-23: Aprobado |

### CP-24 · Autocompletado desde el registro de vecinos

| Campo | Detalle |
|---|---|
| Código | CP-24 |
| Nombre | Autocompletado desde el registro de vecinos |
| Requerimiento asociado | REQ-09: Fechas y códigos automáticos, autocompletado, búsqueda dinámica por código, RUT o nombre, filtros (RF-011, RF-032, RF-054, RF-062) |
| Prioridad | Media |
| Tipo de prueba | Funcional positiva y negativa (automatizada) |
| Precondiciones | Vecino 11.111.111-1 registrado. |
| Perfil de usuario | Profesional |
| Datos de prueba | RUT registrado, RUT de otra delegación, RUT incompleto. |
| Pasos | 1. En una tarea escribir el RUT del vecino. 2. Elegir un vecino en la gestión social. 3. Usar un RUT de otra delegación. |
| Resultado esperado | Nombre y teléfono se completan solos; un vecino fuera del ámbito no se entrega; sin permiso responde 403. |
| Resultado obtenido | Coincide con lo esperado: 4 de 4 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.VecinosYAutocompletadoTests.test_la_busqueda_por_rut_entrega_los_datos_para_autocompletar; test_evaluacion3.VecinosYAutocompletadoTests.test_elegir_un_vecino_completa_la_tarea; test_evaluacion3.IngresoAlTuboTests.test_la_gestion_social_autocompleta_desde_el_vecino; test_evaluacion3.VecinosYAutocompletadoTests.test_la_busqueda_de_vecinos_exige_permiso |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-25 · Vecinos: RUT, unicidad y ámbito

| Campo | Detalle |
|---|---|
| Código | CP-25 |
| Nombre | Vecinos: RUT, unicidad y ámbito |
| Requerimiento asociado | REQ-03: CRUD con validaciones de delegaciones, territorios, usuarios, cargos, roles, vecinos, juntas de vecinos, hitos, tipos y subtipos, metas y trimestres (RF-001 a RF-007, RF-055 a RF-058) |
| Prioridad | Alta |
| Tipo de prueba | Validación / permisos (automatizada) |
| Precondiciones | Vecinos en Centro y Rural. |
| Perfil de usuario | Coordinador y Delegado |
| Datos de prueba | RUT repetido con otro formato; RUT con dígito erróneo. |
| Pasos | 1. Agregar un vecino con RUT repetido. 2. Agregar uno con dígito verificador erróneo. 3. Como delegado de Centro abrir un vecino de Rural. |
| Resultado esperado | Ambos se rechazan con su mensaje; el vecino de otra delegación responde 404 y queda auditado. |
| Resultado obtenido | Coincide con lo esperado: 4 de 4 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.VecinosYAutocompletadoTests.test_el_rut_se_valida_con_modulo_11; test_evaluacion3.VecinosYAutocompletadoTests.test_un_rut_repetido_o_invalido_no_se_guarda; test_evaluacion3.VecinosYAutocompletadoTests.test_el_delegado_ve_y_modifica_solo_los_vecinos_de_su_delegacion; test_evaluacion3.VecinosYAutocompletadoTests.test_la_delegacion_del_vecino_es_la_de_su_territorio |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-26 · Membresía y dirigencia en juntas de vecinos

| Campo | Detalle |
|---|---|
| Código | CP-26 |
| Nombre | Membresía y dirigencia en juntas de vecinos |
| Requerimiento asociado | REQ-03: CRUD con validaciones de delegaciones, territorios, usuarios, cargos, roles, vecinos, juntas de vecinos, hitos, tipos y subtipos, metas y trimestres (RF-001 a RF-007, RF-055 a RF-058) |
| Prioridad | Alta |
| Tipo de prueba | Validación (automatizada) |
| Precondiciones | Junta con presidenta vigente. |
| Perfil de usuario | Coordinador o Delegado |
| Datos de prueba | Segundo presidente; membresía traslapada; término antes del inicio. |
| Pasos | 1. Inscribir a otro vecino como presidente. 2. Inscribir dos veces al mismo vecino en fechas cruzadas. 3. Guardar un término anterior al inicio. |
| Resultado esperado | Se rechaza el segundo presidente, la membresía traslapada y las fechas inválidas (también por restricción CHECK de la base). |
| Resultado obtenido | Coincide con lo esperado: 4 de 4 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.MembresiasHitosYCatalogosTests.test_la_presidencia_es_unica_en_cada_periodo; test_evaluacion3.MembresiasHitosYCatalogosTests.test_un_vecino_no_tiene_dos_membresias_traslapadas; test_evaluacion3.MembresiasHitosYCatalogosTests.test_el_termino_no_puede_ser_anterior_al_inicio; test_evaluacion3.MembresiasHitosYCatalogosTests.test_la_organizacion_y_su_territorio_son_de_la_misma_delegacion |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-27 · Hitos con responsables

| Campo | Detalle |
|---|---|
| Código | CP-27 |
| Nombre | Hitos con responsables |
| Requerimiento asociado | REQ-03: CRUD con validaciones de delegaciones, territorios, usuarios, cargos, roles, vecinos, juntas de vecinos, hitos, tipos y subtipos, metas y trimestres (RF-001 a RF-007, RF-055 a RF-058) |
| Prioridad | Media |
| Tipo de prueba | Funcional positiva y negativa (automatizada) |
| Precondiciones | Delegación con funcionarios. |
| Perfil de usuario | Coordinador |
| Datos de prueba | Responsable principal y apoyo; responsable de otra delegación. |
| Pasos | 1. Crear un hito con principal y apoyo. 2. Crear otro con un responsable de otra delegación. 3. Marcar uno como realizado sin fecha. |
| Resultado esperado | El primero se guarda con sus roles; el segundo y el tercero se rechazan. |
| Resultado obtenido | Coincide con lo esperado: 3 de 3 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.MembresiasHitosYCatalogosTests.test_un_hito_se_crea_con_responsable_principal_y_apoyo; test_evaluacion3.MembresiasHitosYCatalogosTests.test_un_responsable_de_otra_delegacion_se_rechaza; test_evaluacion3.MembresiasHitosYCatalogosTests.test_un_hito_realizado_exige_su_fecha |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-28 · Territorios, tipos y subtipos de atención

| Campo | Detalle |
|---|---|
| Código | CP-28 |
| Nombre | Territorios, tipos y subtipos de atención |
| Requerimiento asociado | REQ-03: CRUD con validaciones de delegaciones, territorios, usuarios, cargos, roles, vecinos, juntas de vecinos, hitos, tipos y subtipos, metas y trimestres (RF-001 a RF-007, RF-055 a RF-058) |
| Prioridad | Media |
| Tipo de prueba | Validación / permisos (automatizada) |
| Precondiciones | Territorio «Casco histórico» en Centro. |
| Perfil de usuario | Coordinador y Delegado |
| Datos de prueba | Nombre repetido con espacios extra; subtipo de otro tipo. |
| Pasos | 1. Crear el mismo territorio en la misma delegación. 2. Como delegado intentar crear un territorio. 3. Elegir en una actividad un subtipo de otro tipo de atención. |
| Resultado esperado | El duplicado se rechaza; el delegado solo consulta; el subtipo ajeno se rechaza. |
| Resultado obtenido | Coincide con lo esperado: 4 de 4 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.MembresiasHitosYCatalogosTests.test_el_territorio_es_unico_en_su_delegacion; test_evaluacion3.MembresiasHitosYCatalogosTests.test_el_delegado_no_crea_territorios; test_evaluacion3.MembresiasHitosYCatalogosTests.test_el_subtipo_debe_ser_del_tipo_de_atencion_elegido; test_evaluacion3.MembresiasHitosYCatalogosTests.test_un_subtipo_solo_cuelga_de_un_tipo_de_atencion |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-29 · Permisos de los perfiles sobre las tablas nuevas

| Campo | Detalle |
|---|---|
| Código | CP-29 |
| Nombre | Permisos de los perfiles sobre las tablas nuevas |
| Requerimiento asociado | REQ-01: Autenticación, roles y permisos (RF-001, RF-002) |
| Prioridad | Alta |
| Tipo de prueba | Permisos (automatizada) |
| Precondiciones | Migraciones aplicadas. |
| Perfil de usuario | Todos |
| Datos de prueba | Perfiles Administrador, Coordinador, Delegado y Profesional. |
| Pasos | 1. Revisar Administración → Perfiles y permisos. |
| Resultado esperado | Coordinación administra las tablas nuevas; el delegado mantiene vecinos, membresías e hitos; el profesional consulta y registra vecinos sin eliminar. |
| Resultado obtenido | Coincide con lo esperado: 1 de 1 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.MembresiasHitosYCatalogosTests.test_los_perfiles_reciben_los_permisos_de_las_tablas_nuevas |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-30 · Dashboard con gráficos y tabla de datos

| Campo | Detalle |
|---|---|
| Código | CP-30 |
| Nombre | Dashboard con gráficos y tabla de datos |
| Requerimiento asociado | REQ-08: Dashboard y semáforo por funcionario y delegación, con filtros y gráficos (RF-027 a RF-029, RF-060) |
| Prioridad | Alta |
| Tipo de prueba | Funcional positiva (automatizada) |
| Precondiciones | Período con indicadores, tareas y actividades. |
| Perfil de usuario | Coordinador |
| Datos de prueba | Rango septiembre 2026. |
| Pasos | 1. Abrir Resultados → Dashboard con gráficos. 2. Revisar los cinco gráficos. 3. Abrir «Ver datos en tabla». |
| Resultado esperado | Se ven cumplimiento por delegación, semáforo por funcionario, estado de compromisos, carga de trabajo y tendencia, cada uno con su tabla. |
| Resultado obtenido | Coincide con lo esperado: 3 de 3 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.DashboardTests.test_el_dashboard_muestra_los_cinco_graficos; test_evaluacion3.DashboardTests.test_estado_de_compromisos_calcula_porcentajes_y_vencidas; test_evaluacion3.DashboardTests.test_la_tendencia_cuenta_registradas_y_aprobadas_por_semana |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-31 · Filtros y ámbito del dashboard

| Campo | Detalle |
|---|---|
| Código | CP-31 |
| Nombre | Filtros y ámbito del dashboard |
| Requerimiento asociado | REQ-08: Dashboard y semáforo por funcionario y delegación, con filtros y gráficos (RF-027 a RF-029, RF-060) |
| Prioridad | Alta |
| Tipo de prueba | Filtros / permisos (automatizada) |
| Precondiciones | Datos en Centro y Rural. |
| Perfil de usuario | Delegado y Coordinador |
| Datos de prueba | Filtro por funcionario y por delegación ajena. |
| Pasos | 1. Como coordinador filtrar por un funcionario. 2. Como delegado de Centro pedir la delegación Rural por URL. |
| Resultado esperado | El filtro deja solo la carga del funcionario; el delegado sigue viendo solo Centro. |
| Resultado obtenido | Coincide con lo esperado: 2 de 2 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.DashboardTests.test_el_filtro_por_funcionario_restringe_la_carga; test_evaluacion3.DashboardTests.test_el_delegado_ve_solo_su_delegacion |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-32 · Interfaz responsiva, legible y con identidad municipal

| Campo | Detalle |
|---|---|
| Código | CP-32 |
| Nombre | Interfaz responsiva, legible y con identidad municipal |
| Requerimiento asociado | REQ-08: Dashboard y semáforo por funcionario y delegación, con filtros y gráficos (RF-027 a RF-029, RF-060) |
| Prioridad | Media |
| Tipo de prueba | Usabilidad (manual) |
| Precondiciones | Aplicación desplegada. |
| Perfil de usuario | Todos |
| Datos de prueba | Anchos de 375 px, 768 px y 1280 px; tema claro y oscuro. |
| Pasos | 1. Abrir el Tubo, el Dashboard y un formulario en cada ancho. 2. Cambiar a tema oscuro y alto contraste. 3. Navegar solo con teclado. |
| Resultado esperado | No hay desplazamiento horizontal; el rojo institucional se usa en acentos; textos y gráficos se leen en ambos temas; el foco es visible. |
| Resultado obtenido | Pendiente: caso manual, lo ejecuta el equipo en el entorno desplegado. |
| Estado final | No ejecutado |
| Responsable | Por asignar |
| Fecha de ejecución | - |
| Evidencia | - |
| Defecto asociado | DEF-36 |
| Corrección | Pendiente: .table-responsive { position: relative; } en la hoja de estilos. Cambia la interfaz, así que lo decide el grupo. |
| Reejecución | DEF-36: No ejecutado |

### CP-33 · Regresión: formulario del Tubo con calendario

| Campo | Detalle |
|---|---|
| Código | CP-33 |
| Nombre | Regresión: formulario del Tubo con calendario |
| Requerimiento asociado | REQ-09: Fechas y códigos automáticos, autocompletado, búsqueda dinámica por código, RUT o nombre, filtros (RF-011, RF-032, RF-054, RF-062) |
| Prioridad | Baja |
| Tipo de prueba | Regresión (automatizada) |
| Precondiciones | Ninguna. |
| Perfil de usuario | Profesional |
| Datos de prueba | Formulario de tarea. |
| Pasos | 1. Abrir «Agregar al tubo de trabajo». 2. Revisar el campo de plazo. |
| Resultado esperado | El plazo se elige con un selector de fecha (DEF-01 corregido). |
| Resultado obtenido | Coincide con lo esperado: 1 de 1 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.TuboTests.test_el_formulario_del_tubo_usa_selector_de_fecha |
| Defecto asociado | DEF-01 |
| Corrección | Se movieron labels y widgets a CompromisoForm (fecha con type="date") y ComentarioForm quedó con su propio Meta (forms.py). |
| Reejecución | DEF-01: Aprobado |

### CP-34 · Respaldo y recuperación

| Campo | Detalle |
|---|---|
| Código | CP-34 |
| Nombre | Respaldo y recuperación |
| Requerimiento asociado | REQ-12: Entorno reproducible: respaldo y recuperación de datos y archivos (RNF-012) |
| Prioridad | Alta |
| Tipo de prueba | Recuperación (automatizada) |
| Precondiciones | Base con datos y archivos de evidencia. |
| Perfil de usuario | Administrador del servidor |
| Datos de prueba | Un vecino y su territorio. |
| Pasos | 1. Ejecutar python manage.py respaldo. 2. Borrar el vecino. 3. Restaurar con loaddata desde datos.json del .zip. |
| Resultado esperado | El .zip contiene datos.json y media/; tras restaurar, el vecino vuelve con el mismo RUT. |
| Resultado obtenido | Coincide con lo esperado: 1 de 1 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_evaluacion3.RespaldoTests.test_el_respaldo_se_restaura_en_una_base_vacia |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-35 · Matriz de accesos por perfil

| Campo | Detalle |
|---|---|
| Código | CP-35 |
| Nombre | Matriz de accesos por perfil |
| Requerimiento asociado | REQ-01: Autenticación, roles y permisos (RF-001, RF-002) |
| Prioridad | Alta |
| Tipo de prueba | Permisos / seguridad (automatizada) |
| Precondiciones | Un registro de cada tipo en Centro (delegación propia) y otro en Rural. |
| Perfil de usuario | Administrador, Coordinador, Delegado, Profesional, sin sesión, sin perfil y funcionario desactivado |
| Datos de prueba | Las 78 rutas de la matriz; 21 acciones POST no permitidas. |
| Pasos | 1. Con cada perfil abrir cada ruta y comparar con la matriz. 2. Revisar que las páginas permitidas no muestren registros de Rural. 3. Enviar a mano los formularios de acciones no permitidas. 4. Repetir sin sesión, sin perfil y con la ficha desactivada. |
| Resultado esperado | Cada perfil entra solo a lo establecido; las páginas permitidas no muestran datos de otra delegación; ninguna acción no permitida cambia datos; sin sesión toda ruta interna pide iniciar sesión. |
| Resultado obtenido | Coincide con lo esperado: 7 de 7 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_matriz_accesos.MatrizDeAccesosTests.test_cada_perfil_entra_solo_a_lo_establecido; test_matriz_accesos.MatrizDeAccesosTests.test_sin_sesion_toda_ruta_interna_pide_iniciar_sesion; test_matriz_accesos.MatrizDeAccesosTests.test_un_usuario_sin_perfil_ni_funcionario_no_entra_a_nada_operativo; test_matriz_accesos.MatrizDeAccesosTests.test_un_funcionario_desactivado_pierde_el_acceso; test_matriz_accesos.MatrizDeAccesosTests.test_las_paginas_permitidas_no_muestran_datos_de_otra_delegacion; test_matriz_accesos.MatrizDeAccesosTests.test_un_usuario_sin_perfil_no_ve_datos_en_las_paginas_generales; test_matriz_accesos.MatrizDeAccesosTests.test_las_acciones_post_respetan_el_perfil |
| Defecto asociado | DEF-08 |
| Corrección | crud.py: @login_required en exportar_organizaciones. |
| Reejecución | DEF-08: Aprobado |

### CP-36 · Ingreso en el navegador

| Campo | Detalle |
|---|---|
| Código | CP-36 |
| Nombre | Ingreso en el navegador |
| Requerimiento asociado | REQ-01: Autenticación, roles y permisos (RF-001, RF-002) |
| Prioridad | Alta |
| Tipo de prueba | Funcional E2E (Selenium) (automatizada) |
| Precondiciones | Usuario activo con clave conocida. |
| Perfil de usuario | Profesional |
| Datos de prueba | Clave correcta y una clave errónea. |
| Pasos | 1. Abrir /login/ en Chrome o Firefox sin interfaz. 2. Ingresar con la clave correcta. 3. Repetir con una clave errónea. |
| Resultado esperado | Con la clave correcta entra a su panel; con la errónea sigue en /login/ y ve «nombre de usuario y clave correctos». |
| Resultado obtenido | Coincide con lo esperado: 2 de 2 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_selenium.FlujosCriticosSeleniumTests.test_inicio_de_sesion_correcto; test_selenium.FlujosCriticosSeleniumTests.test_inicio_de_sesion_incorrecto_muestra_el_error |
| Defecto asociado | DEF-19, DEF-37 |
| Corrección | test_selenium.py borra los tipos de contenido recreados antes de restaurar (_fixture_setup); la base recién vaciada no tiene otros datos que dependan de ellos.; Pendiente: input[type="password"]::-ms-reveal { display: none; } en la hoja de estilos. Cambia la interfaz, así que lo decide el grupo. |
| Reejecución | DEF-19: Aprobado; DEF-37: No ejecutado |

### CP-37 · Opciones de administración según el perfil, en el navegador

| Campo | Detalle |
|---|---|
| Código | CP-37 |
| Nombre | Opciones de administración según el perfil, en el navegador |
| Requerimiento asociado | REQ-01: Autenticación, roles y permisos (RF-001, RF-002) |
| Prioridad | Alta |
| Tipo de prueba | Funcional E2E (Selenium) (automatizada) |
| Precondiciones | Sesión del Profesional. |
| Perfil de usuario | Profesional |
| Datos de prueba | Rutas de funcionarios, roles, períodos, metas, perfiles y auditoría. |
| Pasos | 1. Abrir /administracion/. 2. Revisar los enlaces visibles. 3. Escribir /administracion/auditoria/ en la barra de direcciones. |
| Resultado esperado | Solo ve los catálogos que consulta (organizaciones, vecinos, territorios, hitos y subtipos); al entrar a la auditoría por URL se le niega el acceso con un 403. |
| Resultado obtenido | Coincide con lo esperado: 1 de 1 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_selenium.FlujosCriticosSeleniumTests.test_el_profesional_no_ve_ni_entra_a_administracion |
| Defecto asociado | DEF-17 |
| Corrección | Corregido el 13-12-2026. permisos._denegar responde 403 con templates/403.html: el aviso «No tienes permiso para acceder a esta sección.», la barra de navegación y el enlace «Volver a Mi panel», sin datos de la página negada; el intento sigue en la auditoría. Lo usan permiso_requerido, PermisoRequeridoMixin, rol_requerido, RolRequeridoMixin y compromiso_nuevo. Sin sesión se sigue yendo al inicio de sesión, y un registro de otra delegación sigue respondiendo 404. |
| Reejecución | DEF-17: Aprobado |

### CP-38 · Registrar actividad con evidencia e ingresarla al Tubo, en el navegador

| Campo | Detalle |
|---|---|
| Código | CP-38 |
| Nombre | Registrar actividad con evidencia e ingresarla al Tubo, en el navegador |
| Requerimiento asociado | REQ-04: Actividades, gestiones sociales y evidencias; ingreso opcional al Tubo (RF-009, RF-012, RF-015, RF-059) |
| Prioridad | Alta |
| Tipo de prueba | Funcional E2E (Selenium) (automatizada) |
| Precondiciones | Período abierto con ítem de actividades e ítem «tubo» con metas. |
| Perfil de usuario | Profesional |
| Datos de prueba | Actividad con contacto y un PDF. |
| Pasos | 1. Abrir «Registrar actividad». 2. Completar el formulario y marcar «Ingresar al Tubo de seguimiento». 3. Guardar y subir el PDF. |
| Resultado esperado | La actividad queda con su evidencia y con una tarea del Tubo a cargo del Profesional, con el ítem «tubo» del período (PARTE 0.1). |
| Resultado obtenido | Coincide con lo esperado: 1 de 1 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_selenium.FlujosCriticosSeleniumTests.test_el_profesional_registra_con_evidencia_e_ingresa_al_tubo |
| Defecto asociado | DEF-24 |
| Corrección | Sin cambios en el código: la prueba confirma que la opción elegida es la vacía aunque haya tareas abiertas. |
| Reejecución | DEF-24: Aprobado |

### CP-39 · Aprobar y ver subir el porcentaje de la delegación

| Campo | Detalle |
|---|---|
| Código | CP-39 |
| Nombre | Aprobar y ver subir el porcentaje de la delegación |
| Requerimiento asociado | REQ-05: Metas por funcionario y trimestre con cantidad, ponderación y tope de 120 %; solo registros aprobados que ponderan (RF-007, RF-023, RF-024, RF-045) |
| Prioridad | Alta |
| Tipo de prueba | Regresión E2E (Selenium) (automatizada) |
| Precondiciones | Actividad pendiente con evidencia y meta del ítem. |
| Perfil de usuario | Delegado |
| Datos de prueba | Actividad con nombre y teléfono de contacto. |
| Pasos | 1. Leer el porcentaje del panel del Delegado. 2. Abrir la actividad y pulsar «Aprobar». 3. Volver al panel. |
| Resultado esperado | El mensaje dice «Actividad … aprobada. Suma 1 a la meta …» y el porcentaje de la delegación sube (PARTE 0.2). |
| Resultado obtenido | Coincide con lo esperado: 2 de 2 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_selenium.FlujosCriticosSeleniumTests.test_el_delegado_aprueba_y_sube_el_porcentaje; test_tubo_porcentaje.PorcentajeAlAprobarTests.test_aprobar_una_actividad_valida_sube_el_porcentaje_de_la_delegacion |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-40 · Confirmar una tarea del Tubo y ver subir su ítem

| Campo | Detalle |
|---|---|
| Código | CP-40 |
| Nombre | Confirmar una tarea del Tubo y ver subir su ítem |
| Requerimiento asociado | REQ-07: Tubo de seguimiento y Tubo de cartas; toda la delegación consulta, cada uno modifica lo suyo no cerrado (RF-016 a RF-018, RF-053) |
| Prioridad | Alta |
| Tipo de prueba | Regresión E2E (Selenium) (automatizada) |
| Precondiciones | Tarea En proceso con el ítem «tubo». |
| Perfil de usuario | Delegado |
| Datos de prueba | Observación de confirmación. |
| Pasos | 1. Leer el porcentaje del panel. 2. Abrir la tarea y pulsar «Realizada». 3. Volver al panel. |
| Resultado esperado | La tarea queda Realizada, el cumplimiento del ítem del Tubo sube y también el porcentaje de la delegación. |
| Resultado obtenido | Coincide con lo esperado: 2 de 2 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_selenium.FlujosCriticosSeleniumTests.test_el_delegado_confirma_la_tarea_y_sube_el_item_del_tubo; test_tubo_porcentaje.PorcentajeAlAprobarTests.test_la_tarea_del_tubo_lleva_su_item_y_al_confirmarla_sube_el_porcentaje |
| Defecto asociado | DEF-14 |
| Corrección | tubo.item_tubo_para asigna el ítem al crear la tarea y avisa si el período no tiene uno; el comando asignar_item_tubo corrige las tareas existentes. |
| Reejecución | DEF-14: Aprobado |

### CP-41 · Panel del funcionario con metas, días restantes y gráficos

| Campo | Detalle |
|---|---|
| Código | CP-41 |
| Nombre | Panel del funcionario con metas, días restantes y gráficos |
| Requerimiento asociado | REQ-08: Dashboard y semáforo por funcionario y delegación, con filtros y gráficos (RF-027 a RF-029, RF-060) |
| Prioridad | Alta |
| Tipo de prueba | Funcional E2E (Selenium) (automatizada) |
| Precondiciones | Meta de 20 atenciones sin avance. |
| Perfil de usuario | Profesional |
| Datos de prueba | Período del mes en curso. |
| Pasos | 1. Ingresar como Profesional. 2. Revisar «Mis metas de este período». |
| Resultado esperado | Ve su meta con «Te faltan 20 para cumplir tu meta», los días que quedan del período y la torta de su cumplimiento. |
| Resultado obtenido | Coincide con lo esperado: 2 de 2 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_selenium.FlujosCriticosSeleniumTests.test_el_panel_del_profesional_muestra_metas_dias_y_torta; gestion_app.test_panel_funcionario.AlertasDelFuncionarioTests.test_avance_bajo_usa_coma_decimal |
| Defecto asociado | DEF-18, DEF-20, DEF-22 |
| Corrección | alertas.py usa el formato regional de Django (number_format, 2 decimales con coma), como el resto de la interfaz.; Con un ritmo menor que 1 por día, el mensaje dice «aproximadamente 1 cada N días» (N = días restantes / faltantes, hacia abajo); el redondeo hacia arriba solo se aplica con 1 o más por día.; La tarjeta cuenta las aprobadas del período que se está viendo (el de sus metas o el vigente) y lo nombra; las de otros períodos se informan aparte («N más de otros períodos (no suman a este)»). |
| Reejecución | DEF-18: Aprobado; DEF-20: Aprobado; DEF-22: Aprobado |

### CP-42 · Mensaje del Delegado al funcionario

| Campo | Detalle |
|---|---|
| Código | CP-42 |
| Nombre | Mensaje del Delegado al funcionario |
| Requerimiento asociado | REQ-08: Dashboard y semáforo por funcionario y delegación, con filtros y gráficos (RF-027 a RF-029, RF-060) |
| Prioridad | Media |
| Tipo de prueba | Funcional E2E (Selenium) (automatizada) |
| Precondiciones | Profesional de la delegación del Delegado. |
| Perfil de usuario | Delegado y Profesional |
| Datos de prueba | Texto del mensaje. |
| Pasos | 1. El Delegado pulsa «Enviar mensaje» en el semáforo y lo envía. 2. El Profesional ingresa y lo ve arriba de su panel. 3. Lo marca como leído. |
| Resultado esperado | El mensaje llega con autor y fecha; al marcarlo leído desaparece del panel y queda la fecha de lectura (A9). |
| Resultado obtenido | Coincide con lo esperado: 1 de 1 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_selenium.FlujosCriticosSeleniumTests.test_el_delegado_envia_un_mensaje_y_el_profesional_lo_lee |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-43 · Tope de 7 ingresos diarios, en el navegador

| Campo | Detalle |
|---|---|
| Código | CP-43 |
| Nombre | Tope de 7 ingresos diarios, en el navegador |
| Requerimiento asociado | REQ-10: Reglas del cliente: delegado, nombre y teléfono, 7 diarias, cierre semanal, gestión previa, felicitaciones, ausencias (RF-040 a RF-047) |
| Prioridad | Alta |
| Tipo de prueba | Funcional E2E (Selenium) (automatizada) |
| Precondiciones | Siete actividades registradas hoy. |
| Perfil de usuario | Profesional |
| Datos de prueba | Un octavo ingreso. |
| Pasos | 1. Abrir «Registrar actividad». 2. Completar y guardar. |
| Resultado esperado | Antes de guardar aparece «Alcanzaste el máximo de 7 ingresos de hoy…»; al guardar se rechaza con «El máximo de ingresos para el día es 7». |
| Resultado obtenido | Coincide con lo esperado: 1 de 1 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_selenium.FlujosCriticosSeleniumTests.test_al_superar_el_tope_diario_avisa_y_rechaza |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-44 · Carga de datos en volumen

| Campo | Detalle |
|---|---|
| Código | CP-44 |
| Nombre | Carga de datos en volumen |
| Requerimiento asociado | REQ-13: Evaluación 4: rendimiento con volumen de datos y usuarios simultáneos (RNF-002) |
| Prioridad | Media |
| Tipo de prueba | Preparación de carga (automatizada) |
| Precondiciones | Base de pruebas separada (SQLITE_PATH) con un período abierto. |
| Perfil de usuario | Administrador del servidor |
| Datos de prueba | cargar_volumen con valores pequeños. |
| Pasos | 1. Ejecutar cargar_volumen. 2. Revisar cuentas, metas, actividades y tareas creadas. 3. Repetir sin --confirmar-servidor con DEBUG=False. 4. Ejecutar --borrar. |
| Resultado esperado | Crea datos variados que respetan el tope diario; las claves son aleatorias y no se imprimen; con DEBUG=False se niega; --borrar deja la base como estaba. |
| Resultado obtenido | Coincide con lo esperado: 5 de 5 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_carga.CargarVolumenTests.test_crea_funcionarios_metas_actividades_y_tareas; test_carga.CargarVolumenTests.test_respeta_el_tope_diario_y_la_fecha_del_periodo; test_carga.CargarVolumenTests.test_las_cuentas_nuevas_no_tienen_clave_conocida_ni_se_imprime; test_carga.CargarVolumenTests.test_se_niega_con_debug_false_sin_confirmar; test_carga.CargarVolumenTests.test_no_se_repite_y_borrar_deja_la_base_como_estaba |
| Defecto asociado | DEF-26, DEF-27 |
| Corrección | Al borrar, las cuentas con auditoría se desactivan y se renombran «retirada.<id>.<usuario>»; la auditoría sigue apuntando al mismo funcionario.; La prueba calcula el día en Python, en hora de Chile, y compara con un instante en vez de __date. |
| Reejecución | DEF-26: Aprobado; DEF-27: Aprobado |

### CP-45 · Consultas sin N+1 y tiempo de respuesta con volumen

| Campo | Detalle |
|---|---|
| Código | CP-45 |
| Nombre | Consultas sin N+1 y tiempo de respuesta con volumen |
| Requerimiento asociado | REQ-13: Evaluación 4: rendimiento con volumen de datos y usuarios simultáneos (RNF-002) |
| Prioridad | Alta |
| Tipo de prueba | Rendimiento (automatizada) |
| Precondiciones | Datos de cargar_volumen. |
| Perfil de usuario | Profesional, Delegado y Coordinador |
| Datos de prueba | Un lote y luego el triple de funcionarios y el doble de actividades. |
| Pasos | 1. Contar las consultas de 7 páginas. 2. Agregar el segundo lote y volver a contar. 3. Medir el tiempo de cada página con volumen. |
| Resultado esperado | La cantidad de consultas no cambia con los datos y cada página responde bajo el umbral de la prueba. |
| Resultado obtenido | Coincide con lo esperado: 2 de 2 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_carga.ConsultasYTiempoTests.test_las_consultas_no_crecen_con_los_datos; test_carga.ConsultasYTiempoTests.test_las_paginas_responden_bajo_el_umbral_con_volumen |
| Defecto asociado | DEF-15, DEF-25, DEF-34 |
| Corrección | prefetch_related de ausencias, indicadores del equipo en una consulta (_totales_de compartido con la ficha), regla_de_mensajes evaluada una vez y nombre en la consulta agrupada. Semáforo del Coordinador: 737 → 65 consultas.; Las filas se agregan primero y las celdas con fórmula se pasan a texto en una sola pasada al final. Informe de 23.475 actividades: 108 s → 3,3 s; la protección contra fórmulas (CP-EVA-086) se mantiene.; Pendiente: leer los indicadores del equipo de una vez, como se hizo en DEF-15 para el semáforo. |
| Reejecución | DEF-15: Aprobado; DEF-25: Aprobado; DEF-34: No ejecutado |

### CP-46 · Carga con 10 usuarios simultáneos (Locust)

| Campo | Detalle |
|---|---|
| Código | CP-46 |
| Nombre | Carga con 10 usuarios simultáneos (Locust) |
| Requerimiento asociado | REQ-13: Evaluación 4: rendimiento con volumen de datos y usuarios simultáneos (RNF-002) |
| Prioridad | Alta |
| Tipo de prueba | Carga (manual) |
| Precondiciones | Servidor local con DEBUG=False y los datos de cargar_volumen. |
| Perfil de usuario | 6 Profesionales, 3 Delegados y 1 Coordinación virtuales |
| Datos de prueba | Locust: 10 usuarios, 2 minutos. |
| Pasos | 1. Ejecutar locust --headless -u 10 -r 5 -t 2m contra 127.0.0.1. 2. Comparar el p95 de cada página con el RNF-002. |
| Resultado esperado | Sin fallas; p95 de cada página bajo 2 s (consulta) o 5 s (tableros). |
| Resultado obtenido | 564 peticiones, 0 fallas; p95 global 350 ms; la página más lenta (Profesional: panel) 400 ms; ingreso 1.400 ms. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 08-12-2026 |
| Evidencia | docs/resultados/carga/usuarios_10_stats.csv |
| Defecto asociado | Ninguno |
| Corrección | - |
| Reejecución | - |

### CP-47 · Carga con 25 y 50 usuarios simultáneos (Locust)

| Campo | Detalle |
|---|---|
| Código | CP-47 |
| Nombre | Carga con 25 y 50 usuarios simultáneos (Locust) |
| Requerimiento asociado | REQ-13: Evaluación 4: rendimiento con volumen de datos y usuarios simultáneos (RNF-002) |
| Prioridad | Media |
| Tipo de prueba | Carga (manual) |
| Precondiciones | Igual que CP-46. |
| Perfil de usuario | 25 y 50 usuarios virtuales con la misma mezcla |
| Datos de prueba | Locust: 25 y 50 usuarios, 2 minutos cada corrida. |
| Pasos | 1. Ejecutar las dos corridas. 2. Comparar el p95 de cada página con el RNF-002. |
| Resultado esperado | Sin fallas; p95 de cada página dentro del RNF-002. |
| Resultado obtenido | Sin fallas en ninguna corrida. Con 25: todas las páginas cumplen salvo el ingreso (p95 3.700 ms). Con 50: el servidor de un proceso se satura (9,6 peticiones/s) y superan el límite los paneles, el tablero (8.500 ms), las actividades y el Tubo (DEF-16). Después de paginar (DEF-16), con 50 usuarios: las actividades bajan de 5.800 a 1.300 ms de p95 y de 575 a 62 KB, pero los paneles siguen sobre el límite (p95 6.000 ms) con el servidor de un proceso (usuarios_50_paginado_stats.csv). |
| Estado final | Fallido |
| Responsable | Por asignar |
| Fecha de ejecución | 08-12-2026 |
| Evidencia | docs/resultados/carga/usuarios_25_stats.csv, usuarios_50_stats.csv |
| Defecto asociado | DEF-16 |
| Corrección | La vista actividades usa el Paginator de Django (50 por página, parámetro «pagina»); los enlaces «Anterior» y «Siguiente» conservan los filtros. Medición después de corregir, 50 usuarios: p95 1.300 ms (Delegado) y 1.200 ms (Profesional), 62 KB por página. |
| Reejecución | DEF-16: Aprobado |

### CP-48 · Listado de actividades paginado

| Campo | Detalle |
|---|---|
| Código | CP-48 |
| Nombre | Listado de actividades paginado |
| Requerimiento asociado | REQ-13: Evaluación 4: rendimiento con volumen de datos y usuarios simultáneos (RNF-002) |
| Prioridad | Alta |
| Tipo de prueba | Rendimiento (automatizada) |
| Precondiciones | Datos de cargar_volumen con más de 50 actividades aprobadas en una delegación. |
| Perfil de usuario | Coordinador |
| Datos de prueba | Filtros estado=aprobada y una delegación. |
| Pasos | 1. Abrir «Actividades» con los filtros. 2. Pulsar «Siguiente». 3. Pedir una página que no existe. 4. Agregar otro lote y comparar el tamaño de la página. |
| Resultado esperado | Se muestran 50 actividades por página; «Siguiente» conserva los filtros y no repite filas; una página inexistente muestra la última; el tamaño de la página no crece con el volumen. |
| Resultado obtenido | Coincide con lo esperado: 3 de 3 pruebas automáticas aprobadas. |
| Estado final | Aprobado |
| Responsable | Por asignar |
| Fecha de ejecución | 13-12-2026 |
| Evidencia | test_carga.ListadoPaginadoTests.test_el_listado_se_pagina_y_conserva_los_filtros; test_carga.ListadoPaginadoTests.test_una_pagina_fuera_de_rango_muestra_la_ultima; test_carga.ListadoPaginadoTests.test_la_pagina_no_crece_con_el_volumen |
| Defecto asociado | DEF-35 |
| Corrección | Pendiente: paginar como el listado de actividades. Cambia la interfaz, así que lo decide el grupo antes de aplicarlo. |
| Reejecución | DEF-35: No ejecutado |

## 5. Registro de defectos

| Código | Caso | Fecha | Severidad | Detectado en | Descripción | Causa | Impacto | Corrección | Reejecución | Estado |
|---|---|---|---|---|---|---|---|---|---|---|
| DEF-01 | CP-33 | 24-11-2026 | Baja | Revisión de código antes de ejecutar el protocolo | El Meta de CompromisoForm (labels y widgets) estaba pegado por error dentro de ComentarioForm. | Bloque de código movido a la clase equivocada en una entrega anterior; el segundo «widgets» reemplazaba al primero. | El plazo de una tarea se escribía como texto libre (sin calendario) y el comentario perdía su etiqueta. | Se movieron labels y widgets a CompromisoForm (fecha con type="date") y ComentarioForm quedó con su propio Meta (forms.py). | Aprobado (1 prueba/s) | Corregido y verificado |
| DEF-02 | CP-20 | 24-11-2026 | Alta | Ejecución 2 de la suite de regresión (2 pruebas fallidas) | Al agregar el Tubo de cartas, el campo «tipo» quedó obligatorio y crear una tarea sin indicarlo fallaba. | El campo del modelo tiene valor por defecto, pero el ModelForm lo exigía al recibirlo vacío. | No se podían crear tareas desde integraciones o formularios que no enviaban el tipo. | CompromisoForm: «tipo» opcional con valor por defecto «solicitud» y sin cambio posible al editar (clean_tipo). | Aprobado (2 prueba/s) | Corregido y verificado |
| DEF-03 | CP-23 | 24-11-2026 | Media | Ejecución 2 de la suite de regresión | Los campos nuevos de la actividad (subtipo, hito, ingresar al Tubo, plazo) aparecían en una sección «Otros datos». | La plantilla agrupa los campos por nombre y los nuevos no estaban en ningún grupo. | Formulario desordenado: campos clave lejos de su contexto. | actividad_form.html: subtipo en «Qué se hizo»; hito, ingreso y plazo del Tubo en «Vinculación». | Aprobado (1 prueba/s) | Corregido y verificado |
| DEF-04 | CP-21 | 24-11-2026 | Baja | Ejecución 2 de la suite de regresión (2 pruebas fallidas) | La página del Tubo se renombró «Tubo de seguimiento», contra el término acordado por el equipo («Tubo de trabajo»), sin actualizar sus pruebas. | Se tomó el nombre de la guía sin revisar la decisión de interfaz previa ni las pruebas que la verifican. | Inconsistencia de nombres entre pantallas, pruebas y manual. | La página conserva «Tubo de trabajo»; las pestañas distinguen «Tubo de trabajo (seguimiento)» y «Tubo de cartas». El nombre del menú se decidió después con el equipo: «Tubo» (ver cambios de requisito). | Aprobado (2 prueba/s) | Corregido y verificado |
| DEF-05 | CP-21 | 24-11-2026 | Media | Ejecución 2 de la suite de regresión (2 pruebas fallidas) | El botón «+ Agregar al tubo de trabajo» dejó de conservar la delegación filtrada con el formato esperado. | Se antepuso el parámetro ?tubo= al enlace, también para el Tubo de trabajo. | La coordinación perdía la delegación preseleccionada al agregar una tarea. | agenda.html: el parámetro tubo solo se agrega en el Tubo de cartas. | Aprobado (2 prueba/s) | Corregido y verificado |
| DEF-06 | CP-20 | 24-11-2026 | Baja | Ejecución 3 de la suite (1 prueba con error) | Defecto del caso de prueba, no del sistema: los datos de CP-EVA-023 no incluían el estado inicial de la tarea. | El formulario de alta exige «estado»; los datos de la prueba lo omitían. | La prueba fallaba aunque la funcionalidad era correcta. | Se completaron los datos de la prueba con estado «ingresado». | Aprobado (1 prueba/s) | Corregido y verificado |
| DEF-07 | CP-10 | 24-11-2026 | Media | Revisión de las pantallas que muestran estados de actividad | Una actividad con antecedentes solicitados aparecía como «En preparación» en la lista, y su autor no recibía ningún aviso. | La plantilla de la lista y las alertas solo conocían los estados anteriores (pendiente, aprobada, rechazada). | El autor podía no enterarse de que debía completar antecedentes y la actividad quedaba sin revisar. | actividades.html muestra «Completar antecedentes solicitados» y alertas.py agrega la alerta con el detalle pedido por el verificador. | Aprobado (1 prueba/s) | Corregido y verificado |
| DEF-08 | CP-35 | 25-11-2026 | Baja | Auditoría de la matriz de accesos (sin sesión) | Sin sesión, la exportación de organizaciones respondía 404 en vez de pedir el inicio de sesión. | La vista exportar_organizaciones solo verificaba el permiso y no tenía @login_required (defecto anterior a la Evaluación 3). | No exponía datos, pero no era coherente con el resto de las rutas internas. | crud.py: @login_required en exportar_organizaciones. | Aprobado (1 prueba/s) | Corregido y verificado |
| DEF-09 | CP-06 | 25-11-2026 | Alta | Revisión de código del despliegue (Gunicorn con 3 workers) | El contador de intentos fallidos vivía en la caché en memoria, propia de cada proceso de Gunicorn. | Las pruebas corren en un solo proceso, así que no podían mostrar el problema; se detectó al revisar el despliegue. | Con 3 workers un atacante tenía hasta 15 intentos en vez de 5, y el bloqueo dependía del proceso que atendía cada intento. | settings.py: caché en archivos compartida por todos los procesos del servidor (CACHE_DIR, por defecto .cache/). | Aprobado (1 prueba/s) | Corregido y verificado |
| DEF-10 | CP-20 | 25-11-2026 | Media | Revisión de código del cálculo de metas | El ítem «Soluciones de ingresos al tubo» contaba también las cartas a las que se asignaba ese ítem. | Al agregar el Tubo de cartas sobre el mismo modelo, el cálculo del ítem no filtró por tipo. | Las cartas cambiaban el porcentaje de tareas realizadas y el semáforo del funcionario. | models.py (Indicador.calcular_avance): el ítem tipo tubo cuenta solo las tareas del Tubo de trabajo. | Aprobado (1 prueba/s) | Corregido y verificado |
| DEF-11 | CP-20 | 25-11-2026 | Baja | Revisión de los informes exportables | El informe del Tubo mezclaba tareas y cartas sin una columna que las distinguiera. | Las columnas del informe eran anteriores al Tubo de cartas. | El informe exportado no permitía separar tareas de cartas ni ver el RUT del solicitante. | informes.py: columnas «Tubo» (Trabajo o Cartas) y «RUT», al final para no mover las columnas existentes. | Aprobado (1 prueba/s) | Corregido y verificado |
| DEF-12 | CP-06 | 04-12-2026 | Media | Revisión de seguridad del despliegue (Nginx con socket unix) | Detrás de Nginx el bloqueo por intentos fallidos no conocía la IP de quien intentaba y contaba solo por usuario. | Con Gunicorn en un socket unix, REMOTE_ADDR llega vacío; el bloqueo no leía la IP real que envía el proxy. | Cualquiera podía bloquear una cuenta ajena equivocándose a propósito con su usuario. | cuentas.py y settings.py: con LOGIN_IP_HEADER (por ejemplo HTTP_X_REAL_IP, que Nginx sobrescribe) el bloqueo usa la IP real; sin configurar no se confía en la cabecera. | Aprobado (2 prueba/s) | Corregido y verificado |
| DEF-13 | CP-08 | 04-12-2026 | Media | Revisión de seguridad de los informes exportables | Un texto escrito por un usuario que empezaba con «=» se exportaba como fórmula en el Excel y en el CSV. | openpyxl guarda como fórmula todo texto que empieza con «=», y el CSV no neutralizaba los caracteres de inicio de fórmula. | Al abrir el informe, la planilla ejecutaba la fórmula (por ejemplo, un enlace a un sitio externo). | informes.py: texto_seguro antepone un apóstrofo en el CSV (también en la exportación de organizaciones) y el Excel guarda esas celdas como texto. | Aprobado (2 prueba/s) | Corregido y verificado |
| DEF-14 | CP-40 | 08-12-2026 | Alta | Presentación de diciembre; reproducido con seed_demo y con CP-REG-002 | Al confirmar «Realizada» una tarea ingresada al Tubo desde una actividad, el porcentaje de la delegación no subía. | tubo.crear_tarea no asignaba el ítem «tubo» del período: la tarea quedaba con item = None y el ítem no la contaba. | El trabajo del Tubo no se reflejaba en el cumplimiento ni en el semáforo. | tubo.item_tubo_para asigna el ítem al crear la tarea y avisa si el período no tiene uno; el comando asignar_item_tubo corrige las tareas existentes. | Aprobado (2 prueba/s) | Corregido y verificado |
| DEF-15 | CP-45 | 08-12-2026 | Alta | CP-CAR-006 (consultas con dos volúmenes de datos) | Paneles, semáforo, dashboard y tablero hacían una consulta por funcionario (N+1): el semáforo del Coordinador llegaba a 737 consultas. | Ausencias leídas por funcionario; resultados_por_persona armaba la ficha completa de cada persona; la regla de mensajes y la carga de trabajo consultaban por fila. | El tiempo de las páginas crecía con cada funcionario y actividad. | prefetch_related de ausencias, indicadores del equipo en una consulta (_totales_de compartido con la ficha), regla_de_mensajes evaluada una vez y nombre en la consulta agrupada. Semáforo del Coordinador: 737 → 65 consultas. | Aprobado (1 prueba/s) | Corregido y verificado |
| DEF-16 | CP-47 | 08-12-2026 | Media | Prueba de carga con Locust (25 y 50 usuarios) | El listado de actividades no tiene paginación: con el volumen de prueba la página del Delegado pesa 575 KB y crece con cada actividad. | La vista actividades arma la lista completa del ámbito en cada petición. | Con 50 usuarios simultáneos el p95 del listado llega a 5.800 ms, sobre el límite de 2 s del RNF-002. | La vista actividades usa el Paginator de Django (50 por página, parámetro «pagina»); los enlaces «Anterior» y «Siguiente» conservan los filtros. Medición después de corregir, 50 usuarios: p95 1.300 ms (Delegado) y 1.200 ms (Profesional), 62 KB por página. | Aprobado (3 prueba/s) | Corregido y verificado |
| DEF-17 | CP-37 | 08-12-2026 | Baja | CP-SEL-003 (Selenium) | Al entrar por URL a una página no permitida, el sistema redirige al inicio con el aviso de permiso en vez de responder 403. | Los decoradores y mixins de permisos (rol_requerido, PermisoRequeridoMixin) redirigen con un mensaje; es una decisión anterior de interfaz. | No expone datos (el intento se audita), pero no cumple la expectativa de la guía (403). | Corregido el 13-12-2026. permisos._denegar responde 403 con templates/403.html: el aviso «No tienes permiso para acceder a esta sección.», la barra de navegación y el enlace «Volver a Mi panel», sin datos de la página negada; el intento sigue en la auditoría. Lo usan permiso_requerido, PermisoRequeridoMixin, rol_requerido, RolRequeridoMixin y compromiso_nuevo. Sin sesión se sigue yendo al inicio de sesión, y un registro de otra delegación sigue respondiendo 404. | Aprobado (3 prueba/s) | Corregido y verificado |
| DEF-18 | CP-41 | 08-12-2026 | Baja | Captura de CP-SEL-007 (Selenium) | La alerta «Avance bajo el umbral» mostraba los porcentajes con punto decimal («0.00 % frente a 25.81 %»), distinto del resto de la interfaz. | El texto de la alerta usaba el Decimal sin formato. | Lectura inconsistente de los porcentajes. | alertas.py usa el formato regional de Django (number_format, 2 decimales con coma), como el resto de la interfaz. | Aprobado (1 prueba/s) | Corregido y verificado |
| DEF-19 | CP-36 | 08-12-2026 | Media | Ejecución en serie de plan_pruebas y protocolo_pruebas | En la suite completa las 9 pruebas Selenium quedaban «no ejecutadas»: la clase fallaba en setUpClass con IntegrityError UNIQUE (django_content_type.app_label, django_content_type.model). Solas pasaban. | Defecto del caso de prueba. Con serialized_rollback, Django restaura los tipos de contenido con sus id originales; antes corren las pruebas de migraciones de test_integracion (TransactionTestCase), cuyo flush los recrea con otros id. | Los casos CP-36 a CP-43 aparecían bloqueados y los criterios de éxito salían «No cumple» aunque la aplicación estaba bien. | test_selenium.py borra los tipos de contenido recreados antes de restaurar (_fixture_setup); la base recién vaciada no tiene otros datos que dependan de ellos. | Aprobado (1 prueba/s) | Corregido y verificado |
| DEF-20 | CP-41 | 08-12-2026 | Baja | Prueba manual del 08-12-2026 (panel del Profesional) | El ritmo necesario decía «1 por semana (1 por día)» cuando faltaban 2 actividades en 24 días. | medicion.ritmo_necesario redondeaba hacia arriba el ritmo diario también cuando era menor que 1 (2/24 = 0,08 → 1 por día). | El funcionario leía que debía registrar una actividad diaria, doce veces más de lo necesario. | Con un ritmo menor que 1 por día, el mensaje dice «aproximadamente 1 cada N días» (N = días restantes / faltantes, hacia abajo); el redondeo hacia arriba solo se aplica con 1 o más por día. | Aprobado (3 prueba/s) | Corregido y verificado |
| DEF-21 | CP-17 | 08-12-2026 | Baja | Prueba manual del 08-12-2026 (semáforo del Delegado) | En la misma pantalla aparecían tres porcentajes esperados distintos (75,00 %, 74,86 % y 74,73 %) sin explicación. | Intencional (regla 9), pero no explicado: el encabezado usaba el esperado del período sin ajustar (69/92 días); cada persona, el suyo descontando sus días de ausencia (Delegado Centro, 1 día: 68/91); la delegación y la alerta, el promedio del equipo (74,86 %). Además la alerta del Coordinador usaba el esperado sin ajustar. | Las diferencias del semáforo no se podían comprobar contra el esperado del encabezado. | Se mantiene el ajuste por ausencias. El encabezado explica que el esperado baja con las ausencias; cada fila, la delegación y la alerta «Avance bajo el umbral» muestran la diferencia frente a su propio esperado («−X puntos frente a 74,73 %») y, si la persona tiene ausencias, «(descuenta N días de ausencia)». La alerta usa el esperado de la fila del semáforo. | Aprobado (3 prueba/s) | Corregido y verificado |
| DEF-22 | CP-41 | 08-12-2026 | Baja | Prueba manual del 08-12-2026 (panel del Profesional) | La tarjeta «Aprobadas: N, suman al avance de las metas» del panel del Profesional contaba actividades de otros períodos. | El panel usaba el conteo de _resumen_operacional, que cuenta todas las aprobadas del ámbito sin filtrar por período. | La cifra no coincidía con el avance de las metas del período que se estaba viendo. | La tarjeta cuenta las aprobadas del período que se está viendo (el de sus metas o el vigente) y lo nombra; las de otros períodos se informan aparte («N más de otros períodos (no suman a este)»). | Aprobado (2 prueba/s) | Corregido y verificado |
| DEF-23 | CP-23 | 08-12-2026 | Baja | Prueba manual del 08-12-2026 (ficha de actividad) | El «Recorrido» de la ficha de actividad no mostraba cuándo se ingresó al Tubo. | La línea de tiempo solo listaba el registro, las evidencias y las revisiones. | No se veía en la ficha quién decidió el ingreso al Tubo ni cuándo, ni el folio de la tarea. | views._recorrido arma los pasos en orden de fecha y agrega «Ingresada al Tubo como <folio>» con la fecha y quien lo decidió (el primer historial de la tarea); si la actividad se vinculó a una tarea existente, dice «Vinculada a la tarea <folio> del Tubo». | Aprobado (3 prueba/s) | Corregido y verificado |
| DEF-24 | CP-38 | 08-12-2026 | Baja | Prueba manual del 08-12-2026 (formulario de actividad) | Se informó que la lista «Tarea del tubo de trabajo vinculada» del formulario de actividad venía con una tarea elegida por defecto. | No reproducido: el campo no tiene valor inicial, es opcional (Django agrega «---------») y ninguna plantilla ni script elige una tarea. Lo observado puede deberse a que el navegador conserva la selección anterior al recargar la página. | Ninguno comprobado. | Sin cambios en el código: la prueba confirma que la opción elegida es la vacía aunque haya tareas abiertas. | Aprobado (1 prueba/s) | No reproducido |
| DEF-25 | CP-45 | 12-12-2026 | Alta | Prueba de volumen del 12-12-2026 (30 delegaciones, 23.475 actividades, MySQL y Gunicorn) | Exportar un informe a Excel tardaba más de 100 s con 23.000 filas y superaba el tiempo límite de Gunicorn (30 s), que responde 502. | respuesta_excel consultaba hoja.max_row después de agregar cada fila, para dejar como texto lo que parece fórmula. openpyxl calcula max_row recorriendo todas las celdas, así que el tiempo crecía con el cuadrado de las filas. | Desde unas 5.000 filas la exportación a Excel del informe de actividades falla en el servidor; el CSV no estaba afectado. | Las filas se agregan primero y las celdas con fórmula se pasan a texto en una sola pasada al final. Informe de 23.475 actividades: 108 s → 3,3 s; la protección contra fórmulas (CP-EVA-086) se mantiene. | Aprobado (2 prueba/s) | Corregido y verificado |
| DEF-26 | CP-44 | 12-12-2026 | Baja | Prueba de volumen del 12-12-2026 (segunda carga después de --borrar) | Después de cargar_volumen --borrar, el comando no se podía volver a ejecutar si alguna cuenta de carga tenía eventos en la auditoría. | Las cuentas con auditoría se desactivan en vez de eliminarse (RNF-008), pero conservaban el prefijo «carga.» y el comando revisa ese prefijo antes de cargar. | El comando repetía «Bórralos antes con --borrar» aunque ya se hubieran borrado; solo afecta la herramienta de pruebas de carga. | Al borrar, las cuentas con auditoría se desactivan y se renombran «retirada.<id>.<usuario>»; la auditoría sigue apuntando al mismo funcionario. | Aprobado (1 prueba/s) | Corregido y verificado |
| DEF-27 | CP-44 | 12-12-2026 | Baja | Suite completa ejecutada sobre MySQL (MariaDB 10.11) el 12-12-2026 | La prueba CP-CAR-002 fallaba en MySQL: contaba 56 actividades en un solo día y el máximo es 7. | La prueba agrupaba por día con TruncDate, que en MySQL necesita las tablas de zonas horarias; sin ellas devuelve NULL y todas las actividades caen en el mismo grupo. El código de la aplicación ya evita TruncDate y __date por este motivo; solo la prueba los usaba. | Ninguno en la aplicación: era un falso negativo de la prueba en MySQL (en SQLite pasaba). | La prueba calcula el día en Python, en hora de Chile, y compara con un instante en vez de __date. | Aprobado (1 prueba/s) | Corregido y verificado |
| DEF-28 | CP-21 | 12-12-2026 | Alta | Revisión de seguridad de la API REST antes de la app Android (12-12-2026) | Por la API, un Profesional podía marcar su propia tarea del Tubo como «Realizada», algo que la web le prohíbe. | La API validaba solo la transición de estados; la regla de la web (puede_confirmar_tarea) no estaba en el serializer de tareas. | Una tarea realizada suma al ítem del Tubo y al porcentaje de la delegación: el Profesional podía subir su propio puntaje sin la confirmación del Delegado. | TareaSerializer.validate exige puede_confirmar_tarea para llevar una tarea a «Realizada» (403). Se agregan las acciones POST /api/v1/tareas/{id}/confirmar/ y /plazo/, con las mismas reglas que la ficha de la tarea en la web. | Aprobado (2 prueba/s) | Corregido y verificado |
| DEF-29 | CP-08 | 12-12-2026 | Crítica | Revisión de seguridad de la API REST (12-12-2026) | Por la API, un Profesional podía mover sus tareas y actividades a otra delegación, cambiar el responsable de la tarea y vincular un vecino de otra delegación, cuyo nombre aparecía en la respuesta. | El alcance por delegación se aplicaba al crear, pero al modificar los campos relacionados aceptaban cualquier id. | Expone datos personales de vecinos de otra delegación (Ley 19.628) y altera la medición de otra delegación. | OpcionesSegunPerfilMixin limita los registros que cada perfil puede elegir, igual que las listas de CompromisoForm y ActividadForm en la web. Un id ajeno responde 400 con el mismo mensaje que un id inexistente. | Aprobado (4 prueba/s) | Corregido y verificado |
| DEF-30 | CP-07 | 12-12-2026 | Media | Revisión de seguridad de la API REST (12-12-2026) | Cambiar la contraseña o desactivar al funcionario no cerraba las sesiones de la API: los tokens anteriores seguían sirviendo y se podían renovar. | SimpleJWT valida la firma y el vencimiento del token, pero no revisaba si la contraseña cambió ni el estado del funcionario. | Con un teléfono perdido o un token robado, el acceso seguía hasta 24 horas aunque se cambiara la contraseña. | CHECK_REVOKE_TOKEN y CHECK_USER_IS_ACTIVE en SIMPLE_JWT; AutenticacionJWT rechaza a un funcionario desactivado; la renovación revisa la cuenta de nuevo. | Aprobado (3 prueba/s) | Corregido y verificado |
| DEF-31 | CP-06 | 12-12-2026 | Media | Revisión de seguridad de la API REST (12-12-2026) | El límite de solicitudes de la API (10 por minuto a /api/token/) se saltaba enviando una cabecera X-Forwarded-For distinta en cada solicitud. | Las clases de límite de Django REST Framework identifican al cliente con X-Forwarded-For tal como llega, y esa cabecera la escribe el cliente. | Permitía probar contraseñas de muchos usuarios sin límite por IP (el bloqueo por usuario es un control aparte). | api/limites.py cuenta por la IP de cuentas._ip (LOGIN_IP_HEADER o REMOTE_ADDR). En el servidor, Nginx toma la IP real de CF-Connecting-IP solo desde las IP de Cloudflare y la entrega en X-Real-IP. | Aprobado (2 prueba/s) | Corregido y verificado |
| DEF-32 | CP-08 | 12-12-2026 | Media | Revisión de seguridad de la API REST (12-12-2026) | GET /api/v1/funcionarios/ entregaba a un Profesional el nombre, cargo, delegación y estado de los funcionarios de todas las delegaciones. | El listado de funcionarios no filtraba por delegación para los perfiles locales; solo ocultaba los datos de la cuenta. | Un perfil local veía más de lo que muestra la web, que limita los funcionarios a su delegación. | FuncionarioViewSet.get_queryset: Delegado y Profesional ven a los funcionarios activos de su delegación y a sí mismos, como el filtro del Tubo. | Aprobado (2 prueba/s) | Corregido y verificado |
| DEF-33 | CP-07 | 12-12-2026 | Baja | Revisión de seguridad de la API REST (12-12-2026) | Swagger, ReDoc y el esquema OpenAPI se veían sin iniciar sesión, con todas las rutas de la API. | Las vistas de drf-spectacular se publicaron con el permiso por omisión del paquete, que permite el acceso anónimo. | No entregaba datos, pero mostraba a cualquiera el mapa completo de la API. | /api/docs/ y /api/redoc/ piden iniciar sesión en la web; /api/schema/ acepta sesión o token. API_DOCS=False las oculta. | Aprobado (2 prueba/s) | Corregido y verificado |
| DEF-34 | CP-45 | 12-12-2026 | Alta | Prueba de volumen del 12-12-2026 (30 delegaciones, 481 funcionarios, 23.475 actividades, MySQL y Gunicorn) | La matriz de cumplimiento por cargos tarda unos 7 s y hace unas 3.200 consultas con 481 funcionarios. | salon.matriz_por_cargos calcula la ficha personal de cada funcionario por separado (consulta repetida por funcionario, N+1). | La página crece con cada funcionario; con más delegaciones se acerca al tiempo límite de Gunicorn (30 s). | Pendiente: leer los indicadores del equipo de una vez, como se hizo en DEF-15 para el semáforo. | No ejecutado (0 prueba/s) | Abierto |
| DEF-35 | CP-48 | 12-12-2026 | Alta | Prueba de volumen del 12-12-2026 (30 delegaciones, 23.475 actividades, 2.200 tareas) | Informes, Tubo de seguimiento, solicitudes y alertas muestran todos los registros en una sola página. | Esas vistas no tienen paginación, a diferencia del listado de actividades (DEF-16). | Con el volumen de prueba, informes pesa 6 MB y tarda 6,6 s; el Tubo, 5 MB; alertas, 3 MB; solicitudes, 2 MB y 7,7 s. | Pendiente: paginar como el listado de actividades. Cambia la interfaz, así que lo decide el grupo antes de aplicarlo. | No ejecutado (0 prueba/s) | Abierto |
| DEF-36 | CP-32 | 12-12-2026 | Baja | Revisión responsiva con un navegador automatizado a 390 px de ancho (12-12-2026) | En el celular, la tabla del semáforo hace que toda la página se desplace 246 px hacia el lado. | Textos ocultos para lectores de pantalla (.visually-hidden) quedan fuera del contenedor .table-responsive, que no tiene position: relative. | Solo presentación: los datos se ven, pero la página se mueve de lado. | Pendiente: .table-responsive { position: relative; } en la hoja de estilos. Cambia la interfaz, así que lo decide el grupo. | No ejecutado (0 prueba/s) | Abierto |
| DEF-37 | CP-36 | 12-12-2026 | Baja | Prueba manual del ingreso en Microsoft Edge (12-12-2026) | En Microsoft Edge, el campo de contraseña del ingreso muestra dos íconos de ojo. | Edge agrega su propio botón para mostrar la contraseña (::-ms-reveal) además del botón del sistema. | Solo presentación: los dos íconos funcionan. | Pendiente: input[type="password"]::-ms-reveal { display: none; } en la hoja de estilos. Cambia la interfaz, así que lo decide el grupo. | No ejecutado (0 prueba/s) | Abierto |

## 6. Pruebas actualizadas por cambio de requisito

No son defectos: la guía de la Evaluación 3 cambió el comportamiento esperado y estas pruebas existentes se ajustaron para verificar el nuevo.

| Prueba | Cambio de requisito |
|---|---|
| test_unit_actividades.ValidacionUnitTests.test_la_revision_solo_aprueba_o_rechaza | La revisión agrega «solicitar más antecedentes». |
| test_unit_organizacion.FuncionarioFormUnitTests.test_al_crear_la_contrasena_es_obligatoria | Sin contraseña escrita se genera una temporal. |
| test_unit_medicion.FichaPersonalUnitTests.test_resumen_de_evidencias_por_estado | Nuevo estado de evidencia «más antecedentes». |
| test_integracion.MantenedoresTests (2 pruebas), test_unit_seguridad.AccesoPorPerfilTests (2), test_unit_transversal.MantenedoresUnitTests, test_unit_interfaz.IndiceDeMantenedoresTests | De 12 a 17 mantenedores (territorios, vecinos, membresías, hitos y subtipos). |
| test_integracion.SeedDemoTests.test_carga_el_modelo_nuevo_con_sus_datos_de_demostracion | Los datos demo incluyen una carta y las tablas nuevas. |
| test_unit_plan_pruebas.ArmadoDelPlanTests.test_el_catalogo_tiene_los_casos_de_uso_y_los_38_requisitos | El catálogo de requisitos suma RF-051 a RF-062. |
| test_unit_compromisos.TuboDeTrabajoUnitTests.test_la_pagina_dice_tubo_de_trabajo_y_el_menu_tareas, test_unit_interfaz.EncabezadoPieYAccesibilidadTests.test_el_menu_marca_la_seccion_activa_sin_cambiar_sus_enlaces | Revisión del equipo (25-11-2026): el menú pasa de «Tareas» a «Tubo», porque ahora reúne el Tubo de trabajo y el Tubo de cartas (una carta no es una tarea). |

## 7. Historial de ejecuciones de la suite completa

| N.º | Fecha | Pruebas | Con falla | Observación |
|---|---|---|---|---|
| 1 | 24-11-2026 | 727 | 0 | Línea base antes de los cambios de la Evaluación 3 (todas aprobadas). |
| 2 | 24-11-2026 | 727 | 18 | 7 fallas por 4 defectos reales (DEF-02 a DEF-05) y 11 por requisitos que la guía cambió (pruebas actualizadas, ver sección 6). |
| 3 | 24-11-2026 | 784 | 1 | Defecto del caso de prueba DEF-06. |
| 4 | 24-11-2026 | 74 | 1 | Ejecución parcial (protocolo y plan): 1 falla por el catálogo de requisitos ampliado (cambio de requisito, sección 6). |
| 5 | 25-11-2026 | 796 | 1 | La corrección de DEF-11 agregó la columna «Tubo» al inicio del informe y movió las existentes; se trasladó al final. |
| 6 | 08-12-2026 | 872 | 0 | Línea base antes de los cambios de diciembre (Evaluación 4). |
| 7 | 08-12-2026 | 7 | 3 | Ejecución parcial de test_carga.py: DEF-15 (N+1) y 2 fallas del caso de prueba (tareas creadas antes que las metas; búsqueda de «password» en la salida). |
| 8 | 08-12-2026 | 913 | 0 | Suite completa después de corregir DEF-15. |
| 9 | 08-12-2026 | 9 | 2 | Primera ejecución de la suite Selenium (Chrome): 2 fallas del caso de prueba (texto del error de ingreso y permisos de consulta del Profesional); se ajustaron al comportamiento definido. |
| 10 | 08-12-2026 | 886 | 3 | Ejecución en serie de diagnóstico desde manage.py shell: la clase Selenium falló en setUpClass (DEF-19). Las otras 2 fallas se debieron a ejecutar fuera de «manage.py test» (EJECUTANDO_PRUEBAS falso), no al código. |
| 11 | 13-12-2026 | 1018 | 0 | Ejecución que generó este protocolo (90 s). |

## 8. Incidencias de configuración resueltas

| Incidencia | Causa | Solución |
|---|---|---|
| La suite completa tardaba más de 10 minutos. | Cada prueba crea usuarios y PBKDF2 (1.000.000 de iteraciones) es lento a propósito. | Solo al ejecutar pruebas se usa un hasher rápido (settings.EJECUTANDO_PRUEBAS); producción sigue con PBKDF2. La suite bajó a menos de 1 minuto. |
| Los acentos de los mensajes de migración se ven mal en la consola de Windows. | La consola usa la página de códigos cp1252. | Ejecutar con la variable PYTHONIOENCODING=utf-8 o en Windows Terminal; no afecta los datos (la base usa utf8mb4). |
| Riesgo detectado al diseñar el bloqueo de ingreso: sus intentos fallidos podían bloquear el login en otras pruebas. | La caché en memoria dura todo el proceso de pruebas. | En pruebas el máximo de intentos es muy alto y las pruebas del bloqueo fijan el suyo con override_settings y limpian la caché. |
| La migración 0030 fallaría si ya existieran metas duplicadas. | Se agregó una restricción única (ítem, funcionario). | La migración verifica antes y, si hay duplicados, se detiene con la lista de filas a corregir en vez de dejar la base a medias. |
| Advertencia de WhiteNoise «No directory at: staticfiles» al ejecutar pruebas o runserver. | En desarrollo no se ejecuta collectstatic, así que la carpeta no existe. | Es inofensiva en desarrollo; en el servidor se ejecuta python manage.py collectstatic --noinput (paso 6 del despliegue) y desaparece. |
