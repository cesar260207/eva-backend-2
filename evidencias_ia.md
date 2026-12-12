# Evidencias de uso de Inteligencia Artificial

## Prompt 1
**Pregunta:** "Necesito un proyecto Django con dos aplicaciones independientes, una para delegaciones y otra para gestión, usando Bootstrap local y JSON para alimentar las pantallas. Diseña la estructura y la lógica para leer solicitudes y metas desde archivos JSON."

**Respuesta de apoyo:** El asistente propuso una arquitectura con:
- proyecto principal `gestion_laserena`
- apps `delegaciones_app` y `gestion_app`
- archivo `base.html` con navbar y pie de página
- lectura de JSON desde una carpeta `data/`
- funciones de procesamiento para estados y semáforos
- plantillas heredadas de Bootstrap

**Implementación realizada:** Se aplicó esa estructura en el proyecto, con vistas, rutas y plantillas compartidas para la administración territorial.



## Prompt 2

Utilizamos La IA del Visual Studio Code para la implementacion de algunos logos e imagenes que estan distribuidos por el proyecto debido a algunos problemas de integracion y de deformaciones que les ocurrian al integrar las imagenes pero gracias a esta logramos insertarla de la mejor manera posible.

## Prompt 3
**Pregunta:** "quiero colocar esa imagen como en la presentacion de la pagina como el landing pages nose si me entiendes".

**Respuesta de apoyo:** Se sugirio transformar el header principal en una portada tipo landing page con fondo rojo, texto grande y la marca institucional centrada.

**Implementación realizada:** Se ajustó la plantilla base para que el hero principal de la página tuviera una presentación visual más impactante y acorde a la referencia enviada.

## Prompt 4
**Pregunta:** "pasame el link para comprobar que se actualizo y enciende el entorno".

**Respuesta de apoyo:** Se indicaron las rutas locales y se ejecutó el proyecto con Django para verificar que la aplicación quedaba levantada correctamente.

**Implementación realizada:** Se validó con `python manage.py check` y se confirmó que la aplicación respondía en `http://localhost:8000`.


## Prompt 5
**Pregunta:** "esa es la url donde esta mi imagen".

**Respuesta de apoyo:** Se utilizó la imagen real enviada por el usuario como recurso local del proyecto para reemplazar la marca provisional.

**Implementación realizada:** Se copió la imagen a `static/images/logo_municipalidad_serena.jpg` y se vinculó al hero principal del landing page.

## Prompt 6
**Pregunta:** "puedes subir los cambios al repositorio de github?".

**Respuesta de apoyo:** Se revisó el estado del repositorio y se procedió a hacer el `commit` y `push` al remoto de GitHub.

**Implementación realizada:** Los cambios del branding del landing page quedaron subidos a GitHub en el repositorio principal del proyecto.

## Prompt 7 - Migracion y administracion relacional (Sumativa 2)

**Solicitud:** Se compartio feedback de revision sobre modelos Django, migraciones, datos JSON, Django Admin, los ocho mantenedores, variables de entorno, archivos estaticos y evidencia de la evaluacion.

**Respuesta de apoyo:** Se priorizaron las correcciones observadas y se propusieron mejoras incrementales a la persistencia relacional, los formularios, la busqueda y el despliegue.

**Implementacion realizada:** Se corrigio la generacion del codigo de actividades desde el modelo; se agregaron representaciones legibles en modelos; se ajustaron la busqueda y desactivacion de delegaciones; se preservo la fecha de ingreso importada; se agrego busqueda a Agenda y una tabla historica basada en `MedicionDelegacion` al Resumen; se incorporaron WhiteNoise y Gunicorn a la configuracion; y se actualizaron los documentos del modelo de datos y la checklist.

## Prompt 8 - Correccion de rutas del CRUD de Catalogo

**Prompt literal del usuario:** "otro feedback:" seguido por el informe de revision que identifica el conflicto entre la ruta de Catalogo y la ruta generica, solicita ordenar las rutas, anota que faltan pruebas del CRUD y recomienda corregir la checklist.

**Respuesta de apoyo:** Se confirmo el conflicto por orden de evaluacion de rutas y se aplicaron las correcciones solicitadas. Se agregaron pruebas para comprobar que la URL canonica usa la plantilla propia, que el alta y validacion de duplicados funcionan, que eliminar exige POST y que un funcionario no accede al mantenedor.

