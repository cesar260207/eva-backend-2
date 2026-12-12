"""Límites de solicitudes (throttling) de la API, contados por la IP real del cliente.

Django REST Framework identifica al cliente anónimo con la cabecera X-Forwarded-For tal como llega. Esa cabecera la
escribe el propio cliente, así que inventando un valor distinto en cada solicitud se saltaba el límite (por ejemplo,
los 10 intentos por minuto de /api/token/). Estas clases usan la misma IP que el bloqueo por intentos de la web
(cuentas._ip): la cabecera que el proxy sobrescribe (LOGIN_IP_HEADER, por ejemplo X-Real-IP) o REMOTE_ADDR.
"""
from rest_framework.throttling import AnonRateThrottle, ScopedRateThrottle, UserRateThrottle

from delegaciones_app.cuentas import _ip


class IPConfiableMixin:
    def get_ident(self, request):
        return _ip(request) or 'sin-ip'


class LimiteAnonimo(IPConfiableMixin, AnonRateThrottle):
    pass


class LimiteUsuario(IPConfiableMixin, UserRateThrottle):
    """Con token cuenta por usuario (como antes); get_ident solo se usa si la solicitud no trae token."""


class LimitePorAlcance(IPConfiableMixin, ScopedRateThrottle):
    """Para los endpoints de tokens: 10 por minuto por IP, sin importar el usuario que se intente."""
