"""INTEGRANTE 4 · Mantenedores Funcionarios y Períodos; transacción Ausencias.

Problema del negocio: si un funcionario tiene licencia, vacaciones o un día administrativo, no se le puede exigir
el mismo avance que a quien trabajó todo el período. Registrar una ausencia guarda el registro, recalcula lo
esperado al día en todas las metas del funcionario en ese período y audita, todo en una sola transacción. Si el
período está cerrado o la ausencia se superpone con otra, no se guarda nada.

Endpoints:
    /api/v1/funcionarios/   GET, POST        /api/v1/funcionarios/{id}/   GET, PUT, PATCH, DELETE
    /api/v1/periodos/       GET, POST        /api/v1/periodos/{id}/       GET, PUT, PATCH, DELETE
    /api/v1/ausencias/      GET, POST        /api/v1/ausencias/{id}/      GET, PUT, PATCH, DELETE
"""
from django.contrib.auth.models import Group
from django.db import transaction
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import serializers, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from delegaciones_app.forms import FuncionarioForm
from delegaciones_app.models import Auditoria, Ausencia, Funcionario, Periodo
from delegaciones_app.permisos import PERFILES, funcionario_de, puede_ver_todo

from .base import AlcancePorDelegacionMixin, RecursoBase, ValidacionDelModeloMixin

TAG = 'Personas'


# ---------------------------------------------------------------- Mantenedor 1: Funcionarios
class FuncionarioSerializer(serializers.Serializer):
    """Funcionario y su cuenta de acceso. Para no duplicar reglas, valida y guarda con el mismo formulario de la web
    (FuncionarioForm): nombre de usuario único, perfil coherente con los roles, contraseña temporal, etc."""

    id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(max_length=150)
    nombre = serializers.CharField(max_length=255)
    email = serializers.EmailField(required=False, allow_blank=True)
    cargo = serializers.IntegerField()
    delegacion = serializers.IntegerField(required=False, allow_null=True, help_text='Vacía para roles de alcance global.')
    perfil = serializers.ChoiceField(choices=PERFILES, required=False, allow_blank=True)
    roles = serializers.ListField(child=serializers.IntegerField(), help_text='IDs de los roles del funcionario.')
    estado = serializers.BooleanField(default=True)

    def _datos_formulario(self, attrs):
        """Arma los datos del formulario: los actuales del funcionario (al modificar) más los recibidos."""
        datos = {}
        if self.instance is not None:
            f = self.instance
            grupo = f.usuario.groups.filter(name__in=PERFILES).first()
            datos = {'username': f.usuario.username, 'nombre': f.nombre, 'email': f.usuario.email, 'cargo': f.cargo_id,
                     'delegacion': f.delegacion_id or '', 'perfil': grupo.pk if grupo else '', 'roles': list(f.roles.values_list('pk', flat=True)),
                     'estado': f.estado}
        for campo, valor in attrs.items():
            datos[campo] = valor
        if 'perfil' in attrs:
            grupo = Group.objects.filter(name=attrs['perfil']).first() if attrs['perfil'] else None
            datos['perfil'] = grupo.pk if grupo else ''
        if datos.get('delegacion') is None:
            datos['delegacion'] = ''
        return datos

    def validate(self, attrs):
        formulario = FuncionarioForm(data=self._datos_formulario(attrs), instance=self.instance, actor=self.context['request'].user)
        if not formulario.is_valid():
            raise serializers.ValidationError({('detalle' if k == '__all__' else k): v for k, v in formulario.errors.items()})
        self._formulario = formulario
        return attrs

    def create(self, validated_data):
        funcionario = self._formulario.save()
        funcionario.contrasena_temporal = self._formulario.contrasena_temporal
        return funcionario

    def update(self, instance, validated_data):
        return self.create(validated_data)

    def to_representation(self, f):
        grupo = f.usuario.groups.filter(name__in=PERFILES).values_list('name', flat=True).first()
        datos = {'id': f.pk, 'username': f.usuario.username, 'nombre': f.nombre, 'email': f.usuario.email, 'cargo': f.cargo_id,
                 'cargo_nombre': f.cargo.nombre, 'delegacion': f.delegacion_id, 'delegacion_nombre': f.delegacion.nombre if f.delegacion_id else None,
                 'perfil': grupo, 'roles': list(f.roles.values_list('nombre_rol', flat=True)), 'estado': f.estado,
                 'debe_cambiar_contrasena': f.debe_cambiar_contrasena}
        if getattr(f, 'contrasena_temporal', None):
            # Se muestra una sola vez, a quien creó o restableció la cuenta; no queda guardada ni en la auditoría.
            datos['contrasena_temporal'] = f.contrasena_temporal
        return datos


