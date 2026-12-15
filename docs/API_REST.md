# API RESTful del SGR (Evaluación Sumativa 4, Programación Back End)

La API expone por HTTP y en JSON los mantenedores y las transacciones de la Evaluación 3, protegidos con JWT y
documentados con Swagger. La aplicación web no cambia: la API es una puerta más al mismo sistema y usa los mismos
modelos, reglas, permisos por perfil y auditoría.

- Código: carpeta `api/` (un archivo por integrante) y la configuración al final de `gestion_laserena/settings.py`.
- Pruebas: `python manage.py test api` (50 pruebas).
- Swagger: `https://sgr.moe.technology/api/docs/` · Esquema OpenAPI: `https://sgr.moe.technology/api/schema/` · ReDoc: `https://sgr.moe.technology/api/redoc/`.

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

1. Abrir `https://sgr.moe.technology/api/docs/`. Si no hay sesión iniciada, la página lleva primero al inicio de sesión
   de la web: Swagger no se muestra a visitantes anónimos.
2. Ir a `POST /api/token/`, botón **Try it out**, escribir usuario y contraseña y **Execute**. La respuesta trae
   `access` y `refresh`.
3. Copiar el valor de `access` (sin comillas), botón **Authorize** (arriba a la derecha), pegarlo y **Authorize**.
4. Los candados quedan cerrados: ya se puede ejecutar cualquier endpoint protegido.
5. El access dura 15 minutos. Para renovarlo: `POST /api/token/refresh/` con el `refresh`.

### Desde la terminal (curl)

```bash
curl -X POST https://sgr.moe.technology/api/token/ -H "Content-Type: application/json" -d '{"username": "<usuario>", "password": "<clave>"}'
```

```bash
curl https://sgr.moe.technology/api/v1/actividades/ -H "Authorization: Bearer <access>"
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
| Limitar las solicitudes (10/min a los tokens, 30/min anónimas, 300/min por usuario), contadas por la IP real y no por X-Forwarded-For, que el cliente puede inventar | `DEFAULT_THROTTLE_RATES`, `api/limites.py`, `LOGIN_IP_HEADER` |
| Un perfil local elige solo registros de su delegación (delegación, responsable, vecino, organización, ítem de su cargo), igual que las listas de la web | `OpcionesSegunPerfilMixin` en `api/base.py` |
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
| Usar HTTPS en producción: con HTTP el token viaja sin cifrar | `https://sgr.moe.technology`: Cloudflare en modo Full (strict) con certificado de origen en Nginx, «Always Use HTTPS», puerto 80 cerrado en el grupo de seguridad y cookies `Secure` (sección 7) |
| Un token robado deja de servir al cambiar la contraseña o desactivar la cuenta | `CHECK_REVOKE_TOKEN`, `CHECK_USER_IS_ACTIVE`, `api/jwt.py` (`AutenticacionJWT`) |
| La renovación del token revisa de nuevo la cuenta (eliminada, inactiva, contraseña cambiada) | `RenovacionSeguraSerializer` |
| Las reglas de negocio de la web valen igual en la API (confirmar «Realizada», plazo con motivo, ítem del Tubo) | `TareaSerializer.validate`, acciones `confirmar` y `plazo` |
| Swagger, ReDoc y el esquema solo con sesión iniciada (un anónimo no ve las rutas); en producción quedan apagados por defecto (`API_DOCS` sigue a `DEBUG`) | `api/urls.py`, `API_DOCS` en `settings.py` |
| Un perfil local no lista funcionarios de otras delegaciones | `FuncionarioViewSet.get_queryset` |

## 7. Despliegue en AWS EC2

El servidor ya tiene el SGR funcionando (Nginx, Gunicorn y MySQL). Para agregar la API basta actualizarlo.
**Antes**, hacer el respaldo de la base de datos. Un comando por bloque, dentro de `/var/www/eva-backend-2`:

```bash
mysqldump --no-tablespaces --single-transaction -u gestion_user -p gestion_laserena > ~/respaldo_$(date +%F).sql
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

### Solo HTTPS

1. Cloudflare, **SSL/TLS → Overview**: modo **Full (strict)**. Así Cloudflare se conecta al servidor por el puerto 443
   con el certificado de origen.
2. Cloudflare, **SSL/TLS → Edge Certificates**: activar **Always Use HTTPS** (quien entre por `http://` es
   redirigido a `https://`).
3. AWS, grupo de seguridad de la instancia: borrar la regla de entrada del puerto 80. Quedan el 443 y el 22. Así nadie
   entra por HTTP directo a la IP.
4. `.env`: `COOKIES_SEGURAS=True` y `CSRF_TRUSTED_ORIGINS=https://sgr.moe.technology`. Con Nginx enviando
   `X-Forwarded-Proto $scheme`, también `PROXY_HTTPS=True` y `SECURE_HSTS_SECONDS=31536000`.

### IP real de los clientes (Nginx detrás de Cloudflare)

Los límites de solicitudes y el bloqueo por intentos cuentan por IP. Detrás de Cloudflare, Nginx ve la IP de
Cloudflare y no la del cliente, y la cabecera X-Forwarded-For la puede inventar cualquiera. Por eso:

1. Nginx toma la IP real de `CF-Connecting-IP`, pero solo cuando la solicitud viene de una IP de Cloudflare
   (`set_real_ip_from` con las IP publicadas en cloudflare.com/ips y `real_ip_header CF-Connecting-IP`).
2. Nginx la entrega a Gunicorn en `X-Real-IP` (`proxy_set_header X-Real-IP $remote_addr;`), sobrescribiendo lo que
   mande el cliente.
3. El `.env` dice `LOGIN_IP_HEADER=HTTP_X_REAL_IP`.

