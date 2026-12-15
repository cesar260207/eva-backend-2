"""
Django settings for gestion_laserena project.

Basado en 'django-admin startproject', ajustado para usar Django 5.2 LTS
con variables de entorno y MySQL (ver README.md, sección "Instalacion").

For more information on this file, see
https://docs.djangoproject.com/en/5.2/topics/settings/

For the full list of settings and their values, see
https://docs.djangoproject.com/en/5.2/ref/settings/
"""

import sys
from pathlib import Path

import environ

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Variables de entorno: todo dato sensible (SECRET_KEY, credenciales de BD,
# ALLOWED_HOSTS, etc.) se lee desde un archivo .env que NO se sube a git
# (ver .gitignore). Se distribuye un .env.example como plantilla.
env = environ.Env(
    DEBUG=(bool, False),
)
environ.Env.read_env(BASE_DIR / '.env')

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = env('SECRET_KEY')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env.bool('DEBUG', default=False)

ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['localhost', '127.0.0.1', 'testserver'])


# Application definition

# Sin django.contrib.admin: la administración se hace desde las pantallas propias del sistema.
INSTALLED_APPS = [
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'delegaciones_app',
    'gestion_app',
    # Inscripción de beneficiarios de actividades de infancia (reemplaza el Google Form de fin de año).
    'beneficiarios_app',
    # Evaluación Sumativa 4 (Programación Back End): API RESTful con JWT y documentación Swagger/OpenAPI.
    'rest_framework',
    'rest_framework_simplejwt.token_blacklist',
    'drf_spectacular',
    'drf_spectacular_sidecar',   # Swagger UI servido desde el propio servidor, sin depender de un CDN externo
    'api',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    # Evaluación 3: quien tiene una contraseña temporal solo puede cambiarla o salir.
    'delegaciones_app.middleware.CambioContrasenaObligatorioMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    # OWASP A02/A05: política de seguridad de contenido (CSP) en cada respuesta.
    'delegaciones_app.middleware.PoliticaSeguridadContenidoMiddleware',
]
if not DEBUG:
    # En desarrollo, runserver sirve directamente los archivos de STATICFILES_DIRS.
    # WhiteNoise solo debe interceptar /static/ en despliegues con collectstatic.
    MIDDLEWARE.insert(1, 'whitenoise.middleware.WhiteNoiseMiddleware')

# Cabeceras para reducir MIME sniffing, filtración de URLs y carga en iframes.
# HSTS y cookies Secure dependen de HTTPS y se configuran en el despliegue TLS.
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'
# Con HTTPS (producción) se activan desde el .env: cookies solo por HTTPS, redirección y HSTS.
SESSION_COOKIE_SECURE = env.bool('COOKIES_SEGURAS', default=False)
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
# Detrás de Nginx y Cloudflare, Gunicorn recibe HTTP aunque el navegador use HTTPS. PROXY_HTTPS=True hace que Django
# crea en la cabecera X-Forwarded-Proto que escribe Nginx (proxy_set_header X-Forwarded-Proto $scheme): así sabe que la
# conexión es segura, envía HSTS y SECURE_SSL_REDIRECT no entra en un ciclo de redirecciones. Activarlo solo si Nginx
# sobrescribe esa cabecera; si no, el cliente podría inventarla.
if env.bool('PROXY_HTTPS', default=False):
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = env.bool('SECURE_SSL_REDIRECT', default=False)
SECURE_HSTS_SECONDS = env.int('SECURE_HSTS_SECONDS', default=0)

