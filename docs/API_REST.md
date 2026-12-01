# API RESTful del SGR (Evaluación Sumativa 4, Programación Back End)

La API expone por HTTP y en JSON los mantenedores y las transacciones de la Evaluación 3, protegidos con JWT y
documentados con Swagger. La aplicación web no cambia: la API es una puerta más al mismo sistema y usa los mismos
modelos, reglas, permisos por perfil y auditoría.

- Código: carpeta `api/` (un archivo por integrante) y la configuración al final de `gestion_laserena/settings.py`.
- Pruebas: `python manage.py test api` (50 pruebas).
- Swagger: `http://<IP>/api/docs/` · Esquema OpenAPI: `http://<IP>/api/schema/` · ReDoc: `http://<IP>/api/redoc/`.

## 1. División del trabajo

Cada integrante tiene dos mantenedores (GET, POST, PUT y DELETE) y una transacción que usa esos dos mantenedores.
Las cuatro transacciones vienen de la Evaluación 3.

| Integrante | Mantenedor 1 | Mantenedor 2 | Transacción | Archivo |
| --- | --- | --- | --- | --- |
| 1 | Catálogo `/api/v1/catalogo/` | Ítems medibles `/api/v1/items/` | Registro de actividades `/api/v1/actividades/` | `api/actividades.py` |
| 2 | Vecinos `/api/v1/vecinos/` | Organizaciones `/api/v1/organizaciones/` | Tareas del tubo de trabajo `/api/v1/tareas/` | `api/tubo.py` |
| 3 | Delegaciones `/api/v1/delegaciones/` | Territorios `/api/v1/territorios/` | Hitos con responsables `/api/v1/hitos/` | `api/territorio.py` |
| 4 | Funcionarios `/api/v1/funcionarios/` | Períodos `/api/v1/periodos/` | Ausencias `/api/v1/ausencias/` | `api/personas.py` |

Por qué cada transacción es una transacción del negocio (todo o nada, dentro de `transaction.atomic()`):

1. **Registro de actividades:** guarda la actividad, genera su código verificador EVD, evalúa si suma puntaje y la
   audita. Usa el **catálogo** (qué tipo de atención fue) y el **ítem medible** (a qué meta suma).
2. **Tareas del tubo:** guarda la tarea con su folio AGR, la primera línea del historial, recalcula el avance de la
   delegación y la audita. Cada cambio de estado agrega otra línea al historial. Usa el **vecino** y la **organización**
   que hicieron la solicitud.
3. **Hitos con responsables:** guarda el hito, su responsable principal y sus responsables de apoyo. Si un
   responsable es de otra delegación, no se guarda nada. Usa la **delegación** y el **territorio** del hito.
4. **Ausencias:** guarda la ausencia, recalcula lo esperado al día en todas las metas del funcionario en el período y
   la audita. Usa el **funcionario** y el **período**.

El código común (permisos, serializer por perfil, auditoría, errores JSON y JWT) está en `api/base.py`,
`api/excepciones.py` y `api/autenticacion.py`. Lo explica quien el grupo elija, y cada integrante debe saber
cómo lo usa su parte.

## 2. Cómo cumple cada punto de la pauta

| Criterio de la pauta | Dónde se ve |
| --- | --- |
| Configura Django REST Framework | `settings.py`: `INSTALLED_APPS` y `REST_FRAMEWORK` (autenticación, permisos, JSON, paginación, búsqueda, límites) |
| Endpoints RESTful de mantenedores y transacciones | `api/urls.py` (router con 12 recursos) y los cuatro archivos de integrante |
| Autenticación JWT | `SIMPLE_JWT` en `settings.py`; `api/autenticacion.py`; `/api/token/`, `/api/token/refresh/`, `/api/token/verify/`, `/api/token/logout/` |
| Respuestas JSON válidas | Solo `JSONRenderer` y `JSONParser`; errores en `api/excepciones.py` |
| Control de acceso por roles | `PermisosDelPerfil` (permisos de Django de cada perfil) y alcance por delegación (`api/base.py`) |
| Protección de información sensible | Serializers `...Publico` en cada archivo de integrante (tabla de la sección 5) |
| Swagger/OpenAPI | `drf-spectacular`, `/api/docs/`, ejemplos JSON con `OpenApiExample`, botón Authorize |
| Recomendaciones de seguridad de IA | Sección 6 de este documento y `evidencias_ia.md` (prompt 16) |
| Despliegue en AWS EC2 | Sección 7 |
| Documentación y demostración | Este documento, Swagger y la guía de la sección 8 |