**Implementacion realizada:** Las rutas especificas de Catalogo quedaron antes de la ruta generica `<slug:slug>`, se agrego un comentario preventivo, se ajusto la checklist y se documento la politica de eliminacion del catalogo.

## Prompt 9 - CRUD propio de Actividades y Evidencias

**Solicitud (resumida):** Completar el CRUD propio de los mantenedores Actividades y Evidencias con el mismo patrón de Delegaciones y Catálogo. En Actividades, agregar edición y eliminación reales al listado existente `/actividades/` sin crear un segundo listado, evaluar si conviene bloquear la edición de actividades aprobadas o rechazadas, advertir que eliminar una actividad borra sus evidencias y enlazar la tarjeta del índice de mantenedores a ese listado. En Evidencias, construir en `/administracion/evidencias/` una lista con búsqueda, un formulario de alta y edición con selector de actividad y una eliminación con confirmación, declarando sus rutas antes de la ruta genérica. Registrar cada acción en `Auditoria`, agregar pruebas por CRUD, ejecutar `check`, `makemigrations --check --dry-run` y `test`, y actualizar la checklist, el modelo de datos y este archivo, sin tocar Perfiles ni Períodos.

**Respuesta de apoyo:** Se revisaron primero las vistas, formularios, rutas y plantillas de Catálogo y Delegaciones para replicar su estilo. Se propuso bloquear la edición y eliminación de actividades aprobadas, porque ya suman al avance de las metas, y permitir corregir las rechazadas devolviéndolas a revisión. También se detectó que las rutas nuevas `actividad/<codigo>/editar/` y `actividad/<codigo>/eliminar/` debían declararse antes de `actividad/<codigo>/<decision>/`, que de lo contrario las capturaba como una decisión de revisión.

**Implementación realizada:** Vistas `actividad_editar` y `actividad_eliminar`, restringidas al autor o a administración y coordinación, con confirmación por GET, borrado por POST y auditoría; botones Modificar y Eliminar reales en `actividades.html` y la tarjeta de Actividades enlazada a `/actividades/`. Vistas `evidencia_lista`, `evidencia_form` y `evidencia_eliminar` con el formulario `EvidenciaMantenedorForm` y tres plantillas nuevas al estilo de Catálogo. Clases de prueba `ActividadCRUDTests` y `EvidenciaCRUDTests`, y las decisiones documentadas en `MODELO_DATOS.md`.

---

# Evaluación Sumativa 3 — Autenticación, perfiles, recuperación de contraseña y salida de Django Admin

Herramienta usada: **Claude Code** (asistente de IA dentro de VS Code), trabajando directamente sobre el repositorio.

## Prompt 10 — Diagnóstico contra la rúbrica

**Prompt literal:** "Necesito que revises este directorio de trabajo y esta rubrica adjuntada. Dinos, qué nos falta. Y QUÉ Tenemos listo. Directo al grano." (con el PDF de la pauta adjunto).

**Qué respondió la IA:** Leyó el código y comparó cada criterio de la rúbrica. Nos dijo que ya teníamos login y logout, los 8 mantenedores, las transacciones, la base de datos y EC2, y que nos faltaban cuatro cosas que valían 40 puntos:
- No existía la recuperación de contraseña.
- Los perfiles no usaban los grupos de Django.
- Todos los perfiles veían el mismo dashboard.
- El README seguía presentando Django Admin como la forma de administrar.

**Cómo lo usamos:** Esa lista fue nuestro plan de trabajo, ordenado por puntaje.

## Prompt 11 — Implementación

**Prompt literal:** "Haz todo, MENOS el documento técnico de PDF/Word. Indícame qué cambiaste, CÓMO implementaste cada punto, y en dónde. En evidencias IA dime cómo ayudó la IA, con un lenguaje humano y directo al grano."

**Cómo ayudó la IA, punto por punto:**

1. **Perfiles con grupos de Django.**
   - **Qué propuso:** No borrar nuestros roles (delegado, verificador, etc.), porque todo el flujo de actividades depende de ellos, y montar encima tres grupos de Django: Administrador, Supervisor y Administrativo, cada uno con permisos reales (`view`, `add`, `change` y `delete` por tabla).
   - **Qué hizo:** Escribió la migración `0015_perfiles_de_acceso`, que crea los grupos y además asigna perfil a los usuarios que ya estaban en la base de EC2, para no tener que hacerlo a mano.