# Política de seguridad de contenido (CSP, OWASP A02 y A05): el navegador solo ejecuta scripts servidos por el propio
# SGR (ningún script en línea ni de otro dominio) y no deja cargar la página dentro de un iframe. Los estilos en línea
# se permiten porque las barras de avance fijan su ancho con style="width: …%". CSP_SOLO_REPORTE=True envía la
# política como Content-Security-Policy-Report-Only: el navegador avisa en la consola sin bloquear nada (útil para
# probar un cambio). CSP_ACTIVA=False la quita.
CSP_ACTIVA = env.bool('CSP_ACTIVA', default=True)
CSP_SOLO_REPORTE = env.bool('CSP_SOLO_REPORTE', default=False)
CSP_POLITICA = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
    "font-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; "
    "frame-ancestors 'none'"
)
# Swagger UI y ReDoc traen un script en línea propio: solo en sus páginas (que exigen sesión y en producción están
# apagadas con API_DOCS=False) se permite ese script.
CSP_POLITICA_DOCUMENTACION = CSP_POLITICA.replace("script-src 'self'", "script-src 'self' 'unsafe-inline'")
CSRF_TRUSTED_ORIGINS = env.list('CSRF_TRUSTED_ORIGINS', default=[])

ROOT_URLCONF = 'gestion_laserena.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'delegaciones_app.context_processors.permisos',
            ],
        },
    },
]

WSGI_APPLICATION = 'gestion_laserena.wsgi.application'


# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases
#
# El motor se define con DB_ENGINE en el .env:
#   - "mysql"  (por defecto): usado en la instancia EC2, administrable con phpMyAdmin.
#   - "sqlite": util solo para pruebas rapidas en un equipo sin MySQL instalado. SQLITE_PATH (opcional) elige otro
#     archivo, por ejemplo una base aparte para las pruebas de carga (pruebas_carga/README.md).

if env('DB_ENGINE', default='mysql') == 'sqlite':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': env('SQLITE_PATH', default=str(BASE_DIR / 'db.sqlite3')),
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.mysql',
            'NAME': env('DB_NAME'),
            'USER': env('DB_USER'),
            'PASSWORD': env('DB_PASSWORD'),
            'HOST': env('DB_HOST', default='127.0.0.1'),
            'PORT': env('DB_PORT', default='3306'),
            'OPTIONS': {
                'charset': 'utf8mb4',
            },
        }
    }


# Password validation
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators

# Las contraseñas se guardan con PBKDF2-SHA256 y sal (hasher por defecto de Django). Solo al ejecutar las pruebas
# se usa un hasher rápido, para que la suite no tarde por el costo deliberado de PBKDF2.
EJECUTANDO_PRUEBAS = len(sys.argv) > 1 and sys.argv[1] in ('test', 'plan_pruebas', 'protocolo_pruebas')
if EJECUTANDO_PRUEBAS:
    PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/6.1/topics/i18n/

LANGUAGE_CODE = 'es-cl'

TIME_ZONE = 'America/Santiago'

USE_I18N = True
# Traducciones propias: conservan los mensajes de Django que la traducción de DRF reemplazaba (locale/es).
LOCALE_PATHS = [BASE_DIR / 'locale']

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.1/howto/static-files/

STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
# STATIC_ROOT: destino de "python manage.py collectstatic" para servir
# los estáticos en la instancia EC2 (fuera del modo runserver de desarrollo).
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_URL = 'media/'
# MEDIA_ROOT (opcional) deja los archivos de una base de prueba fuera del repositorio, igual que SQLITE_PATH.
MEDIA_ROOT = Path(env('MEDIA_ROOT', default=str(BASE_DIR / 'media')))
# ModelBackend con una regla: un funcionario desactivado no recibe los permisos de su perfil.
AUTHENTICATION_BACKENDS = ['delegaciones_app.backends.PerfilBackend']

LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'panel'  # cada perfil llega a su propio panel
LOGOUT_REDIRECT_URL = 'inicio'

# Cierre de sesión (RNF-004, OWASP A07). Por defecto Django mantiene la sesión dos semanas, aunque se cierre el
# navegador. Aquí la sesión vence tras SESSION_INACTIVIDAD_MINUTOS sin actividad (30 por defecto): cada página
# abierta renueva el plazo (SESSION_SAVE_EVERY_REQUEST) y la cookie no sobrevive al cierre del navegador.
SESSION_COOKIE_AGE = env.int('SESSION_INACTIVIDAD_MINUTOS', default=30) * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True