## 3. Probar la API

### Desde Swagger

1. Abrir `http://<IP>/api/docs/`.
2. Ir a `POST /api/token/`, botón **Try it out**, escribir usuario y contraseña y **Execute**. La respuesta trae
   `access` y `refresh`.
3. Copiar el valor de `access` (sin comillas), botón **Authorize** (arriba a la derecha), pegarlo y **Authorize**.
4. Los candados quedan cerrados: ya se puede ejecutar cualquier endpoint protegido.
5. El access dura 15 minutos. Para renovarlo: `POST /api/token/refresh/` con el `refresh`.

### Desde la terminal (curl)

```bash
curl -X POST http://<IP>/api/token/ -H "Content-Type: application/json" -d '{"username": "<usuario>", "password": "<clave>"}'
```

```bash
curl http://<IP>/api/v1/actividades/ -H "Authorization: Bearer <access>"
```

### Parámetros de los listados

- `?buscar=texto` busca en los campos de texto principales de cada recurso.
- `?orden=campo` o `?orden=-campo` ordena (por ejemplo, `?orden=-fecha`).
- `?page=2` pide la página siguiente (20 registros por página).

## 4. Formato de las respuestas

Listado (`GET /api/v1/vecinos/`):

```json
{"count": 2, "next": null, "previous": null, "results": [{"id": 1, "nombres": "Ana", "apellidos": "Rojas", "territorio": 1, "territorio_nombre": "Villa Centro", "activo": true, "fecha_registro": "2026-11-30T10:00:00-03:00"}]}
```

Creación (`POST`, 201) y modificación (`PUT` o `PATCH`, 200):

```json
{"detalle": "Se creó el registro de actividad.", "datos": {"id": 7, "codigo_verificador": "EVD-20261130-A1B2C3", "estado": "pendiente"}}
```

Eliminación (`DELETE`, 200): `{"detalle": "«Orientación» eliminado correctamente."}`. Si el registro tiene datos
relacionados, no se borra: se desactiva y el mensaje lo dice.

Errores:

| Código | Cuándo | Ejemplo de respuesta |
| --- | --- | --- |
| 400 Bad Request | Datos inválidos o regla del negocio | `{"detalle": "Los datos enviados no son válidos.", "errores": {"contacto_telefono": ["El teléfono debe tener..."]}}` |
| 401 Unauthorized | Sin token, token vencido o credenciales incorrectas | `{"detalle": "Debes autenticarte con un token JWT válido...", "codigo": "not_authenticated"}` |
| 403 Forbidden | El perfil no tiene permiso, o el registro es de otra delegación | `{"detalle": "Tu perfil no tiene permiso para esta operación.", "codigo": "permission_denied"}` |
| 404 Not Found | No existe o está fuera del alcance del usuario | `{"detalle": "El registro no existe o no está dentro de tu alcance.", "codigo": "not_found"}` |
| 429 Too Many Requests | Demasiadas solicitudes (por ejemplo, más de 10 por minuto a `/api/token/`) | `{"detalle": "Demasiadas solicitudes...", "codigo": "throttled"}` |
| 500 Internal Server Error | Error no previsto | `{"detalle": "Error interno del servidor. Intenta nuevamente más tarde."}` (la traza queda solo en el log) |

## 5. Perfiles y datos sensibles