2. **Mantenedores protegidos por permisos.**
   - **Qué hizo:** Cambió el control de acceso para que cada pantalla (listar, crear, editar, eliminar) pida su permiso de Django, y los botones se muestran u ocultan según esos permisos.
   - **Qué encontró:** Al correr las pruebas, detectó un caso que no habíamos pensado: un funcionario desactivado seguía teniendo los permisos de su grupo. Lo corrigió con un backend de autenticación propio (`backends.py`).
3. **Asignación de grupo al crear usuarios.**
   - **Qué hizo:** Agregó el campo "Perfil de acceso" al formulario de funcionarios.
   - **Qué validó:** Que un perfil no quede por debajo del rol (por ejemplo, un rol administrador con perfil Administrativo se rechaza).
4. **Paneles por perfil.**
   - **Qué hizo:** Creó una vista `panel` y tres plantillas distintas. Al iniciar sesión, cada usuario llega al panel de su perfil:
     - Administrador: visión global y gestión de usuarios.
     - Supervisor: información operacional y los mantenedores autorizados.
     - Administrativo: solo sus funciones y la lista de lo que tiene restringido.
5. **Recuperación de contraseña.**
   - **Qué recomendó:** Usar las vistas que Django ya trae (generan un token firmado, de un solo uso y con vencimiento) en vez de programar el token a mano, porque son más seguras. Hizo nuestras las plantillas y el correo, y dejó el cambio registrado en la auditoría.
   - **Qué nos avisó:** Que AWS bloquea el puerto 25, y que por eso hay que usar Gmail por el 587 con una "contraseña de aplicación".
6. **Fuera Django Admin.**
   - **Qué hizo:** Quitó la ruta `/admin/` y la app del proyecto.
   - **Qué reemplazó:** Las pruebas que dependían del Admin las cambió por pruebas de que `/admin/` responde 404.
7. **Pruebas.**
   - **Qué escribió:** El archivo nuevo `test_unit_seguridad.py`, con 21 pruebas: perfiles, permisos, paneles, creación de usuarios con grupo y el flujo completo de recuperación (el correo se envía, el enlace funciona una sola vez, un token falso se rechaza y se ingresa con la clave nueva).
   - **Qué corrigió de paso:** Errores que nosotros no habríamos visto a simple vista, como un `initial` que debía ser la clave del grupo y no el objeto.

**Verificación:** La IA corrió `python manage.py test` (517 pruebas en verde) y recorrió con las cuentas demo los tres paneles y el flujo de recuperación, usando un correo de prueba. A nosotros nos tocó revisar cada cambio y probar el envío con un correo real (Gmail) desde EC2.

**Lo que la IA no hizo:** No escribió el documento técnico en PDF/Word, no levantó la instancia EC2 ni configuró la cuenta de Gmail. Eso lo hicimos nosotros.

## Prompt 12 — Ajustes pedidos en la revisión del equipo

**Prompt literal:** Pegamos la lista de pendientes de nuestra reunión ("Creación de compromisos… Botón para subir evidencia… Indicador de evidencia… Limpieza de plantilla… Estados de revisión… Restricción de vista del Delegado… Separación de roles… Diseño de interfaz") y pedimos "dinos qué cambiaste".

**Cómo ayudó la IA:**

- **Compromisos.** Nos propuso una regla clara y la dejó escrita en la agenda: la coordinación crea y asigna a un delegado; el delegado o funcionario registra los de su delegación.
- **Evidencias.** Separó "Subir evidencia" en una pantalla propia, agregó la columna "Evidencia" (cargada o sin evidencia) en el listado y sacó el formulario de carga de la vista de revisión.
- **Revisión.** Quitó "Solicitar corrección": ahora solo se aprueba, o se rechaza con un motivo obligatorio.
- **Ámbito del delegado.** Encontró todos los lugares donde un delegado veía otras delegaciones (medición, semáforo, resumen, informes, filtros y la página de delegación) y los limitó a la suya.
- **Coordinador y delegado.** Creó la pantalla "Delegados" para la coordinación.
- **Diseño.** Reorganizó el menú y aplicó el estilo "más cuadrado".

