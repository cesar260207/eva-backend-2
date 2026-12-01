"""INTEGRANTE 3 · Mantenedores Delegaciones y Territorios; transacción Hitos territoriales con responsables.

Problema del negocio: cada delegación programa hitos en sus territorios (operativos, reuniones con dirigentes,
inauguraciones). Un hito tiene un responsable principal y responsables de apoyo de la misma delegación. Guardar
el hito y sus responsables es una sola transacción: si un responsable no es válido, no queda nada a medias.

Endpoints:
    /api/v1/delegaciones/   GET, POST        /api/v1/delegaciones/{id}/   GET, PUT, PATCH, DELETE
    /api/v1/territorios/    GET, POST        /api/v1/territorios/{id}/    GET, PUT, PATCH, DELETE
    /api/v1/hitos/          GET, POST        /api/v1/hitos/{id}/          GET, PUT, PATCH, DELETE
"""
from django.db import transaction
from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import serializers
from rest_framework.validators import UniqueTogetherValidator

from delegaciones_app.models import Delegacion, Funcionario, Hito, ResponsableHito, Territorio

from .base import AlcancePorDelegacionMixin, RecursoBase, ValidacionDelModeloMixin, es_administrador

TAG = 'Integrante 3 · Territorio'


# ---------------------------------------------------------------- Mantenedor 1: Delegaciones
class DelegacionSerializer(ValidacionDelModeloMixin, serializers.ModelSerializer):
    territorios = serializers.SerializerMethodField()

    class Meta:
        model = Delegacion
        fields = ['id', 'nombre', 'ambito', 'enfasis', 'estado', 'territorios']

    def get_territorios(self, delegacion) -> int:
        return delegacion.territorios.filter(activo=True).count()


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary='Listar delegaciones'),
    retrieve=extend_schema(tags=[TAG], summary='Ver una delegación'),
    create=extend_schema(tags=[TAG], summary='Crear una delegación', examples=[OpenApiExample(
        'Delegación nueva', request_only=True, value={'nombre': 'Delegación Avenida del Mar', 'ambito': 'Costero', 'estado': True})]),
    update=extend_schema(tags=[TAG], summary='Modificar una delegación'),
    partial_update=extend_schema(tags=[TAG], summary='Modificar parcialmente una delegación'),
    destroy=extend_schema(tags=[TAG], summary='Eliminar una delegación', description='Si tiene funcionarios, territorios o registros, queda desactivada.'),
)
class DelegacionViewSet(RecursoBase):
    queryset = Delegacion.objects.all()
    serializer_class = DelegacionSerializer
    entidad = 'Delegación'
    campo_baja = 'estado'
    search_fields = ['nombre', 'ambito']
    ordering_fields = ['nombre']


# ---------------------------------------------------------------- Mantenedor 2: Territorios
class TerritorioSerializer(ValidacionDelModeloMixin, serializers.ModelSerializer):
    delegacion_nombre = serializers.CharField(source='delegacion.nombre', read_only=True)

    class Meta:
        model = Territorio
        fields = ['id', 'nombre', 'delegacion', 'delegacion_nombre', 'descripcion', 'activo']
        validators = [UniqueTogetherValidator(queryset=Territorio.objects.all(), fields=['delegacion', 'nombre'],
                                              message='Ya existe un territorio con ese nombre en esta delegación.')]

    def validate_delegacion(self, delegacion):
        if not delegacion.estado:
            raise serializers.ValidationError('La delegación está desactivada.')
        return delegacion


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary='Listar territorios'),
    retrieve=extend_schema(tags=[TAG], summary='Ver un territorio'),
    create=extend_schema(tags=[TAG], summary='Crear un territorio', description='El nombre no se repite dentro de la misma delegación.',
                         examples=[OpenApiExample('Territorio nuevo', request_only=True, value={'nombre': 'Villa El Sol', 'delegacion': 1, 'activo': True})]),
    update=extend_schema(tags=[TAG], summary='Modificar un territorio'),
    partial_update=extend_schema(tags=[TAG], summary='Modificar parcialmente un territorio'),
    destroy=extend_schema(tags=[TAG], summary='Eliminar un territorio', description='Si tiene vecinos, organizaciones o hitos, queda desactivado.'),
)
class TerritorioViewSet(AlcancePorDelegacionMixin, RecursoBase):
    queryset = Territorio.objects.select_related('delegacion')
    serializer_class = TerritorioSerializer
    entidad = 'Territorio'
    campo_baja = 'activo'
    search_fields = ['nombre', 'delegacion__nombre']
    ordering_fields = ['nombre']


