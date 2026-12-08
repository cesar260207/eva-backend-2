# Pruebas de carga y rendimiento (diciembre 2026)

Segundo tipo de prueba del plan, junto a las pruebas funcionales: cómo se comporta el SGR con un volumen realista
de datos y con varias personas usándolo a la vez. Todas las cifras de este documento son mediciones reales,
hechas el 08-12-2026 en el equipo descrito en la sección 1. Los CSV originales están en
[resultados/carga/](resultados/carga/).

## 1. Entorno de la medición

| Concepto | Valor |
| --- | --- |
| Equipo | Notebook de desarrollo, Intel Core i7-13650HX (20 hilos), 24 GB de RAM, Windows 11 |
| Servidor | `manage.py runserver` de Django 5.2 (un proceso, con hilos), `DEBUG=False` |
| Base de datos | SQLite en un archivo temporal (`SQLITE_PATH`), fuera del repositorio |
| Herramienta | Locust 2.48 en el mismo equipo (`pruebas_carga/locustfile.py`), Python 3.13 |
| Datos | `seed_demo` y luego `cargar_volumen` con sus valores por defecto (10 Profesionales por delegación, 60 actividades por funcionario) |

**Límite importante:** no es el servidor de producción (Nginx, Gunicorn con varios procesos y MySQL en EC2).
`runserver` atiende con un solo proceso de Python, y SQLite bloquea la base completa en cada escritura. Las cifras
sirven para comparar páginas, encontrar cuellos de botella y ver la tendencia al subir usuarios, no como el tiempo
que verá el municipio. Por la regla del proyecto, la prueba **no se ejecutó contra EC2**.

## 2. Volumen de datos cargado (B1)

`python manage.py cargar_volumen` en el trimestre abierto «Trimestre octubre-diciembre 2026»:

| Dato | Cantidad |
| --- | --- |
| Funcionarios de carga (1 Coordinación, 6 Delegados, 60 Profesionales) | 67 |
| Metas (actividades y Tubo) | 120 |
| Actividades, cada una con su evidencia PDF | 3.221 |
| Revisiones (aprobadas, rechazadas o con antecedentes pedidos) | 2.628 |
| Tareas del Tubo, con su ítem tipo «tubo» | 302 |
| Indicadores recalculados | 129 |
| Tiempo de la carga | 44 s |

Cada actividad pasó por `full_clean`, con el tope diario y el cierre semanal evaluados como si se hubiera
registrado el día de su fecha. Los ritmos son distintos por delegación y los objetivos por funcionario, así que unos
alcanzan su meta y otros no (proyección RN-PRY: en la muestra revisada, 7 metas alcanzables y 11 no).

## 3. Consultas por página: N+1 encontrados y corregidos (B2)

`delegaciones_app/test_carga.py` cuenta las consultas de cada página con un volumen y después con el triple de
funcionarios y el doble de actividades. Si la cantidad sube, la página hace una consulta por fila (N+1). La prueba
falló al principio en 6 de 7 páginas. Estas son las consultas de cada página medidas con el volumen de la sección 2:

| Página | Antes | Después | Causa y corrección |
| --- | --- | --- | --- |
| Panel del Profesional | 429 | 170 | Ausencias leídas una vez por funcionario al calcular lo esperado del equipo: ahora con `prefetch_related('ausencias')` |
| Mi ficha | 42 | 42 | Sin N+1 |
| Panel del Delegado | 413 | 154 | Igual que el panel del Profesional |
| Semáforo del Delegado | 343 | 77 | `resultados_por_persona` armaba la ficha completa de cada persona: ahora lee los indicadores del equipo de una vez |
| Dashboard del Coordinador | 172 | 54 | Ausencias (igual que arriba) |
| Semáforo del Coordinador | 737 | 65 | Lo del semáforo, más la regla de «Enviar mensaje», que se evaluaba por fila: ahora `regla_de_mensajes` se calcula una vez |
| Tablero del Coordinador | 699 | 86 | Lo del semáforo, más la carga de trabajo, que buscaba el nombre de cada responsable aparte |