La pauta pide dos niveles: **Administrador** (todo) y **Usuario** (solo lo público y operacional). En el SGR,
«Usuario» son los perfiles Coordinador, Delegado y Profesional.

- **Qué puede hacer cada perfil:** lo deciden los mismos permisos de Django de la Evaluación 3 (`add`, `change`,
  `delete` de cada modelo). Leer exige estar autenticado; escribir exige el permiso del perfil. Ejemplo: el
  Profesional registra actividades, pero no elimina ninguna (403) ni crea elementos del catálogo (403).
- **Qué registros ve:** Administración y Coordinación ven todas las delegaciones; Delegado y Profesional, solo la
  suya. Un registro de otra delegación responde 404, y crear o mover un registro a otra delegación responde 403.
- **Qué campos ve:** el Administrador recibe el serializer completo. Los demás perfiles reciben el serializer
  público: los campos sensibles se pueden **enviar** (para registrar), pero **no aparecen en las respuestas**
  (`write_only`).

| Recurso | Campos que solo ve el Administrador | Motivo |
| --- | --- | --- |
| Ítems medibles | `ponderacion` | Peso del ítem en la evaluación del funcionario |
| Actividades | `contacto_nombre`, `contacto_telefono` | Datos personales del vecino atendido |
| Vecinos | `rut`, `telefono`, `email`, `direccion` | Datos personales (Ley 19.628) |
| Organizaciones | `domicilio`, `observaciones` | El domicilio suele ser la casa de un dirigente |
| Tareas | `solicitante_rut`, `solicitante_telefono` | Datos personales del solicitante |
| Hitos | `usuario` y `correo` de cada responsable | Datos de la cuenta del funcionario |
| Funcionarios | `username`, `email`, `perfil`, `roles`, `debe_cambiar_contrasena` | Datos de la cuenta y de su seguridad |
| Ausencias | `tipo`, `observacion` | El tipo puede revelar una licencia médica |

Ningún recurso devuelve contraseñas. La contraseña temporal de un funcionario nuevo se muestra una sola vez, al
Administrador que lo creó, y no queda en la auditoría.

## 6. Seguridad y recomendaciones de IA aplicadas

Le pedimos a una herramienta de IA generativa (Claude) que revisara la API contra el OWASP API Security Top 10 y la
pauta. Estas son sus recomendaciones y dónde quedaron:

| Recomendación | Dónde se aplicó |
| --- | --- |
| Access token corto (15 min) y refresh de 24 h, configurables por `.env` | `SIMPLE_JWT` |
| Rotar el refresh en cada renovación y revocar el anterior (lista negra) | `ROTATE_REFRESH_TOKENS`, `BLACKLIST_AFTER_ROTATION`, app `token_blacklist` |
| Firmar con la `SECRET_KEY` del `.env`, nunca con una clave escrita en el código | `SIGNING_KEY` |
| No poner datos personales dentro del token (solo id y perfil) | `TokenConBloqueoSerializer.get_token` |
| Reutilizar el bloqueo por intentos fallidos de la web en `/api/token/` | `TokenConBloqueoSerializer.validate` |
| Negar el token a cuentas con contraseña temporal | `TokenConBloqueoSerializer.validate` |
| Limitar las solicitudes (10/min a los tokens, 30/min anónimas, 300/min por usuario) | `DEFAULT_THROTTLE_RATES` |
| Autenticar solo con JWT (sin sesión), así la API no depende de cookies ni CSRF | `DEFAULT_AUTHENTICATION_CLASSES` |
| Exigir autenticación por omisión y permisos por perfil en cada recurso | `DEFAULT_PERMISSION_CLASSES`, `PermisosDelPerfil` |
| Evitar BOLA (acceso a objetos ajenos): filtrar cada consulta por delegación | `AlcancePorDelegacionMixin`, `_actividades_autorizadas`, `_compromisos_autorizados` |
| Evitar exposición excesiva de datos: serializer distinto por perfil | Serializers `...Publico` |
| Evitar asignación masiva: campos del servidor como solo lectura (autor, código, folio, estado de la actividad) | `read_only_fields` y `datos_extra()` |
| Validar con las mismas reglas del modelo que la web (RUT, teléfono, fechas, período cerrado, solapes) | `ValidacionDelModeloMixin` |
| Errores sin trazas internas y con mensajes claros | `api/excepciones.py` |
| Solo JSON (sin la interfaz navegable de DRF en producción) | `DEFAULT_RENDERER_CLASSES` |
| Auditar altas, cambios, eliminaciones y emisión de tokens | `RecursoBase._auditar`, `Auditoria.registrar_evento` |
| Servir Swagger desde el propio servidor, sin CDN externo | `drf-spectacular-sidecar` |
| Usar HTTPS en producción: con HTTP el token viaja sin cifrar | **Pendiente**: el servidor del SGR funciona por HTTP con la IP; lo dejamos documentado como riesgo |

