"""Cambio obligatorio de la contraseña temporal en el primer ingreso (Evaluación 3).

Una cuenta creada o restablecida por la administración recibe una contraseña temporal y queda marcada con
Funcionario.debe_cambiar_contrasena. Mientras la marca siga activa, cualquier página redirige a «Cambiar
contraseña»: solo se permiten esa página, cerrar la sesión y los archivos estáticos.
"""
from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse

from .models import Funcionario


class CambioContrasenaObligatorioMiddleware:
    RUTAS_PERMITIDAS = ('cambiar_contrasena', 'logout')

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if self._debe_cambiar(request):
            return redirect('cambiar_contrasena')
        return self.get_response(request)

    def _debe_cambiar(self, request):
        user = getattr(request, 'user', None)
        if user is None or not user.is_authenticated:
            return False
        ruta = request.path
        if ruta.startswith(('/' + settings.STATIC_URL.lstrip('/'), '/' + settings.MEDIA_URL.lstrip('/'))):
            return False
        if ruta in {reverse(nombre) for nombre in self.RUTAS_PERMITIDAS}:
            return False
        return Funcionario.objects.filter(usuario=user, debe_cambiar_contrasena=True).exists()


class PoliticaSeguridadContenidoMiddleware:
    """Agrega la cabecera Content-Security-Policy (CSP_POLITICA en settings) a cada respuesta.

    Con la política el navegador solo ejecuta los scripts de /static/ del propio SGR: un script inyectado en un campo
    de texto (XSS) no corre aunque llegara a la página. Swagger y ReDoc reciben CSP_POLITICA_DOCUMENTACION porque traen
    un script en línea. Una vista que ya fijó su propia política la conserva.
    """

    RUTAS_DOCUMENTACION = ('/api/docs/', '/api/redoc/')

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        respuesta = self.get_response(request)
        if not getattr(settings, 'CSP_ACTIVA', True):
            return respuesta
        cabecera = 'Content-Security-Policy-Report-Only' if settings.CSP_SOLO_REPORTE else 'Content-Security-Policy'
        if cabecera not in respuesta:
            documentacion = request.path.startswith(self.RUTAS_DOCUMENTACION)
            respuesta[cabecera] = settings.CSP_POLITICA_DOCUMENTACION if documentacion else settings.CSP_POLITICA
        return respuesta