Después de los cambios, la cantidad de consultas ya no depende del volumen (la prueba CP-CAR-006 lo verifica).
Las fórmulas no cambiaron: el total por persona usa la misma función que la ficha (`_totales_de`, RN-005 y
RN-008), y la ausencia se cuenta igual, solo que leída de una vez.

Sigue habiendo consultas que se repiten una vez por petición o por delegación (son 6): perfil y roles del usuario,
que se revisan varias veces en la misma página. No crecen con los datos; se dejan como mejora posible.

## 4. Usuarios simultáneos con Locust (B3)

Tres corridas de 2 minutos con 10, 25 y 50 usuarios virtuales (5 nuevos por segundo). En cada corrida hay 6
Profesionales, 3 Delegados y 1 Coordinación de cada 10 usuarios, con 1 a 3 segundos entre una página y otra.

### Resumen

| Usuarios | Peticiones | Por segundo | Fallas | Mediana (ms) | Promedio (ms) | p95 (ms) | Máximo (ms) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10 | 564 | 4,7 | 0 | 120 | 154 | 350 | 1.404 |
| 25 | 1.232 | 10,3 | 0 | 300 | 490 | 1.500 | 3.832 |
| 50 | 1.141 | 9,6 | 0 | 2.200 | 3.096 | 7.200 | 9.264 |

### p95 por página frente al RNF-002

El RNF-002 pide 2 s como máximo en registro y consulta, y 5 s en tableros consolidados (paneles, semáforo,
dashboard y tablero). Se compara el percentil 95: 19 de cada 20 respuestas son más rápidas que ese valor.

| Página | Límite RNF-002 | p95 con 10 | p95 con 25 | p95 con 50 |
| --- | --- | --- | --- | --- |
| Profesional: panel | 5.000 | 400 | 1.500 | **7.700** |
| Profesional: Mi ficha | 5.000 | 130 | 380 | 2.300 |
| Profesional: actividades | 2.000 | 230 | 1.700 | **5.300** |
| Profesional: formulario de actividad | 2.000 | 180 | 350 | 1.600 |
| Delegado: panel | 5.000 | 350 | 1.500 | **6.900** |
| Delegado: semáforo | 5.000 | 170 | 680 | 3.500 |
| Delegado: actividades | 2.000 | 290 | 1.700 | **5.800** |
| Delegado: Tubo | 2.000 | 130 | 560 | **3.100** |
| Coordinación: dashboard | 5.000 | 130 | 500 | 3.000 |
| Coordinación: semáforo | 5.000 | 240 | 700 | 3.600 |
| Coordinación: tablero | 5.000 | 245 | 1.100 | **8.500** |
| Ingreso (enviar usuario y clave) | 2.000 | 1.400 | **3.700** | **8.900** |

En negrita, lo que supera el límite.

### Interpretación

- **Sin errores:** 2.937 peticiones en las tres corridas y ninguna falla (ni errores 500 ni sesiones perdidas).
- **Hasta 25 usuarios simultáneos** todas las páginas cumplen el RNF-002 salvo el ingreso (ver «Por qué el ingreso
  es lento»).
- **El límite de este entorno está entre 25 y 50 usuarios:** con 50 se atienden menos peticiones por segundo que
  con 25 (9,6 frente a 10,3) y los tiempos se multiplican. Es la saturación del único proceso de `runserver`: las
  peticiones esperan turno. En EC2, Gunicorn atiende con varios procesos y MySQL permite lecturas en paralelo.
- **Las páginas más pesadas** son los paneles (cálculo de metas, alertas y gráficos) y el listado de actividades.
  El listado no tenía paginación: con este volumen, la página del Delegado pesaba 575 KB y crecía con cada
  actividad (DEF-16 en [DEFECTOS.md](DEFECTOS.md), ya corregido; ver la medición siguiente).

### Por qué el ingreso es lento: PBKDF2, un costo deliberado

El tiempo del ingreso con 25 usuarios (p95 3.700 ms) no es un defecto, y no se cambia.

