# Resumen de las pruebas Selenium

Generado por `scripts/ejecutar_selenium.py` el 08-12-2026 16:02. Solo resultados reales de esta ejecución.

| Navegador | Versión | Casos | Aprobados | Fallidos | Duración de la suite | Estado |
| --- | --- | --- | --- | --- | --- | --- |
| chrome | chrome 158.0.8127.108 | 9 | 9 | 0 | 14,2 s | OK |
| firefox | firefox 162.0 | 9 | 9 | 0 | 20,2 s | OK |

## Chrome

| Caso | Descripción | Resultado | Capturas |
| --- | --- | --- | --- |
| CP-SEL-001 | HU-26 Login con usuario y contraseña válidos (RF-002, RNF-004). Con usuario y clave válidos entra a su panel. | Aprobado | [CP-SEL-001_panel](chrome/CP-SEL-001_panel.png) |
| CP-SEL-002 | HU-26 Login con contraseña incorrecta (RF-002, RNF-004). Con una clave errónea no entra y ve el mensaje de error. | Aprobado | [CP-SEL-002_error](chrome/CP-SEL-002_error.png) |
| CP-SEL-003 | CU-26.1 Denegar acceso por perfil (RF-002, RNF-005). Sin opciones de administración; por URL se le niega. | Aprobado | [CP-SEL-003_1_solo_consulta](chrome/CP-SEL-003_1_solo_consulta.png), [CP-SEL-003_2_acceso_denegado](chrome/CP-SEL-003_2_acceso_denegado.png) |
| CP-SEL-004 | CU-01 Registrar actividad con evidencia e ingresarla al Tubo (RF-009, RF-012, RF-059). El Profesional marca «Ingresar al Tubo». | Aprobado | [CP-SEL-004_1_formulario](chrome/CP-SEL-004_1_formulario.png), [CP-SEL-004_2_detalle](chrome/CP-SEL-004_2_detalle.png) |
| CP-SEL-005 | CU-11 Validación de actividades (RN-003, RN-009). Al aprobar sube el porcentaje de la delegación en pantalla. | Aprobado | [CP-SEL-005_1_antes](chrome/CP-SEL-005_1_antes.png), [CP-SEL-005_2_mensaje](chrome/CP-SEL-005_2_mensaje.png), [CP-SEL-005_3_despues](chrome/CP-SEL-005_3_despues.png) |
| CP-SEL-006 | CU-13.2 Reflejar cierre de compromiso (RF-050, RF-059). Confirmar «Realizada» sube el ítem del Tubo. | Aprobado | [CP-SEL-006_1_tarea](chrome/CP-SEL-006_1_tarea.png), [CP-SEL-006_2_panel](chrome/CP-SEL-006_2_panel.png) |
| CP-SEL-007 | CU-06 Consultar ficha personal (PARTE A, RF-008). Metas, días restantes, torta y «Te faltan…». | Aprobado | [CP-SEL-007_panel](chrome/CP-SEL-007_panel.png) |
| CP-SEL-008 | CU-06 Consultar ficha personal (A9). El Delegado envía un mensaje desde el semáforo; el Profesional lo ve y lo marca leído. | Aprobado | [CP-SEL-008_1_enviado](chrome/CP-SEL-008_1_enviado.png), [CP-SEL-008_2_recibido](chrome/CP-SEL-008_2_recibido.png), [CP-SEL-008_3_leido](chrome/CP-SEL-008_3_leido.png) |
| CP-SEL-009 | CU-47 Rechazar por tope diario (RN-015, A7). Con el tope alcanzado aparece el aviso y el ingreso se rechaza. | Aprobado | [CP-SEL-009_rechazo](chrome/CP-SEL-009_rechazo.png) |

## Firefox

| Caso | Descripción | Resultado | Capturas |
| --- | --- | --- | --- |
| CP-SEL-001 | HU-26 Login con usuario y contraseña válidos (RF-002, RNF-004). Con usuario y clave válidos entra a su panel. | Aprobado | [CP-SEL-001_panel](firefox/CP-SEL-001_panel.png) |
| CP-SEL-002 | HU-26 Login con contraseña incorrecta (RF-002, RNF-004). Con una clave errónea no entra y ve el mensaje de error. | Aprobado | [CP-SEL-002_error](firefox/CP-SEL-002_error.png) |
| CP-SEL-003 | CU-26.1 Denegar acceso por perfil (RF-002, RNF-005). Sin opciones de administración; por URL se le niega. | Aprobado | [CP-SEL-003_1_solo_consulta](firefox/CP-SEL-003_1_solo_consulta.png), [CP-SEL-003_2_acceso_denegado](firefox/CP-SEL-003_2_acceso_denegado.png) |
| CP-SEL-004 | CU-01 Registrar actividad con evidencia e ingresarla al Tubo (RF-009, RF-012, RF-059). El Profesional marca «Ingresar al Tubo». | Aprobado | [CP-SEL-004_1_formulario](firefox/CP-SEL-004_1_formulario.png), [CP-SEL-004_2_detalle](firefox/CP-SEL-004_2_detalle.png) |
| CP-SEL-005 | CU-11 Validación de actividades (RN-003, RN-009). Al aprobar sube el porcentaje de la delegación en pantalla. | Aprobado | [CP-SEL-005_1_antes](firefox/CP-SEL-005_1_antes.png), [CP-SEL-005_2_mensaje](firefox/CP-SEL-005_2_mensaje.png), [CP-SEL-005_3_despues](firefox/CP-SEL-005_3_despues.png) |
| CP-SEL-006 | CU-13.2 Reflejar cierre de compromiso (RF-050, RF-059). Confirmar «Realizada» sube el ítem del Tubo. | Aprobado | [CP-SEL-006_1_tarea](firefox/CP-SEL-006_1_tarea.png), [CP-SEL-006_2_panel](firefox/CP-SEL-006_2_panel.png) |
| CP-SEL-007 | CU-06 Consultar ficha personal (PARTE A, RF-008). Metas, días restantes, torta y «Te faltan…». | Aprobado | [CP-SEL-007_panel](firefox/CP-SEL-007_panel.png) |
| CP-SEL-008 | CU-06 Consultar ficha personal (A9). El Delegado envía un mensaje desde el semáforo; el Profesional lo ve y lo marca leído. | Aprobado | [CP-SEL-008_1_enviado](firefox/CP-SEL-008_1_enviado.png), [CP-SEL-008_2_recibido](firefox/CP-SEL-008_2_recibido.png), [CP-SEL-008_3_leido](firefox/CP-SEL-008_3_leido.png) |
| CP-SEL-009 | CU-47 Rechazar por tope diario (RN-015, A7). Con el tope alcanzado aparece el aviso y el ingreso se rechaza. | Aprobado | [CP-SEL-009_rechazo](firefox/CP-SEL-009_rechazo.png) |
