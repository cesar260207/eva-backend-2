# Pruebas funcionales y de regresión con Selenium (Evaluación 4)

Las pruebas de extremo a extremo recorren los flujos críticos del SGR en un navegador real, como lo haría una persona:
escriben en los formularios, pulsan los botones y leen lo que muestra la pantalla. Detectan si un cambio rompe algo
que ya funcionaba, por ejemplo el porcentaje que no subía al confirmar una tarea del Tubo (DEF-14).

- Código: `delegaciones_app/test_selenium.py` (casos) y `delegaciones_app/paginas_selenium.py` (Page Objects).
- Usan `StaticLiveServerTestCase`: Django levanta un servidor de pruebas con su propia base temporal. **Nunca tocan
  la base real.**
- Esperas explícitas con `WebDriverWait`; ninguna usa `time.sleep`.
- Marcadas con `@tag('selenium')`. Si el navegador no está disponible, la clase se salta con un mensaje claro y
  `manage.py test` sigue pasando (por ejemplo en EC2 o en GitHub).

## Instalación

```bash
pip install -r requirements-dev.txt      # incluye selenium 4 (Selenium Manager) y locust
```

Selenium Manager busca el navegador y su driver. Si falta el driver, lo descarga y lo guarda en `~/.cache/selenium`.
También puede descargar Firefox cuando no está instalado: así ocurrió en la ejecución registrada abajo.

## Ejecución

```bash
export SECRET_KEY=clave-solo-para-pruebas DB_ENGINE=sqlite DEBUG=False ALLOWED_HOSTS=localhost
python manage.py test --tag selenium                         # Chrome sin interfaz (--headless=new)
SGR_NAVEGADOR=firefox python manage.py test --tag selenium   # Firefox sin interfaz
python scripts/ejecutar_selenium.py                          # ambos navegadores y resumen.md
```

`scripts/ejecutar_selenium.py` ejecuta la suite en cada navegador y escribe
[resultados/selenium/resumen.md](resultados/selenium/resumen.md) con los casos ejecutados, aprobados y fallidos, la
duración, la versión del navegador y el enlace a las capturas. Si un navegador no se puede abrir, lo anota como «no
ejecutado». Cada caso guarda capturas en `docs/resultados/selenium/<navegador>/` con el código del caso.

## Page Objects

| Clase | Página |
| --- | --- |
| `PaginaIngreso` | `/login/`: ingresar, leer el error y cerrar la sesión |
| `PaginaPanel` | `/gestion/panel/`: porcentaje de la delegación, metas, días restantes, torta y mensajes del Delegado |
| `PaginaActividadNueva` | `/actividad/nueva/`: completar, marcar «Ingresar al Tubo», aviso del tope y errores |
| `PaginaEvidencia` | `/actividad/<código>/evidencia/`: subir el archivo |
| `PaginaRevision` | `/actividad/<código>/`: aprobar y leer el aporte a las metas |
| `PaginaTubo` | `/agenda/<id>/`: confirmar la tarea como Realizada |
| `PaginaSemaforo` | `/gestion/semaforo/`: enviar un mensaje a un funcionario |

## Casos

Escenario de cada caso: período abierto del mes en curso. Ítem «Atención territorial» (70 %) e ítem «Soluciones de
ingresos al tubo» (30 %, tipo tubo). Un Profesional con metas de 20 atenciones y 5 tareas, y su Delegado, ambos en la
delegación Centro.