- **El costo es intencional.** Django 5.2 guarda las contraseñas con PBKDF2-SHA256 y **1.000.000 de iteraciones**,
  el valor por defecto de esta versión (`PBKDF2PasswordHasher.iterations`).
- **Cada ingreso repite ese cálculo para comprobar la clave.** En el equipo de la medición, un cálculo tarda unos
  0,36 s (5 mediciones con Django 5.2.20: de 0,354 a 0,366 s).
- **Así se protegen las claves.** Si alguien robara la base, cada intento de adivinar una clave le costaría lo
  mismo. Probar millones de claves se vuelve impracticable.
- **Con varios ingresos a la vez, el tiempo se acumula.** El único proceso de `runserver` atiende los cálculos uno
  detrás de otro. Con 25 usuarios que entran casi juntos (5 nuevos por segundo), los últimos esperan varios
  cálculos: de ahí los 3,7 s.
- **En el uso real el efecto es menor.** Cada persona ingresa una vez por sesión, no en cada página, y Gunicorn
  reparte los ingresos entre varios procesos.
- **Las pruebas automáticas no pagan este costo.** Usan un hasher rápido (`settings.EJECUTANDO_PRUEBAS`), pero
  producción sigue con PBKDF2.

Bajar las iteraciones o cambiar el algoritmo dejaría las contraseñas menos protegidas, a cambio de unos segundos en
una acción que se hace una vez por sesión.

### Después de corregir DEF-16 (listado paginado)

El listado de actividades ahora muestra 50 por página (Paginator de Django). Los enlaces «Anterior» y «Siguiente»
conservan los filtros. Se repitió la corrida de 50 usuarios con los mismos datos y parámetros
(`docs/resultados/carga/usuarios_50_paginado_*.csv`):

| Página | p95 antes (ms) | p95 después (ms) | Tamaño antes | Tamaño después |
| --- | --- | --- | --- | --- |
| Delegado: actividades | 5.800 | **1.300** | 575 KB | 62 KB |
| Profesional: actividades | 5.300 | **1.200** | 583 KB | 63 KB |
| Todas las páginas (agregado) | 7.200 | 5.500 | 141 KB promedio | 43 KB promedio |

- **Resultado:** 1.362 peticiones, 0 fallas, 11,5 peticiones por segundo (antes 9,6). Con 50 usuarios el listado
  ya cumple el límite de 2 s del RNF-002.
- **Siguen sobre el límite** los paneles del Profesional y del Delegado (p95 6.000 y 5.300 ms) y el ingreso
  (7.600 ms). Eso se debe a la saturación del único proceso, no al tamaño de la página.
- **Pruebas de la corrección:** CP-CAR-008 a CP-CAR-010 en `test_carga.py`.

### Recomendaciones

1. Antes de abrir el sistema a todas las delegaciones, repetir esta prueba en un servidor de pruebas igual a EC2
   (Gunicorn y MySQL), con un máximo de 10 usuarios como exige la regla del proyecto, y comparar.
2. Si los paneles siguen lentos con muchos usuarios en EC2, guardar en caché por unos minutos el cálculo de metas y
   alertas de cada delegación.
3. Mantener `test_carga.py` en la suite: detecta un N+1 nuevo apenas alguien agregue una consulta por fila, y que el
   listado vuelva a crecer con los datos.

## 5. Cómo repetir la medición

Paso a paso en [pruebas_carga/README.md](../pruebas_carga/README.md). En resumen:

```bash
python manage.py cargar_volumen           # en una base aparte (SQLITE_PATH) con DEBUG=True
python manage.py test delegaciones_app.test_carga
locust -f pruebas_carga/locustfile.py --headless -u 10 -r 5 -t 2m --host http://127.0.0.1:8765 --csv docs/resultados/carga/usuarios_10
python manage.py cargar_volumen --borrar
```

Pruebas automáticas de esta parte: CP-CAR-001 a CP-CAR-010 en `delegaciones_app/test_carga.py`.