# Correo para la recuperación de contraseña. Sin EMAIL_BACKEND en el .env los correos se muestran
# en la consola (útil en desarrollo); en EC2 se usa SMTP, por ejemplo Gmail con una contraseña de aplicación.
EMAIL_BACKEND = env('EMAIL_BACKEND', default='django.core.mail.backends.console.EmailBackend')
EMAIL_HOST = env('EMAIL_HOST', default='smtp.gmail.com')
EMAIL_PORT = env.int('EMAIL_PORT', default=587)
EMAIL_HOST_USER = env('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD', default='')
EMAIL_USE_TLS = env.bool('EMAIL_USE_TLS', default=True)
EMAIL_TIMEOUT = env.int('EMAIL_TIMEOUT', default=20)
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL', default=EMAIL_HOST_USER or 'no-responder@sgr.local')
# Vigencia del enlace de recuperación, en segundos (1 hora por defecto).
PASSWORD_RESET_TIMEOUT = env.int('PASSWORD_RESET_TIMEOUT', default=3600)

# Bloqueo por intentos fallidos de ingreso (fuerza bruta): tras LOGIN_MAX_INTENTOS fallos seguidos con el mismo usuario
# desde la misma IP, el ingreso se bloquea LOGIN_BLOQUEO_MINUTOS minutos.
LOGIN_MAX_INTENTOS = env.int('LOGIN_MAX_INTENTOS', default=5)
LOGIN_BLOQUEO_MINUTOS = env.int('LOGIN_BLOQUEO_MINUTOS', default=15)

# Alertas de actividad sospechosa (OWASP A09). Cada intento fallido de ingreso y cada acceso denegado queda en la
# auditoría; además se avisa a los administradores cuando se bloquea una cuenta o cuando un mismo usuario acumula
# ALERTA_DENEGADOS_UMBRAL accesos denegados en ALERTA_DENEGADOS_MINUTOS. El aviso se escribe en el registro de
# seguridad (logs/seguridad.log) y, si ALERTAS_CORREOS tiene direcciones y el correo está configurado, también se
# envía por correo. Ejemplo en el .env: ALERTAS_CORREOS=soporte@laserena.cl,coordinacion@laserena.cl
ADMINS = [(correo, correo) for correo in env.list('ALERTAS_CORREOS', default=[])]
SERVER_EMAIL = env('SERVER_EMAIL', default=env('DEFAULT_FROM_EMAIL', default=env('EMAIL_HOST_USER', default='') or 'no-responder@sgr.local'))
EMAIL_SUBJECT_PREFIX = '[SGR] '
ALERTA_DENEGADOS_UMBRAL = env.int('ALERTA_DENEGADOS_UMBRAL', default=5)
ALERTA_DENEGADOS_MINUTOS = env.int('ALERTA_DENEGADOS_MINUTOS', default=10)

# Registro de errores (OWASP A10): los errores 500 y los avisos de seguridad quedan en LOG_DIR (por defecto logs/ en la
# raíz del proyecto), en archivos que rotan a los 5 MB y guardan 5 copias. Los errores 500 también se envían por correo
# a ALERTAS_CORREOS. Además todo sale por la consola, que en el servidor recoge journalctl -u gunicorn.
LOG_DIR = Path(env('LOG_DIR', default=str(BASE_DIR / 'logs')))
_manejadores_archivo = {}
try:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    for _nombre, _nivel in (('errores', 'WARNING'), ('seguridad', 'INFO')):
        _manejadores_archivo[f'archivo_{_nombre}'] = {
            'class': 'logging.handlers.RotatingFileHandler', 'filename': str(LOG_DIR / f'{_nombre}.log'),
            'maxBytes': 5 * 1024 * 1024, 'backupCount': 5, 'encoding': 'utf-8', 'level': _nivel, 'formatter': 'detalle',
        }