Sin el paso 3, Django cuenta por `REMOTE_ADDR`, que detrás de Nginx es la misma para todos: los límites serían
compartidos por todos los usuarios.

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

## 9. App Android: cómo conectarse con seguridad

La app del celular (Android Studio) usa esta misma API. El servidor ya aplica las reglas de cada perfil; la app solo
debe cuidar dónde guarda los tokens y por dónde viajan.

### Endpoints que usa la app

| Para qué | Método y ruta |
| --- | --- |
| Iniciar sesión | `POST /api/token/` con `username` y `password` |
| Renovar el access (cada 15 min) | `POST /api/token/refresh/` con `refresh`; responde un refresh nuevo, que reemplaza al anterior |
| Cerrar sesión | `POST /api/token/logout/` con `refresh` |
| Saber quién está conectado y qué botones mostrar | `GET /api/v1/yo/` (perfil, delegación y capacidades) |
| Tareas del Tubo | `GET/POST /api/v1/tareas/`, `PATCH /api/v1/tareas/{id}/` |
| Confirmar una tarea (Delegado o coordinación) | `POST /api/v1/tareas/{id}/confirmar/` |
| Cambiar el plazo con motivo (Delegado o coordinación) | `POST /api/v1/tareas/{id}/plazo/` |
| Opciones del formulario de actividad según el perfil, y tope diario | `GET /api/v1/formulario-actividad/` |
| Registrar una actividad con las reglas del formulario web (también «Ingresar al Tubo») | `POST /api/v1/formulario-actividad/` |
| Mis actividades / las de una delegación | `GET /api/v1/actividades/?mias=1`, `?delegacion=`, `?estado=`, `?desde=`, `?hasta=` (AAAA-MM-DD) |
| Mis tareas del Tubo | `GET /api/v1/tareas/?mias=1`, `?estado=` |
| Evidencias de una actividad y si el usuario puede subir | `GET /api/v1/actividades/{id}/evidencias/` |
| Subir una evidencia (multipart: `archivo` y `comentario`) | `POST /api/v1/actividades/{id}/evidencias/` |
| Abrir el archivo de una evidencia (con el token) | `GET /api/v1/evidencias/{codigo}/archivo/` |

Estos endpoints están en `api/movil.py` y sus pruebas en `api/test_movil.py` (`python manage.py test api.test_movil`).
No duplican reglas: usan `ActividadForm`, `EvidenciaForm`, `registrar_actividad`, `subir_evidencia` e
`ingresar_actividad`, con el mismo alcance por delegación que la web. Solo el autor sube evidencias; una actividad
aprobada o de un período cerrado no admite más. Además de la extensión y el tamaño (5 MB), el servidor revisa que
los primeros bytes del archivo correspondan a un JPG, PNG o PDF. Nginx debe aceptar cuerpos de al menos 6 MB
(`client_max_body_size 6M;`).

Ejemplo de registro (respuesta 201):

```json
{"detalle": "Actividad creada con código EVD-20261212-A19BCA. Ingresó al Tubo con el folio AGR-20261212-FCFE7. Ahora sube su evidencia.",
 "datos": {"id": 1, "codigo_verificador": "EVD-20261212-A19BCA", "estado": "pendiente", "cuenta_puntaje": true, "motivo_sin_puntaje": null, "folio_tubo": "AGR-20261212-FCFE7"},
 "tope_diario": {"ingresos": 1, "maximo": 7, "alcanzado": false, "texto": "Hoy llevas 1 de 7 ingresos permitidos."}}
```

`/api/v1/yo/` sirve para ocultar botones (por ejemplo, «Confirmar» a un Profesional), pero no reemplaza la seguridad:
el servidor revisa cada permiso de nuevo y responde 403 si no corresponde.

### Reglas para la app

1. **Solo HTTPS.** La URL base es `https://sgr.moe.technology/api/`. En `res/xml/network_security_config.xml` dejar
   `cleartextTrafficPermitted="false"`. Para probar con el servidor local desde el emulador (`http://10.0.2.2:8000`)
   permitir HTTP solo para ese dominio y solo en la variante *debug*.
2. **Guardar los tokens cifrados.** Usar DataStore o SharedPreferences cifrados con una clave del Android Keystore.
   Nunca guardar la contraseña; el usuario la escribe al iniciar sesión.
3. **Access en memoria, refresh guardado.** El access dura 15 minutos. Cuando una llamada responde 401, la app pide un
   access nuevo con el refresh (un solo intento) y, si también responde 401, vuelve a la pantalla de inicio de sesión.
4. **Reemplazar el refresh en cada renovación.** El refresh usado queda en la lista negra; reutilizarlo responde 401.
5. **Cerrar sesión de verdad.** Llamar a `/api/token/logout/` y borrar los tokens guardados.
6. **No escribir tokens en el log.** En OkHttp, `HttpLoggingInterceptor` solo en *debug* y con
   `redactHeader("Authorization")`.
7. **No guardar datos personales en el teléfono** (RUT, teléfono o dirección de vecinos) más allá de lo que muestra la
   pantalla. Los perfiles que no son administrador ni siquiera los reciben.
8. **Respetar los límites.** Un 429 indica demasiadas solicitudes; la app espera unos segundos antes de reintentar.
   Cinco contraseñas incorrectas seguidas bloquean la cuenta unos minutos, igual que en la web.
9. **Opcional: fijar el certificado** (*certificate pinning*) de Cloudflare con `CertificatePinner` de OkHttp. Si
   Cloudflare renueva su certificado y el pin no se actualiza, la app deja de conectarse, así que conviene fijar dos
   claves (la actual y una de respaldo).

### Qué pasa con un teléfono perdido

Basta cambiar la contraseña de la cuenta o desactivar al funcionario: desde ese momento el access y el refresh
guardados en el teléfono responden 401.

