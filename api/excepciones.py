"""Manejo de errores de la API: toda respuesta de error es JSON, con un mensaje claro y sin detalles internos."""
import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models.deletion import ProtectedError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

from .base import errores_de_django

log = logging.getLogger('api')

MENSAJES = {
    status.HTTP_401_UNAUTHORIZED: 'Debes autenticarte con un token JWT válido (encabezado Authorization: Bearer <token>).',
    status.HTTP_403_FORBIDDEN: 'Tu perfil no tiene permiso para esta operación.',
    status.HTTP_404_NOT_FOUND: 'El registro no existe o no está dentro de tu alcance.',
    status.HTTP_405_METHOD_NOT_ALLOWED: 'Método HTTP no permitido en este recurso.',
    status.HTTP_429_TOO_MANY_REQUESTS: 'Demasiadas solicitudes. Espera un momento antes de volver a intentar.',
}


def manejar_excepcion(exc, context):
    # Reglas de negocio del modelo (período cerrado, transición no permitida, etc.) -> 400 con el motivo.
    if isinstance(exc, DjangoValidationError):
        return Response(errores_de_django(exc), status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, ProtectedError):
        return Response({'detalle': 'El registro tiene datos relacionados y no se puede eliminar.'}, status=status.HTTP_400_BAD_REQUEST)

    respuesta = exception_handler(exc, context)
    if respuesta is None:
        # Error no previsto: se registra en el log del servidor, pero al cliente no se le muestra la traza.
        log.exception('Error no controlado en la API', exc_info=exc)
        return Response({'detalle': 'Error interno del servidor. Intenta nuevamente más tarde.'},
                        status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    datos = respuesta.data
    if isinstance(datos, dict) and 'detail' in datos:
        codigo = str(datos.get('code') or getattr(datos['detail'], 'code', '') or '')
        mensaje = str(datos['detail'])
        if respuesta.status_code == 401:
            if codigo == 'token_not_valid':
                mensaje = 'El token no es válido o ya venció. Pide uno nuevo en /api/token/ o renuévalo en /api/token/refresh/.'
            elif codigo == 'not_authenticated':
                mensaje = MENSAJES[401]
        elif respuesta.status_code == 403 and codigo == 'permission_denied':
            mensaje = MENSAJES[403]
        elif respuesta.status_code in (404, 405, 429):
            mensaje = MENSAJES[respuesta.status_code]
        respuesta.data = {'detalle': mensaje, 'codigo': codigo} if codigo else {'detalle': mensaje}
    elif isinstance(datos, (dict, list)) and respuesta.status_code == 400:
        respuesta.data = {'detalle': 'Los datos enviados no son válidos.', 'errores': datos}
    return respuesta
