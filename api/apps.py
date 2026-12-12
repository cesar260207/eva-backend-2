from django.apps import AppConfig


class ApiConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'api'
    verbose_name = 'API RESTful del SGR (Evaluación Sumativa 4 y app Android)'

    def ready(self):
        from . import esquema  # noqa: F401 - registra la extensión de Swagger para AutenticacionJWT