class FuncionarioPublicoSerializer(FuncionarioSerializer):
    """Para los demás perfiles: nombre, cargo y delegación. Sin usuario, correo, perfil, roles ni estado de la cuenta."""

    def to_representation(self, f):
        return {'id': f.pk, 'nombre': f.nombre, 'cargo_nombre': f.cargo.nombre,
                'delegacion_nombre': f.delegacion.nombre if f.delegacion_id else None, 'estado': f.estado}


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary='Listar funcionarios',
                       description='Administración y coordinación ven a todos; Delegado y Profesional, solo a los funcionarios activos de su delegación. '
                                   'El Administrador ve la cuenta completa; los demás, solo nombre, cargo y delegación.'),
    retrieve=extend_schema(tags=[TAG], summary='Ver un funcionario'),
    create=extend_schema(tags=[TAG], summary='Crear un funcionario con su cuenta',
                         description='Crea la cuenta con una contraseña temporal que se muestra una sola vez y que debe cambiarse en el primer ingreso.',
                         examples=[OpenApiExample('Funcionario nuevo', request_only=True, value={
                             'username': 'jperez', 'nombre': 'Juan Pérez', 'email': 'jperez@laserena.cl', 'cargo': 1, 'delegacion': 1,
                             'perfil': 'Profesional', 'roles': [4], 'estado': True})]),
    update=extend_schema(tags=[TAG], summary='Modificar un funcionario'),
    partial_update=extend_schema(tags=[TAG], summary='Modificar parcialmente un funcionario'),
    destroy=extend_schema(tags=[TAG], summary='Eliminar un funcionario', description='Si tiene registros, se desactiva su cuenta en vez de borrarla.'),
)
class FuncionarioViewSet(RecursoBase):
    queryset = Funcionario.objects.select_related('usuario', 'cargo', 'delegacion').prefetch_related('roles', 'usuario__groups')
    serializer_class = FuncionarioSerializer
    serializer_publico_class = FuncionarioPublicoSerializer
    entidad = 'Funcionario'
    search_fields = ['nombre', 'identificador_institucional', 'cargo__nombre', 'delegacion__nombre']
    ordering_fields = ['nombre']

    def get_queryset(self):
        # Igual que el filtro «Funcionario» del Tubo en la web: Delegado y Profesional ven a los funcionarios activos
        # de su delegación (y a sí mismos); administración y coordinación ven a todos.
        queryset = super().get_queryset()
        if not self.request.user.is_authenticated or puede_ver_todo(self.request.user):
            return queryset
        propio = funcionario_de(self.request.user)
        if propio is None:
            return queryset.none()
        visibles = Q(pk=propio.pk)
        if propio.delegacion_id:
            visibles |= Q(delegacion_id=propio.delegacion_id, estado=True)
        return queryset.filter(visibles)

    @staticmethod
    def _estado(funcionario):
        # La auditoría no guarda contraseñas ni la contraseña temporal.
        return {'nombre': funcionario.nombre, 'usuario': funcionario.usuario.username, 'cargo': funcionario.cargo_id,
                'delegacion': funcionario.delegacion_id, 'estado': funcionario.estado}

    def destroy(self, request, *args, **kwargs):
        funcionario = self.get_object()
        if funcionario.usuario_id == request.user.pk:
            return Response({'detalle': 'No puedes eliminar tu propia cuenta.'}, status=status.HTTP_400_BAD_REQUEST)
        nombre, usuario = funcionario.nombre, funcionario.usuario
        try:
            with transaction.atomic():
                Auditoria.registrar_evento(request.user, 'eliminar', 'Funcionario', funcionario.pk, self._estado(funcionario))
                funcionario.delete()
                usuario.delete()
        except ProtectedError:
            with transaction.atomic():
                funcionario.estado = False
                funcionario.save(update_fields=['estado'])
                usuario.is_active = False
                usuario.save(update_fields=['is_active'])
                Auditoria.registrar_evento(request.user, 'desactivar', 'Funcionario', funcionario.pk, {'estado': True}, {'estado': False})
            return Response({'detalle': f'«{nombre}» tiene registros asociados: su cuenta quedó desactivada.'}, status=status.HTTP_200_OK)
        return Response({'detalle': f'«{nombre}» eliminado correctamente.'}, status=status.HTTP_200_OK)


