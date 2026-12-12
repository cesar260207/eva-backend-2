"""Datos de la cuenta que usa el token, para que un cliente (por ejemplo, la app Android) adapte su interfaz.

GET /api/v1/yo/ entrega solo información de la propia persona y sus capacidades según el perfil. No reemplaza los
permisos del servidor: cada endpoint los vuelve a revisar. Sirve para que la app no muestre botones que el servidor
rechazaría (por ejemplo, «Confirmar realizada» a un Profesional).
"""
from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from delegaciones_app.permisos import (
    funcionario_de, perfil_de, puede_confirmar_tarea, puede_crear_tarea, puede_ingresar_al_tubo, puede_ver_todo,
)


class CuentaSerializer(serializers.Serializer):
    usuario = serializers.CharField()
    nombre = serializers.CharField()
    perfil = serializers.CharField(allow_blank=True)
    delegacion = serializers.DictField(allow_null=True)
    capacidades = serializers.DictField(child=serializers.BooleanField())


class MiCuenta(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=['Autenticación'], summary='Mi cuenta (perfil y capacidades)', responses=CuentaSerializer,
        description='Datos de quien usa el token: nombre, perfil, delegación y qué acciones le permite su perfil.',
        examples=[OpenApiExample('Profesional', response_only=True, value={
            'usuario': 'funcionario.centro', 'nombre': 'Funcionario Centro', 'perfil': 'Profesional',
            'delegacion': {'id': 1, 'nombre': 'Centro'},
            'capacidades': {'ver_todas_las_delegaciones': False, 'crear_tareas': True, 'confirmar_tareas': False, 'ingresar_al_tubo': False},
        })],
    )
    def get(self, request):
        funcionario = funcionario_de(request.user)
        delegacion = funcionario.delegacion if funcionario and funcionario.delegacion_id else None
        datos = {
            'usuario': request.user.username,
            'nombre': funcionario.nombre if funcionario else (request.user.get_full_name() or request.user.username),
            'perfil': perfil_de(request.user) or '',
            'delegacion': {'id': delegacion.pk, 'nombre': delegacion.nombre} if delegacion else None,
            'capacidades': {
                'ver_todas_las_delegaciones': puede_ver_todo(request.user),
                'crear_tareas': puede_crear_tarea(request.user),
                'confirmar_tareas': puede_confirmar_tarea(request.user),
                'ingresar_al_tubo': puede_ingresar_al_tubo(request.user),
            },
        }
        return Response(CuentaSerializer(datos).data)