**Dónde la corregimos nosotros:** Al principio la IA convirtió la cuenta `funcionario.centro` en delegado. Le respondimos: "¿por qué funcionario pasa a ser delegado y no verificador? El verificador es el que debe cumplir las funciones de delegado". La IA lo corrigió:
- `verificador.demo` es ahora el delegado de Centro.
- El rol delegado puede aprobar o rechazar las evidencias de su delegación.
- Nadie puede revisar una actividad que registró él mismo.

**Qué detectó la IA al probar:** Recorrió las pantallas con cada cuenta demo y encontró que el panel del delegado se caía porque una variable de la vista pisaba la del menú. Lo arregló y agregó una prueba para ese caso.

## Prompt 13 - Ajustes del equipo y revisión contra la Evaluación Sumativa 3

**Prompt literal:** "Lee el archivo PROMPT_CLAUDE_CODE_AJUSTES_Y_EVALUACION.md adjunto y sigue sus instrucciones desde "Eres mi compañero de desarrollo" hasta el final (lo que está antes de la línea de guiones son notas para mí, ignóralas). La evaluación es el PDF adjunto Eva Sumativa 3.pdf: úsalo como fuente en vez de docs/evaluacion/. Empieza por leer el proyecto y ejecutar las pruebas, y cuéntame qué encontraste antes de tocar el código." El archivo adjunto pedía 13 ajustes de interfaz y permisos (Parte 1), una revisión contra la pauta (Parte 2) y la preparación de la entrega (Parte 3), con reglas de trabajo: una rama propia, un commit por tarea, pruebas antes y después de cada cambio y migraciones que no pierden datos.

**Cómo ayudó la IA:**

- **Diagnóstico inicial.** Leyó el proyecto, ejecutó las 530 pruebas y listó los conflictos entre lo pedido y el código antes de cambiar nada. Preguntó una sola vez por cada decisión abierta, con su recomendación.
- **Parte 1 (13 ajustes).** «Tubo de trabajo» y «tarea» en toda la interfaz sin renombrar tablas; un único botón para crear tareas; «Modificar» y «Subir evidencia» en la página de cada registro; revisión reducida a aprobar o rechazar con motivo (migración 0017, que pasa a «rechazada» las filas antiguas en corrección); cuatro perfiles por jerarquía (migración 0018, reversible); ámbito del delegado limitado a su delegación; paneles separados para coordinador y delegado; pruebas nuevas de la recuperación de contraseña; textos internos fuera de las pantallas; diseño con bordes rectos y filtros en grilla.
- **Errores que encontró al revisar.** Cualquier usuario podía cambiar el estado de una tarea ajena; había botones Modificar y Eliminar que no hacían nada (`href="#"`); el buscador de la página de una delegación no filtraba; la portada mostraba cifras de todas las delegaciones a un delegado; Django mostraba plurales como «actividads». Corrigió cada uno con su prueba.
- **Parte 2 (pauta).** Comparó cada criterio de la pauta con el código y entregó una tabla de lo que existía, lo que faltaba y lo que haría, y esperó el visto bueno. Luego: eliminar actividades solo con el permiso `delete_actividad` (migración 0019); mantenedores que eliminan cuando el registro no tiene datos relacionados y, si los tiene, desactivan explicando cuáles (migración 0020, solo textos); `RevisionForm` para la revisión de evidencias; las cuatro transacciones documentadas en el README.

**Dónde la corrigió el equipo:**

- La IA había mantenido el nombre «Supervisor» para el perfil intermedio. El equipo aclaró que ese nombre era genérico de la pauta del ramo y fijó la jerarquía real: Administrador, Coordinador, Delegado y Funcionario. La IA rehízo los perfiles con esos cuatro niveles.
- La IA propuso agregar correos a las cuentas demo para probar la recuperación. El equipo prefirió no crear cuentas de Gmail todavía: las cuentas demo conservan sus credenciales y el correo real se escribe desde la interfaz el día de la revisión.
- Ante la pregunta de si el autor podía seguir eliminando sus actividades, el equipo eligió que eliminar sea solo de coordinación y administración, por tratarse de una operación crítica.

**Verificación:** Al cerrar cada tarea la IA ejecutó la suite completa (581 pruebas en verde al terminar la Parte 2) y `plan_pruebas`, revisó `makemigrations --check` y aplicó las migraciones en la base local solo después de explicar qué filas cambiaban. El equipo revisó las pantallas en el navegador.

