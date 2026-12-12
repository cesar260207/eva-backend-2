"""Autenticación JWT de la API (SimpleJWT).

- POST /api/token/          usuario y contraseña -> access (15 min) y refresh (24 h).
- POST /api/token/refresh/  refresh -> access nuevo y refresh nuevo (el anterior queda en la lista negra).
- POST /api/token/verify/   indica si un token sigue siendo válido.
- POST /api/token/logout/   revoca el refresh (cierre de sesión de la API).

Reglas de seguridad agregadas a SimpleJWT (recomendaciones de IA, ver docs/API_REST.md):
- El mismo bloqueo de la web: tras LOGIN_MAX_INTENTOS fallos, el usuario queda bloqueado LOGIN_BLOQUEO_MINUTOS.
- Una cuenta con contraseña temporal no recibe token hasta cambiarla en la web.
- Límite de 10 solicitudes por minuto a estos endpoints (throttle 'token').
- El token lleva el perfil del usuario, pero nunca su contraseña, correo ni otros datos personales.
"""
from django.conf import settings
from django.core.cache import cache
from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import exceptions
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenBlacklistView, TokenObtainPairView, TokenRefreshView, TokenVerifyView

from delegaciones_app.cuentas import MENSAJE_BLOQUEO, _clave_intentos, _ip
from delegaciones_app.models import Auditoria, Funcionario
from delegaciones_app.permisos import perfil_de

from .jwt import AutenticacionJWT


class RenovacionSeguraSerializer(TokenRefreshSerializer):
    """Renueva el access solo si la cuenta sigue habilitada: SimpleJWT no revisa al renovar si la contraseña cambió ni si
    el funcionario fue desactivado, y si el usuario fue eliminado responde un error 500."""

    def validate(self, attrs):
        try:
            token = RefreshToken(attrs['refresh'])
        except TokenError as error:
            raise InvalidToken(error.args[0]) from error
        AutenticacionJWT().get_user(token)
        return super().validate(attrs)


class TokenConBloqueoSerializer(TokenObtainPairSerializer):

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['perfil'] = perfil_de(user) or ''      # dato no sensible, útil para el cliente
        return token

    def validate(self, attrs):
        request = self.context.get('request')
        username = attrs.get(self.username_field, '')
        clave = _clave_intentos(username, _ip(request))
        if cache.get(clave, 0) >= settings.LOGIN_MAX_INTENTOS:
            raise exceptions.AuthenticationFailed(MENSAJE_BLOQUEO % {'minutos': settings.LOGIN_BLOQUEO_MINUTOS}, code='bloqueado')
        try:
            datos = super().validate(attrs)
        except exceptions.AuthenticationFailed:
            intentos = cache.get(clave, 0) + 1
            cache.set(clave, intentos, settings.LOGIN_BLOQUEO_MINUTOS * 60)
            if intentos >= settings.LOGIN_MAX_INTENTOS:
                Auditoria.objects.create(evento='bloqueo_ingreso', entidad='API', identificador_registro=username[:255],
                                         valor_nuevo=f'{intentos} intentos fallidos en /api/token/')
            raise exceptions.AuthenticationFailed('Usuario o contraseña incorrectos.', code='credenciales_invalidas')
        cache.delete(clave)
        if Funcionario.objects.filter(usuario=self.user, debe_cambiar_contrasena=True).exists():
            raise exceptions.PermissionDenied('Tu cuenta tiene una contraseña temporal: cámbiala en la web antes de usar la API.',
                                              code='contrasena_temporal')
        Auditoria.registrar_evento(self.user, 'token_api', 'API', self.user.username)
        return datos


@extend_schema(
    tags=['Autenticación'],
    summary='Obtener tokens (login)',
    description='Recibe usuario y contraseña. Responde un access token (15 minutos) y un refresh token (24 horas).',
    examples=[OpenApiExample('Credenciales', value={'username': 'admin.demo', 'password': '********'}, request_only=True),
              OpenApiExample('Tokens', value={'refresh': 'eyJhbGciOi...', 'access': 'eyJhbGciOi...'}, response_only=True, status_codes=['200'])],
)
class ObtenerToken(TokenObtainPairView):
    serializer_class = TokenConBloqueoSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'token'


@extend_schema_view(post=extend_schema(tags=['Autenticación'], summary='Renovar el access token',
                                       description='Recibe el refresh token y entrega un access nuevo y un refresh nuevo.'))
class RenovarToken(TokenRefreshView):
    serializer_class = RenovacionSeguraSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'token'


@extend_schema_view(post=extend_schema(tags=['Autenticación'], summary='Verificar un token'))
class VerificarToken(TokenVerifyView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'token'


@extend_schema_view(post=extend_schema(tags=['Autenticación'], summary='Cerrar sesión (revocar el refresh token)'))
class RevocarToken(TokenBlacklistView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'token'