# ---------------------------------------------------------------- Transacción: Hitos con responsables
class HitoSerializer(ValidacionDelModeloMixin, serializers.ModelSerializer):
    responsable_principal = serializers.PrimaryKeyRelatedField(
        queryset=Funcionario.objects.filter(estado=True), write_only=True, required=False,
        error_messages={'does_not_exist': 'El funcionario {pk_value} no existe o está inactivo.'})
    responsables_apoyo = serializers.PrimaryKeyRelatedField(
        queryset=Funcionario.objects.filter(estado=True), many=True, write_only=True, required=False,
        error_messages={'does_not_exist': 'El funcionario {pk_value} no existe o está inactivo.'})
    responsables = serializers.SerializerMethodField()
    delegacion_nombre = serializers.CharField(source='delegacion.nombre', read_only=True)

    class Meta:
        model = Hito
        fields = ['id', 'nombre', 'descripcion', 'delegacion', 'delegacion_nombre', 'territorio', 'fecha_programada', 'fecha_realizacion',
                  'estado', 'responsable_principal', 'responsables_apoyo', 'responsables', 'creado']
        read_only_fields = ['creado']
        extra_kwargs = {'delegacion': {'required': False}}

    def get_responsables(self, hito) -> list[dict]:
        """Nombre y rol de cada responsable. El usuario de acceso y el correo solo los ve el Administrador."""
        ver_contacto = es_administrador(self.context['request'].user) if 'request' in self.context else False
        datos = []
        for asignacion in hito.asignaciones.select_related('funcionario__usuario'):
            fila = {'funcionario': asignacion.funcionario_id, 'nombre': asignacion.funcionario.nombre, 'rol': asignacion.rol}
            if ver_contacto:
                fila['usuario'] = asignacion.funcionario.usuario.username
                fila['correo'] = asignacion.funcionario.usuario.email
            datos.append(fila)
        return datos

    def validate(self, attrs):
        principal = attrs.pop('responsable_principal', None)
        apoyo = list(attrs.pop('responsables_apoyo', []) or [])
        if self.instance is None and principal is None:
            raise serializers.ValidationError({'responsable_principal': 'El hito necesita un responsable principal.'})
        attrs = super().validate(attrs)
        delegacion = self._instancia_validada.delegacion
        errores = {}
        if principal and principal.delegacion_id not in (None, delegacion.pk):
            errores['responsable_principal'] = f'{principal.nombre} pertenece a otra delegación ({principal.delegacion}).'
        ajenos = [f.nombre for f in apoyo if f.delegacion_id not in (None, delegacion.pk)]
        if ajenos:
            errores['responsables_apoyo'] = f'Pertenecen a otra delegación: {", ".join(ajenos)}.'
        if principal and principal in apoyo:
            errores['responsables_apoyo'] = 'El responsable principal no se repite como apoyo.'
        if errores:
            raise serializers.ValidationError(errores)
        self._responsables = (principal, apoyo) if principal or apoyo else None
        return attrs

    def create(self, validated_data):
        # Hito + responsables en una sola transacción (la abre el ViewSet).
        hito = super().create(validated_data)
        if self._responsables:
            principal, apoyo = self._responsables
            if principal is None:
                principal = next((a.funcionario for a in hito.asignaciones.filter(rol='principal')), None)
            hito.asignaciones.all().delete()
            if principal:
                ResponsableHito.objects.create(hito=hito, funcionario=principal, rol='principal')
            for funcionario in apoyo:
                ResponsableHito.objects.create(hito=hito, funcionario=funcionario, rol='apoyo')
        return hito


EJEMPLO_HITO = {
    'nombre': 'Operativo de poda Villa El Sol', 'descripcion': 'Poda y limpieza de áreas verdes con la junta de vecinos.',
    'territorio': 1, 'fecha_programada': '2026-12-10', 'estado': 'planificado', 'responsable_principal': 3, 'responsables_apoyo': [4],
}


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary='Consultar hitos', description='Cada perfil ve los hitos de su delegación.'),
    retrieve=extend_schema(tags=[TAG], summary='Ver un hito con sus responsables'),
    create=extend_schema(tags=[TAG], summary='Crear un hito con sus responsables (transacción)',
                         description='Guarda el hito, su responsable principal y sus responsables de apoyo en una sola transacción, y audita.',
                         examples=[OpenApiExample('Hito nuevo', request_only=True, value=EJEMPLO_HITO)]),
    update=extend_schema(tags=[TAG], summary='Modificar un hito y sus responsables',
                         description='Si se envían responsables, reemplazan a los anteriores. Un hito realizado exige fecha de realización.'),
    partial_update=extend_schema(tags=[TAG], summary='Modificar parcialmente un hito', examples=[OpenApiExample(
        'Marcar como realizado', request_only=True, value={'estado': 'realizado', 'fecha_realizacion': '2026-11-30'})]),
    destroy=extend_schema(tags=[TAG], summary='Eliminar un hito', description='Borra también sus responsables. Las actividades vinculadas quedan sin hito.'),
)
class HitoViewSet(AlcancePorDelegacionMixin, RecursoBase):
    queryset = Hito.objects.select_related('delegacion', 'territorio').prefetch_related('asignaciones__funcionario')
    serializer_class = HitoSerializer
    entidad = 'Hito'
    search_fields = ['nombre', 'descripcion', 'responsables__nombre']
    ordering_fields = ['fecha_programada', 'nombre', 'estado']
