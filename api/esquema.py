"""Extensiones de drf-spectacular: Swagger muestra la autenticación propia (AutenticacionJWT) como «Bearer», igual que la de SimpleJWT."""
from drf_spectacular.contrib.rest_framework_simplejwt import SimpleJWTScheme


class AutenticacionJWTScheme(SimpleJWTScheme):
    target_class = 'api.jwt.AutenticacionJWT'
    name = 'jwtAuth'
