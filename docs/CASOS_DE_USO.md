# Casos de uso del SGR

Los casos de uso siguen el modelo del profesor («Relación entre los artefactos»): cada épica se expresa como una gestión de alto nivel («Gestionar X») y cada gestión se descompone en casos de detalle (registrar, consultar, modificar, eliminar y operaciones propias), con sus casos incluidos (validar, buscar, registrar en auditoría) y sus extensiones (rechazar con motivo, período cerrado, entre otras).

- 19 gestiones de alto nivel, G01 a G19, cada una asociada a una épica (EP-01 a EP-08).
- 171 casos: 81 de detalle, 41 incluidos y 49 extensiones.
- CU-01 a CU-31 son los códigos del catálogo del software (`CATALOGO_CU` en `delegaciones_app/plan_pruebas.py`); CU-32 a CU-139 son los casos agregados en la versión 2.
- Los actores de cada caso coinciden con los permisos reales del sistema: la prueba `delegaciones_app/test_casos_de_uso.py` entra con un usuario de cada perfil y comprueba 184 combinaciones de perfil y pantalla.

## Diagramas

| Diagrama | Archivo |
| --- | --- |
| Alto nivel (16:9, para la presentación) | [alto_nivel_diapositiva.png](casos_uso/imagenes/alto_nivel_diapositiva.png) |
| Alto nivel (vertical, PlantUML) | [alto_nivel_vertical.png](casos_uso/imagenes/alto_nivel_vertical.png) |
| Detalle de cada gestión | [diapositiva_g01.png](casos_uso/imagenes/diapositiva_g01.png) a [diapositiva_g19.png](casos_uso/imagenes/diapositiva_g19.png) |
| Fuentes PlantUML | [plantuml/](casos_uso/plantuml/) |
| Fuentes Graphviz | [dot/](casos_uso/dot/) |

## Gestiones y cuadros

| Gestión | Nombre | Épica | Cuadros |
| --- | --- | --- | --- |
| G01 | Gestionar acceso al sistema | EP-08 | [G01.md](casos_uso/cuadros/G01.md) |
| G02 | Gestionar actividades | EP-01 | [G02.md](casos_uso/cuadros/G02.md) |
| G03 | Gestionar evidencias | EP-03 | [G03.md](casos_uso/cuadros/G03.md) |
| G04 | Validar actividades | EP-03 | [G04.md](casos_uso/cuadros/G04.md) |
| G05 | Gestionar tubo de trabajo | EP-04 | [G05.md](casos_uso/cuadros/G05.md) |
| G06 | Gestionar ajustes de puntaje | EP-02 | [G06.md](casos_uso/cuadros/G06.md) |
| G07 | Gestionar ausencias | EP-02 | [G07.md](casos_uso/cuadros/G07.md) |
| G08 | Gestionar atenciones sociales | EP-01 | [G08.md](casos_uso/cuadros/G08.md) |
| G09 | Gestionar organizaciones comunitarias | EP-01 | [G09.md](casos_uso/cuadros/G09.md) |
| G10 | Gestionar delegaciones | EP-08 | [G10.md](casos_uso/cuadros/G10.md) |
| G11 | Gestionar cargos | EP-08 | [G11.md](casos_uso/cuadros/G11.md) |
| G12 | Gestionar roles | EP-08 | [G12.md](casos_uso/cuadros/G12.md) |
| G13 | Gestionar funcionarios y usuarios | EP-08 | [G13.md](casos_uso/cuadros/G13.md) |
| G14 | Gestionar catálogo | EP-08 | [G14.md](casos_uso/cuadros/G14.md) |
| G15 | Gestionar períodos y parámetros | EP-08 | [G15.md](casos_uso/cuadros/G15.md) |
| G16 | Gestionar ítems medibles y metas | EP-02 | [G16.md](casos_uso/cuadros/G16.md) |
| G17 | Consultar resultados | EP-05 | [G17.md](casos_uso/cuadros/G17.md) |
| G18 | Generar informes | EP-06 | [G18.md](casos_uso/cuadros/G18.md) |
| G19 | Consultar auditoría y perfiles | EP-08 | [G19.md](casos_uso/cuadros/G19.md) |

