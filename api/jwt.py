"""Autenticación JWT de la API con las reglas de cuenta del SGR.

Va en un módulo aparte, sin vistas ni serializers, porque DEFAULT_AUTHENTICATION_CLASSES lo importa mientras Django REST
Framework carga su configuración: si estuviera junto a las vistas de tokens, la importación sería circular.
"""
from rest_framework import exceptions
from rest_framework_simplejwt.authentication import JWTAuthentication

from delegaciones_app.models import Funcionario


class AutenticacionJWT(JWTAuthentication):
    """JWT con las reglas de cuenta del SGR, para clientes como la app Android.

    Además de lo que revisa SimpleJWT (usuario existente, activo y, con CHECK_REVOKE_TOKEN, que la contraseña no haya
    cambiado desde que se emitió el token), rechaza a un funcionario desactivado aunque su usuario siga activo: es la
    misma regla de PerfilBackend en la web. Así, si se roba un teléfono, basta cambiar la contraseña o desactivar al
    funcionario para que sus tokens dejen de servir.
    """

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if Funcionario.objects.filter(usuario=user, estado=False).exists():
            raise exceptions.AuthenticationFailed('La cuenta del funcionario está desactivada.', code='funcionario_inactivo')
        return user