except OSError:
    pass  # sin permiso para crear la carpeta: queda solo la consola
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {'detalle': {'format': '{asctime} {levelname} {name} {message}', 'style': '{'}},
    'filters': {'sin_depuracion': {'()': 'django.utils.log.RequireDebugFalse'}},
    'handlers': {
        'consola': {'class': 'logging.StreamHandler', 'formatter': 'detalle'},
        'correo_admins': {'class': 'django.utils.log.AdminEmailHandler', 'level': 'ERROR', 'filters': ['sin_depuracion']},
        **_manejadores_archivo,
    },
    'loggers': {
        # Errores 500 (con el detalle de la excepción) y peticiones rechazadas por seguridad (host inválido, CSRF).
        'django.request': {'handlers': ['consola', 'correo_admins', *(['archivo_errores'] if _manejadores_archivo else [])],
                           'level': 'ERROR', 'propagate': False},
        'django.security': {'handlers': ['consola', *(['archivo_errores'] if _manejadores_archivo else [])],
                            'level': 'WARNING', 'propagate': False},
        # Intentos fallidos, bloqueos y accesos denegados (delegaciones_app/seguridad.py).
        'sgr.seguridad': {'handlers': ['consola', *(['archivo_seguridad'] if _manejadores_archivo else [])],
                          'level': 'INFO', 'propagate': False},
    },
}
# Detrás de Nginx con socket unix, REMOTE_ADDR llega vacío y el bloqueo contaría solo por usuario: cualquiera podría
# bloquear una cuenta ajena equivocándose a propósito. Con Nginx enviando «proxy_set_header X-Real-IP $remote_addr;»,
# LOGIN_IP_HEADER=HTTP_X_REAL_IP hace que el bloqueo use la IP real. Vacío (por defecto) se usa REMOTE_ADDR: no se
# confía en una cabecera que el proxy no sobrescribe, porque el cliente podría inventarla.
LOGIN_IP_HEADER = env('LOGIN_IP_HEADER', default='')

# El contador de intentos vive en la caché. Con Gunicorn hay varios procesos (workers) y la caché en memoria es propia de
# cada uno: el bloqueo se saltaría repartiendo los intentos. Por eso se usa una caché en archivos, compartida por todos
# los procesos del servidor. En las pruebas se mantiene la caché en memoria de Django.
if not EJECUTANDO_PRUEBAS:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.filebased.FileBasedCache',
            'LOCATION': env('CACHE_DIR', default=str(BASE_DIR / '.cache')),
        }
    }

# Reglas configurables sin tocar el código (RNF-015): tamaño máximo de una evidencia en MB (RNF-017)
# días de anticipación con que un compromiso se marca como próximo a vencer (RF-019)
# y días sin registrar actividades a partir de los cuales se emite una alerta (RF-037).
EVIDENCIA_TAMANO_MAXIMO_MB = env.int('EVIDENCIA_TAMANO_MAXIMO_MB', default=5)
COMPROMISO_DIAS_ALERTA = env.int('COMPROMISO_DIAS_ALERTA', default=3)
ALERTA_DIAS_SIN_REGISTRO = env.int('ALERTA_DIAS_SIN_REGISTRO', default=7)
if EJECUTANDO_PRUEBAS:
    # La caché en memoria dura todo el proceso de pruebas: sin este ajuste, los intentos fallidos de unas pruebas
    # bloquearían el ingreso en otras. Las pruebas del bloqueo fijan su propio máximo con override_settings.
    LOGIN_MAX_INTENTOS = 10_000
    # Las pruebas no escriben en logs/ ni llenan la consola con los avisos de seguridad que provocan a propósito.
    for _logger in LOGGING['loggers'].values():
        _logger['handlers'] = ['correo_admins'] if 'correo_admins' in _logger['handlers'] else []


# ---------------------------------------------------------------------------------------------------------
# API RESTful (Evaluación Sumativa 4): Django REST Framework, JWT con SimpleJWT y Swagger con drf-spectacular.
# Las decisiones de seguridad de este bloque y su origen (recomendaciones de IA) están en docs/API_REST.md.
from datetime import timedelta  # noqa: E402