Los casos que se repiten en varias gestiones (registrar en auditoría, buscar y filtrar, informar error de validación, entre otros) se describen una sola vez en [comunes.md](casos_uso/cuadros/comunes.md).

## Trazabilidad y códigos

- [trazabilidad.md](casos_uso/cuadros/trazabilidad.md): cada caso de detalle con su gestión, actores, pantalla (URL) y pruebas.
- [indice_codigos.md](casos_uso/cuadros/indice_codigos.md): los 171 códigos, con su tipo y gestión.
- [pendientes_software.md](casos_uso/cuadros/pendientes_software.md): diferencias entre los casos y el software, y su estado.
- [plan_de_pruebas_corrida.md](casos_uso/cuadros/plan_de_pruebas_corrida.md): corrida del plan de pruebas de la que salen los conteos de los cuadros.

## Cambios de diciembre 2026 (presentación ante la comisión)

Estos cambios ajustan casos existentes sin cambiar sus códigos:

- **CU-01 Registrar actividad (G02):** al registrar su propia actividad, cualquier perfil, también el Profesional, marca «Ingresar al Tubo» con su plazo. La tarea queda a su cargo y con el ítem tipo «tubo» del período (`tubo.item_tubo_para`). Al aprobarla, como ya está vinculada, la casilla no aparece.
- **CU-07 Aprobar actividad (G04):** Administrador, Coordinador y Delegado siguen ingresando la actividad al Tubo al aprobarla o después, desde su ficha (`permisos.puede_ingresar_al_revisar`). El mensaje de la aprobación dice qué sumó («Suma 1 a la meta ... (ahora 5 de 20)») o por qué no suma («Aprobada, pero no suma a ninguna meta porque ...»), y la ficha de la actividad muestra el mismo texto.
- **CU-13.2 Reflejar cierre de compromiso (G05):** confirmar «Realizada» sigue reservado a Delegado, Coordinador y Administrador (`permisos.PERFILES_CONFIRMAN_TAREAS`, separado de quién ingresa al Tubo). Como la tarea tiene su ítem «tubo», confirmarla sube el cumplimiento del ítem y el de la delegación.
- **CU-17 Ver semáforo (G17):** si el período que se muestra no es el de la última actividad aprobada, la pantalla lo dice: «Estás viendo el período X; tu actividad ... pertenece al período Y».
- **Comando `asignar_item_tubo`:** asigna el ítem «tubo» a las tareas antiguas sin ítem de períodos abiertos y recalcula los indicadores. Es idempotente.
- **CU-06 Consultar ficha personal (G17):** el panel del Profesional muestra «Mis metas de este período» con su avance, cuánto falta, los días restantes, el ritmo necesario y la proyección RN-PRY (propuesta, por validar), más dos tortas y la tendencia semanal. «Mi ficha» agrega «Análisis de tu avance» y los mensajes leídos.
- **CU-31 Consultar alertas (G17):** el Profesional recibe alertas sobre sí mismo: «Hoy aún no registras actividades», «No alcanzarías tu meta de ...» y «Hoy llevas X de Y ingresos permitidos». Las del Delegado sobre su equipo no cambian.
- **Mensaje del Delegado (G17, desde el semáforo):** el Delegado (a su delegación), el Coordinador y el Administrador envían un mensaje; el funcionario lo ve arriba de su panel y lo marca como leído. Actores: Delegado, Coordinador, Administrador (envían) y Profesional (recibe). Extensión: otra delegación o perfil Profesional, 403 y auditoría.

## Cómo se mantienen

Los cuadros, las fuentes y los diagramas se generan desde `casos_uso/fuente/datos_v2.py`. El procedimiento está en [casos_uso/LEEME.md](casos_uso/LEEME.md). Un código existente no se cambia: la presentación y el informe los citan.