**Lo que la IA no hizo:** No pidió ni leyó contraseñas, el archivo `.env` ni la llave `.pem`; no tocó la instancia EC2; no redactó el documento técnico (entregó la lista de su contenido).

# Requerimientos de octubre 2026, base de datos y exposición final

## Prompt 14 - Requerimientos de octubre, base de datos y exposición

**Prompt literal:** El equipo entregó el archivo `PROMPT_CLAUDE_CODE_REQUERIMIENTOS_OCTUBRE.md`, que empieza con «Eres mi compañero de desarrollo en el proyecto SGR (Sistema de Gestión de Resultados de la Municipalidad de La Serena)…» y pide cinco fases: preparar la rama y sacar los datos del cliente del repositorio (FASE 0), corregir errores verificados y arreglar las 26 pruebas que fallaban desde el PR #16 (FASE 1), completar los requerimientos del cliente (FASE 2), revisar la base de datos (FASE 3), la documentación que pidió el profesor y la que exige la rúbrica final (FASES 4 y 4b) y el cierre y despliegue (FASE 5). Las reglas de trabajo eran las del prompt 13: rama propia, un commit por tarea, pruebas antes y después, migraciones que no pierden datos, preguntar una vez ante una ambigüedad y nada de datos personales del cliente en GitHub. La sesión se retomó con «Termina SOLO la FASE 0 y la FASE 1, y detente» y luego «sigue con todo hasta el final».

**Cómo ayudó la IA:**

- **FASES 0 y 1.** Sacó del repositorio el Excel de organizaciones con domicilios (sigue en el historial), corrigió el conteo de días de ausencia, aplicó el cierre semanal solo al registrar, arregló las 26 pruebas y agregó pruebas para cada regla de octubre.
- **FASE 2.** Enlaces del menú a informar ajuste, atención social y comentar; botones «Aplicar» y «Rechazar» de los ajustes; recálculo del semáforo al decidir ajustes, registrar ausencias y cambiar tareas del tubo; ausencias desde el semáforo con el tipo «Emergencia»; casilla de gestión interna; importación de organizaciones por territorio y tipo (de 1.812 sin delegación a 24); generación de la matriz de 13 cargos y 79 ítems sin nombres de personas; parámetros y preguntas pendientes para el municipio.
- **FASE 3.** Migraciones 0027 y 0028 (una fila de permisos cada una, reversibles), migración completa sobre una base limpia, tabla de migraciones en el README y `seed_demo` con el trimestre actual.
- **FASES 4 y 4b.** Casos de uso al día y una prueba que compara sus actores con el sistema (184 de 184), requerimientos v2, backlog repriorizado, diagrama de clases, diagramas del informe que cambiaron, plan de mantención con `scripts/respaldo.sh` y GitHub Actions, normativas, resultados medidos, guía de la exposición y preguntas de la defensa.

**Errores que encontró la IA al revisar:** ningún comentario se guardaba (la vista asignaba la actividad después de validar); un funcionario sin delegación recibía los ajustes dirigidos a cualquier otra persona; la unidad de systemd de Gunicorn no se reinicia sola si falla; los dos repositorios son públicos y tienen el Excel con domicilios en su historial.

**Decisiones del equipo:** una felicitación o un reclamo puede dirigirse a cualquier funcionario con respaldo formal (no solo al delegado); una actividad suelta también puede marcarse como gestión interna; las organizaciones de ALFALFARES y sin territorio quedan sin delegación para asignarlas a mano; lo que no calza con ningún tipo de organización es «funcional», según la Ley 19.418.

**Verificación:** La IA ejecutó la suite completa al cerrar cada tarea (de 601 pruebas con 26 fallas a 676 pruebas en verde), `makemigrations --check`, la migración de una base limpia de la 0001 a la 0028 y la reversión de las migraciones nuevas, y probó `scripts/respaldo.sh` con un `mysqldump` simulado.

**Lo que la IA no hizo:** No pidió ni leyó contraseñas, el `.env` ni la llave `.pem`; no tocó la instancia EC2 (entregó los pasos); no cambió la visibilidad de los repositorios; no pudo regenerar la imagen `diapositiva_g06.png` porque no se permitió ejecutar Graphviz descargado (dejó la fuente `.dot` al día); no hizo la presentación (entregó su estructura).

## Prompt 15 - Verificación final de la Evaluación 3 y corrección de dos defectos