REST_FRAMEWORK = {
    # Solo JWT: la API no usa la sesión del navegador, así que no depende de cookies ni de CSRF.
    'DEFAULT_AUTHENTICATION_CLASSES': ('api.jwt.AutenticacionJWT',),
    # Por omisión todo exige token; cada recurso agrega los permisos de su perfil (api/base.py).
    'DEFAULT_PERMISSION_CLASSES': ('rest_framework.permissions.IsAuthenticated',),
    # Solo JSON, de entrada y de salida.
    'DEFAULT_RENDERER_CLASSES': ('rest_framework.renderers.JSONRenderer',),
    'DEFAULT_PARSER_CLASSES': ('rest_framework.parsers.JSONParser',),
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_FILTER_BACKENDS': ('rest_framework.filters.SearchFilter', 'rest_framework.filters.OrderingFilter'),
    'SEARCH_PARAM': 'buscar',
    'ORDERING_PARAM': 'orden',
    # Límite de peticiones: frena la fuerza bruta contra /api/token/ y el abuso de la API.
    # Cuentan por la IP de cuentas._ip (LOGIN_IP_HEADER o REMOTE_ADDR), no por X-Forwarded-For, que el cliente puede inventar.
    'DEFAULT_THROTTLE_CLASSES': ('api.limites.LimiteAnonimo', 'api.limites.LimiteUsuario'),
    'DEFAULT_THROTTLE_RATES': {
        'anon': env('API_LIMITE_ANONIMO', default='30/min'),
        'user': env('API_LIMITE_USUARIO', default='300/min'),
        'token': env('API_LIMITE_TOKEN', default='10/min'),
    },
    'EXCEPTION_HANDLER': 'api.excepciones.manejar_excepcion',
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=env.int('JWT_ACCESS_MINUTOS', default=15)),
    'REFRESH_TOKEN_LIFETIME': timedelta(hours=env.int('JWT_REFRESH_HORAS', default=24)),
    # Cada renovación entrega un refresh nuevo y el anterior queda en la lista negra (no se puede reutilizar).
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'AUTH_HEADER_TYPES': ('Bearer',),
    # App móvil: si se cambia la contraseña (por ejemplo, tras perder el teléfono), todos los tokens emitidos antes dejan
    # de servir. El token lleva un resumen de la contraseña y se compara en cada petición.
    'CHECK_REVOKE_TOKEN': True,
    'CHECK_USER_IS_ACTIVE': True,
}

# Swagger y el esquema OpenAPI en /api/docs/, /api/redoc/ y /api/schema/, solo con sesión iniciada. False los oculta
# del todo (responden 404); ver api/urls.py. Por defecto solo existen en desarrollo (DEBUG=True): en producción quedan
# apagados aunque el .env no diga nada (OWASP A02). Para mostrarlos en un servidor hay que poner API_DOCS=True.
API_DOCS = env.bool('API_DOCS', default=DEBUG)

SPECTACULAR_SETTINGS = {
    'TITLE': 'API SGR · Municipalidad de La Serena',
    'DESCRIPTION': (
        'API RESTful del Sistema de Gestión de Resultados. Para probarla: 1) POST /api/token/ con usuario y contraseña; '
        '2) botón «Authorize» y pegar el access token; 3) ejecutar los endpoints. El perfil Administrador ve todos los '
        'campos; los demás perfiles ven solo los campos públicos.'
    ),
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'COMPONENT_SPLIT_REQUEST': True,
    'SCHEMA_PATH_PREFIX': r'/api/v1',
    'SWAGGER_UI_DIST': 'SIDECAR',
    'SWAGGER_UI_FAVICON_HREF': 'SIDECAR',
    'REDOC_DIST': 'SIDECAR',
    'SWAGGER_UI_SETTINGS': {'persistAuthorization': True, 'displayRequestDuration': True},
    'TAGS': [
        {'name': 'Autenticación', 'description': 'Obtención, renovación, verificación y revocación de tokens JWT.'},
        {'name': 'Actividades', 'description': 'Mantenedores Catálogo e Ítems medibles; transacción Registro de actividades.'},
        {'name': 'Tubo de trabajo', 'description': 'Mantenedores Vecinos y Organizaciones; transacción Tareas del tubo de trabajo.'},
        {'name': 'Territorio', 'description': 'Mantenedores Delegaciones y Territorios; transacción Hitos con responsables.'},
        {'name': 'Personas', 'description': 'Mantenedores Funcionarios y Períodos; transacción Ausencias.'},
    ],
}