| Código | Caso de uso o requisito | Pasos | Resultado esperado | Resultado obtenido (Chrome y Firefox, 08-12-2026) |
| --- | --- | --- | --- | --- |
| CP-SEL-001 | HU-26 Login (RF-002, RNF-004) | Ingresar con la clave correcta y abrir el panel | Entra a su panel con «Mis metas de este período» | Aprobado |
| CP-SEL-002 | HU-26 Login (RF-002, RNF-004) | Ingresar con una clave errónea | Sigue en /login/ y ve «… nombre de usuario y clave correctos …» | Aprobado |
| CP-SEL-003 | CU-26.1 Denegar acceso por perfil (RF-002, RNF-005) | Abrir /administracion/ como Profesional y luego /administracion/auditoria/ por URL | Solo ve los catálogos que consulta; la auditoría se le niega | Aprobado: recibe la página de acceso denegado (403) y el intento queda en la auditoría (DEF-17 corregido) |
| CP-SEL-004 | CU-01 y CU-09, PARTE 0.1 (RF-009, RF-012, RF-059) | Registrar una actividad marcando «Ingresar al Tubo» y subir el PDF | Actividad con evidencia y tarea del Tubo a su cargo, con el ítem «tubo» | Aprobado |
| CP-SEL-005 | CU-11, PARTE 0.2 (RN-003, RN-009) | Leer el porcentaje del panel del Delegado, aprobar la actividad y volver | Mensaje «… aprobada. Suma 1 a la meta …» y el porcentaje sube | Aprobado |
| CP-SEL-006 | CU-13.2 (RF-050, RF-059) | Confirmar como Realizada una tarea En proceso | Sube el ítem del Tubo y el porcentaje de la delegación | Aprobado |
| CP-SEL-007 | CU-06, PARTE A (RF-008) | Abrir el panel del Profesional | Metas con «Te faltan 20 …», días restantes y torta | Aprobado (la captura mostró DEF-18, corregido) |
| CP-SEL-008 | CU-06, A9 | El Delegado envía un mensaje desde el semáforo; el Profesional lo ve y lo marca leído | El mensaje aparece arriba del panel y desaparece al leerlo | Aprobado |
| CP-SEL-009 | CU-47 (RN-015, A7) | Con 7 ingresos hoy, abrir el formulario y guardar un octavo | Aviso «Alcanzaste el máximo de 7 …» y rechazo «El máximo de ingresos para el día es 7» | Aprobado |

Resultado por navegador: [resultados/selenium/resumen.md](resultados/selenium/resumen.md). En la ejecución del
08-12-2026, Chrome 158 y Firefox 162 aprobaron 9 de 9 casos. Firefox no estaba instalado en el equipo: Selenium
Manager lo descargó (161 en la primera ejecución; en la última ya era 162).

La suite también corre dentro de la suite completa (`manage.py test` y `protocolo_pruebas`). Ahí fallaba en
`setUpClass` con `IntegrityError` en `django_content_type` y los 9 casos quedaban «no ejecutados» (DEF-19, ver
[DEFECTOS.md](DEFECTOS.md)). La causa era la restauración de la base (`serialized_rollback`) después de las pruebas
de migraciones de `test_integracion`. Ya está corregido.

## Defectos encontrados

| Defecto | Severidad | Detectado por | Estado |
| --- | --- | --- | --- |
| DEF-17: al entrar por URL a una página no permitida se redirige con aviso en vez de responder 403 | menor | CP-SEL-003 | Corregido y verificado (13-12-2026) |
| DEF-18: la alerta «Avance bajo el umbral» usaba punto decimal | menor | Captura de CP-SEL-007 | Corregido y verificado (CP-PAN-026) |
| DEF-19: en la suite completa la clase Selenium fallaba en setUpClass y los 9 casos quedaban sin ejecutar | mayor | protocolo_pruebas en serie | Corregido y verificado |

En la primera ejecución fallaron 2 casos por errores del propio caso de prueba, no del sistema. CP-SEL-002 buscaba
la palabra «contraseña», pero el mensaje dice «clave». CP-SEL-003 suponía que el Profesional no ve el menú de
Administración, pero tiene permiso para consultar algunos catálogos. Los dos se ajustaron al comportamiento definido.

Registro completo: [DEFECTOS.md](DEFECTOS.md) y la sección 5 de [PROTOCOLO_PRUEBAS.md](PROTOCOLO_PRUEBAS.md).