## 7. Despliegue en AWS EC2

El servidor ya tiene el SGR funcionando (Nginx, Gunicorn y MySQL). Para agregar la API basta actualizarlo.
**Antes**, hacer el respaldo de la base de datos. Un comando por bloque, dentro de `/var/www/eva-backend-2`:

```bash
mysqldump --no-tablespaces -u gestion_user -p gestion_laserena > ~/respaldo_$(date +%F).sql
```

```bash
git pull
```

```bash
source venv/bin/activate
```

```bash
pip install -r requirements.txt
```

```bash
python manage.py migrate --plan
```

```bash
python manage.py migrate
```

```bash
python manage.py collectstatic --noinput
```

```bash
sudo systemctl restart gunicorn
```

Comprobar desde el mismo servidor (debe responder 401, porque falta el token):

```bash
curl -i http://127.0.0.1/api/v1/catalogo/
```

Notas:

- `migrate` crea las tablas de la lista negra de tokens (`token_blacklist_*`) y las de las Evaluaciones 3 que falten.
- `collectstatic` copia los archivos de Swagger a `staticfiles/`; sin ese paso, `/api/docs/` se ve en blanco.
- El grupo de seguridad de la instancia ya abre el puerto 80 (HTTP) y el 22 (SSH) solo para nuestras IP; la API no
  necesita puertos nuevos.

Evidencias que pide la pauta (capturas): la instancia «En ejecución» en la consola de EC2, la IP pública, la
conexión SSH, `systemctl status gunicorn`, Swagger abierto desde la IP pública, el token obtenido, el botón Authorize
y una llamada a un endpoint protegido con su respuesta JSON.

## 8. Guía de la demostración (cada integrante, unos 3 minutos)

1. Abrir Swagger desde la IP pública y obtener un token con la cuenta **Administrador**; Authorize.
2. Mantenedor 1: `POST` (201), `GET` del registro creado (200), `PUT` (200), `DELETE` (200).
3. Mantenedor 2: lo mismo, más un error de validación (400) con su mensaje.
4. Transacción: `POST` que muestre lo que hace el sistema (código, folio, historial o recálculo), un `PATCH` y un
   caso que falla sin dejar nada a medias.
5. Seguridad: pedir un token con un perfil **Profesional**, Authorize con ese token y mostrar que los campos
   sensibles ya no aparecen y que una operación sin permiso responde 403. Sin token: 401.

Casos que conviene tener preparados:

| Integrante | Caso de error que muestra una regla del negocio |
| --- | --- |
| 1 | Actividad con teléfono `abc` (400) o con fecha fuera del período (400) |
| 2 | Vecino con RUT inválido (400); tarea que pasa de «proceso» a «ingresado» (400) |
| 3 | Hito con un responsable de otra delegación (400 y no se guarda el hito) |
| 4 | Ausencia superpuesta con otra del mismo funcionario (400); período cerrado (400) |