**Prompt literal:** Con la Guía de Evaluación 3 del Proyecto Integrado adjunta: «Verifica que todo lo que pide el documento funcione: https://github.com/cesar260207/proyecto-de-titulo-en-local». Después de leer el informe de verificación: «aplica los arreglos 1 y 4 en una rama».

**Cómo ayudó la IA:**

- Instaló el proyecto desde cero siguiendo solo el README, con MariaDB 10.11, y ejecutó la suite completa con cobertura (848 pruebas, 91 %).
- Probó la aplicación en marcha, por HTTP con los cuatro perfiles y en un navegador Chrome real a 1.366 y 390 px, contra cada punto del alcance funcional de la guía: contraseña temporal, recuperación, reglas del cliente, tope de 120 %, flujo de verificación, Tubo, ausencias y felicitaciones.
- Revisó la base de datos (claves foráneas, índices y restricciones), la configuración de seguridad, las dependencias con `pip-audit` y el historial de Git.
- En la rama `fix/evidencias-y-movil` corrigió DEF-09 (filtros que se salían de su tarjeta a 390 px) y DEF-10 (con `DEBUG=True`, `urls.py` publicaba `MEDIA_ROOT` y una evidencia se descargaba sin sesión desde `/media/`), y agregó la prueba `ArchivosNoPublicadosTests`.

**Errores que encontró la IA al revisar:** DEF-10, que la suite no detectaba porque corre con `DEBUG=False`; DEF-11 (la evidencia se valida solo por extensión); los responsables «Por asignar» en los 35 casos del protocolo; commits con la firma genérica «Tu Nombre».

**Verificación:** La prueba nueva falla con el código anterior y se aprueba con la corrección; la suite completa pasa con 849 pruebas; `/media/` responde 404 y, a 390 px, Actividades y Tubo ya no se desbordan.

**Lo que la IA no hizo:** No abrió el pull request (lo abre el equipo); no tocó la instancia EC2, el correo SMTP ni las credenciales; no completó los responsables del protocolo ni la autoría de los commits, que debe indicar el equipo.

# Evaluación Sumativa 4 (Programación Back End) — API RESTful con JWT y Swagger

## Prompt 16 - API RESTful, división del trabajo y revisión de seguridad

**Prompt literal:** Con la pauta «Evaluación Sumativa #4: Aplicación API RestFul» adjunta: «Ahora debo hacer esta evaluacion, ayudame, nosotros somos 4, cada uno de nosotros debe hacer una transaccion, que involucre dos crud y una transaccion, quiero nada hiper avanzado quiero algo acorde a LO QUE PIDE EL PDF, REVISA EL PDF. https://github.com/cesar260207/eva-backend-2»

**Cómo ayudó la IA:**

- Propuso la división en cuatro partes (dos mantenedores y una transacción de la Evaluación 3 por integrante) y la implementó en la carpeta `api/`, un archivo por integrante.
- Configuró Django REST Framework, SimpleJWT (con lista negra) y drf-spectacular con Swagger servido localmente.
- Revisó la API contra el OWASP API Security Top 10 y propuso las medidas de la sección 6 de `docs/API_REST.md`: tokens cortos con rotación, bloqueo por intentos, límites de solicitudes, serializers por perfil, alcance por delegación, errores sin trazas, auditoría y HTTPS como pendiente (después aplicado con Cloudflare y `sgr.moe.technology`).
- Escribió 50 pruebas (`api/tests.py`) y la guía `docs/API_REST.md` con el despliegue en EC2 y la demostración.

**Errores que encontró la IA al revisar:** al instalar DRF, su traducción al español cambiaba mensajes de toda la web («Este campo es obligatorio.» pasaba a «Este campo es requerido.»), lo detectó una prueba existente y se corrigió con `LOCALE_PATHS`; Swagger cargaba sus archivos desde un CDN externo y se cambió a `drf-spectacular-sidecar`.

**Verificación:** suite completa en verde (incluidas las 50 pruebas nuevas); el esquema OpenAPI se genera sin advertencias; se probó en un servidor local el flujo token, Authorize en Swagger y llamada protegida.

**Lo que la IA no hizo:** no desplegó en EC2 (los pasos están en la guía), no pidió ni leyó contraseñas, el `.env` ni la llave `.pem`, no hizo commits ni pull requests a nombre del equipo.