# ---------------------------------------------------------------- Mantenedor 2: Períodos
class PeriodoSerializer(ValidacionDelModeloMixin, serializers.ModelSerializer):
    class Meta:
        model = Periodo
        fields = ['id', 'nombre', 'fecha_inicio', 'fecha_termino', 'estado', 'umbral_minimo', 'dias_computables', 'version_parametros']
        read_only_fields = ['dias_computables', 'version_parametros']


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary='Listar períodos de medición'),
    retrieve=extend_schema(tags=[TAG], summary='Ver un período'),
    create=extend_schema(tags=[TAG], summary='Crear un período', examples=[OpenApiExample('Período nuevo', request_only=True, value={
        'nombre': 'Enero-Marzo 2027', 'fecha_inicio': '2027-01-01', 'fecha_termino': '2027-03-31', 'estado': 'borrador', 'umbral_minimo': '80.00'})]),
    update=extend_schema(tags=[TAG], summary='Modificar un período', description='Un período cerrado no se modifica (RN-013).'),
    partial_update=extend_schema(tags=[TAG], summary='Modificar parcialmente un período', examples=[OpenApiExample(
        'Abrir el período', request_only=True, value={'estado': 'abierto'})]),
    destroy=extend_schema(tags=[TAG], summary='Eliminar un período', description='No se elimina si tiene ítems, metas o ausencias.'),
)
class PeriodoViewSet(RecursoBase):
    queryset = Periodo.objects.all()
    serializer_class = PeriodoSerializer
    entidad = 'Período'
    search_fields = ['nombre']
    ordering_fields = ['fecha_inicio', 'nombre']

    def motivo_no_eliminable(self, periodo):
        if periodo.estado == 'cerrado':
            return f'El período «{periodo.nombre}» está cerrado y se conserva como historial.'
        return None


# ---------------------------------------------------------------- Transacción: Ausencias
class AusenciaSerializer(ValidacionDelModeloMixin, serializers.ModelSerializer):
    funcionario_nombre = serializers.CharField(source='funcionario.nombre', read_only=True)
    periodo_nombre = serializers.CharField(source='periodo.nombre', read_only=True)
    registrada_por = serializers.CharField(source='registrada_por.nombre', read_only=True)

    class Meta:
        model = Ausencia
        fields = ['id', 'funcionario', 'funcionario_nombre', 'periodo', 'periodo_nombre', 'tipo', 'desde', 'hasta', 'observacion', 'registrada_por']


class AusenciaPublicaSerializer(AusenciaSerializer):
    """El tipo de ausencia (por ejemplo, una licencia médica) y su observación son datos sensibles del funcionario:
    se reciben al registrar, pero en las respuestas solo los ve el Administrador. Los demás ven las fechas."""

    class Meta(AusenciaSerializer.Meta):
        extra_kwargs = {'tipo': {'write_only': True}, 'observacion': {'write_only': True}}


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary='Consultar ausencias', description='Profesional: solo las suyas. Delegado: las de su delegación.'),
    retrieve=extend_schema(tags=[TAG], summary='Ver una ausencia'),
    create=extend_schema(tags=[TAG], summary='Registrar una ausencia (transacción)',
                         description='Guarda la ausencia, recalcula las metas del funcionario en el período y audita, en una sola transacción.',
                         examples=[OpenApiExample('Ausencia nueva', request_only=True, value={
                             'funcionario': 3, 'periodo': 1, 'tipo': 'vacaciones', 'desde': '2026-12-01', 'hasta': '2026-12-05', 'observacion': ''})]),
    update=extend_schema(tags=[TAG], summary='Modificar una ausencia', description='Vuelve a recalcular las metas del funcionario.'),
    partial_update=extend_schema(tags=[TAG], summary='Modificar parcialmente una ausencia'),
    destroy=extend_schema(tags=[TAG], summary='Eliminar una ausencia', description='Recalcula las metas del funcionario. No se elimina si el período está cerrado.'),
)
class AusenciaViewSet(AlcancePorDelegacionMixin, RecursoBase):
    queryset = Ausencia.objects.select_related('funcionario', 'periodo', 'registrada_por').order_by('-desde', 'pk')
    serializer_class = AusenciaSerializer
    serializer_publico_class = AusenciaPublicaSerializer
    campo_delegacion = 'funcionario__delegacion'
    entidad = 'Ausencia'
    search_fields = ['funcionario__nombre', 'periodo__nombre']
    ordering_fields = ['desde', 'hasta']

    def get_queryset(self):
        queryset = super().get_queryset()
        if not self.request.user.has_perm('delegaciones_app.view_ausencia'):
            # Perfil Profesional: solo sus propias ausencias.
            return queryset.filter(funcionario__usuario=self.request.user)
        return queryset

    def datos_extra(self):
        extra = super().datos_extra()
        if self.action == 'create':
            funcionario = funcionario_de(self.request.user)
            if funcionario is None:
                raise PermissionDenied('Tu cuenta no tiene un funcionario asociado.')
            extra['registrada_por'] = funcionario
        return extra

    def nombre_de(self, ausencia):
        return f'Ausencia de {ausencia.funcionario} del {ausencia.desde:%d-%m-%Y} al {ausencia.hasta:%d-%m-%Y}'

    def motivo_no_eliminable(self, ausencia):
        return 'El período está cerrado: la ausencia se conserva.' if ausencia.periodo.estado == 'cerrado' else None
