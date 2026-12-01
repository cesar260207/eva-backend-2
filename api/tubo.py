"""INTEGRANTE 2 · Mantenedores Vecinos y Organizaciones; transacción Tareas del tubo de trabajo.

Problema del negocio: la delegación se compromete con un vecino o una organización comunitaria a resolver una
solicitud (luminarias, poda, ayuda social). Cada tarea recibe un folio, un responsable, un plazo y un historial de
estados. Crear la tarea o cambiar su estado guarda la tarea, una línea del historial, recalcula el avance de la
delegación y audita, todo en una sola transacción.

Endpoints:
    /api/v1/vecinos/          GET, POST        /api/v1/vecinos/{id}/          GET, PUT, PATCH, DELETE
    /api/v1/organizaciones/   GET, POST        /api/v1/organizaciones/{id}/   GET, PUT, PATCH, DELETE
    /api/v1/tareas/           GET, POST        /api/v1/tareas/{id}/           GET, PUT, PATCH, DELETE
"""
from django.db import transaction
from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from delegaciones_app.models import Compromiso, Organizacion, Vecino
from delegaciones_app.permisos import funcionario_de, puede_ver_todo
from delegaciones_app.views import MENSAJE_SOLO_RESPONSABLE, MENSAJE_TAREA_CERRADA, _compromisos_autorizados, _editor_de_compromisos

from .base import AlcancePorDelegacionMixin, RecursoBase, ValidacionDelModeloMixin

TAG = 'Integrante 2 · Tubo de trabajo'


# ---------------------------------------------------------------- Mantenedor 1: Vecinos
class VecinoSerializer(ValidacionDelModeloMixin, serializers.ModelSerializer):
    territorio_nombre = serializers.CharField(source='territorio.nombre', read_only=True)

    class Meta:
        model = Vecino
        fields = ['id', 'rut', 'nombres', 'apellidos', 'telefono', 'email', 'direccion', 'territorio', 'territorio_nombre', 'activo', 'fecha_registro']
        read_only_fields = ['fecha_registro']


class VecinoPublicoSerializer(VecinoSerializer):
    """RUT, teléfono, correo y dirección son datos personales: se reciben al registrar, pero solo el
    Administrador los ve en las respuestas."""

    class Meta(VecinoSerializer.Meta):
        extra_kwargs = {campo: {'write_only': True} for campo in ('rut', 'telefono', 'email', 'direccion')}


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary='Listar vecinos', description='Cada perfil ve los vecinos de su delegación; ?buscar= por nombre.'),
    retrieve=extend_schema(tags=[TAG], summary='Ver un vecino'),
    create=extend_schema(tags=[TAG], summary='Registrar un vecino', description='El RUT se valida con su dígito verificador.',
                         examples=[OpenApiExample('Vecino nuevo', request_only=True, value={
                             'rut': '12.345.678-5', 'nombres': 'María', 'apellidos': 'Pérez Rojas', 'telefono': '+56 9 1234 5678',
                             'email': 'maria@example.com', 'direccion': 'Pasaje Los Aromos 123', 'territorio': 1, 'activo': True})]),
    update=extend_schema(tags=[TAG], summary='Modificar un vecino'),
    partial_update=extend_schema(tags=[TAG], summary='Modificar parcialmente un vecino'),
    destroy=extend_schema(tags=[TAG], summary='Eliminar un vecino', description='Si tiene tareas o membresías, queda desactivado.'),
)
class VecinoViewSet(AlcancePorDelegacionMixin, RecursoBase):
    queryset = Vecino.objects.select_related('territorio__delegacion')
    serializer_class = VecinoSerializer
    serializer_publico_class = VecinoPublicoSerializer
    campo_delegacion = 'territorio__delegacion'
    entidad = 'Vecino'
    campo_baja = 'activo'
    search_fields = ['nombres', 'apellidos']
    ordering_fields = ['apellidos', 'nombres', 'fecha_registro']


# ---------------------------------------------------------------- Mantenedor 2: Organizaciones
class OrganizacionSerializer(ValidacionDelModeloMixin, serializers.ModelSerializer):
    delegacion_nombre = serializers.CharField(source='delegacion.nombre', read_only=True, default=None)

    class Meta:
        model = Organizacion
        fields = ['id', 'nombre', 'tipo', 'personalidad_juridica', 'numero_registro', 'domicilio', 'territorio', 'unidad_territorial',
                  'delegacion', 'delegacion_nombre', 'socios_activos', 'fecha_constitucion', 'fecha_inscripcion', 'verificada',
                  'observaciones', 'activa']


class OrganizacionPublicaSerializer(OrganizacionSerializer):
    """El domicilio registrado suele ser la casa de un dirigente, y las observaciones son internas."""

    class Meta(OrganizacionSerializer.Meta):
        extra_kwargs = {'domicilio': {'write_only': True}, 'observaciones': {'write_only': True}}


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary='Listar organizaciones comunitarias'),
    retrieve=extend_schema(tags=[TAG], summary='Ver una organización'),
    create=extend_schema(tags=[TAG], summary='Registrar una organización', examples=[OpenApiExample('Organización nueva', request_only=True, value={
        'nombre': 'Junta de Vecinos Villa El Sol', 'tipo': 'junta_vecinos', 'personalidad_juridica': '1234', 'domicilio': 'Calle 1 #100',
        'territorio': 'Las Compañías', 'delegacion': 1, 'socios_activos': 45, 'activa': True})]),
    update=extend_schema(tags=[TAG], summary='Modificar una organización'),
    partial_update=extend_schema(tags=[TAG], summary='Modificar parcialmente una organización'),
    destroy=extend_schema(tags=[TAG], summary='Eliminar una organización', description='Si tiene tareas, actividades o socios, queda desactivada.'),
)
class OrganizacionViewSet(AlcancePorDelegacionMixin, RecursoBase):
    queryset = Organizacion.objects.select_related('delegacion')
    serializer_class = OrganizacionSerializer
    serializer_publico_class = OrganizacionPublicaSerializer
    entidad = 'Organización'
    campo_baja = 'activa'
    search_fields = ['nombre', 'tipo', 'territorio']
    ordering_fields = ['nombre', 'socios_activos']

    def update(self, request, *args, **kwargs):
        # Igual que en la web: el Delegado solo marca el registro como verificado; el resto lo mantiene coordinación.
        if not puede_ver_todo(request.user) and set(request.data) - {'verificada'}:
            raise PermissionDenied('Tu perfil solo puede cambiar el campo «verificada» de una organización.')
        return super().update(request, *args, **kwargs)


# ---------------------------------------------------------------- Transacción: Tareas del tubo de trabajo
class TareaSerializer(ValidacionDelModeloMixin, serializers.ModelSerializer):
    responsable = serializers.CharField(source='funcionario_responsable.nombre', read_only=True)
    vecino_nombre = serializers.CharField(source='vecino.nombre_completo', read_only=True, default=None)
    organizacion_nombre = serializers.CharField(source='organizacion.nombre', read_only=True, default=None)
    vencida = serializers.BooleanField(source='vencido', read_only=True)
    historial = serializers.SerializerMethodField()
    # Observación del cambio de estado; queda en el historial de la tarea.
    observacion_estado = serializers.CharField(write_only=True, required=False, allow_blank=True)
    campos_excluidos_de_validacion = ('folio',)

    class Meta:
        model = Compromiso
        fields = ['id', 'folio', 'tipo', 'delegacion', 'funcionario_responsable', 'responsable', 'vecino', 'vecino_nombre', 'organizacion',
                  'organizacion_nombre', 'origen', 'solicitante', 'solicitante_rut', 'solicitante_telefono', 'territorio', 'eje', 'descripcion',
                  'fecha_ingreso', 'fecha_comprometida', 'estado', 'vencida', 'observacion', 'observacion_estado', 'historial']
        read_only_fields = ['folio']
        extra_kwargs = {'delegacion': {'required': False}, 'funcionario_responsable': {'required': False}, 'solicitante': {'required': False}}

    def get_historial(self, tarea) -> list[dict]:
        return [{'fecha': h.fecha, 'autor': str(h.autor), 'estado_anterior': h.estado_anterior, 'estado_nuevo': h.estado_nuevo,
                 'observacion': h.observacion} for h in tarea.historial.all()] if tarea.pk else []

    def validate(self, attrs):
        attrs.pop('observacion_estado', None)
        nuevo_estado = attrs.get('estado')
        if self.instance is None and nuevo_estado not in (None, 'ingresado'):
            raise serializers.ValidationError({'estado': 'Una tarea nueva parte en estado «ingresado».'})
        if self.instance is not None and nuevo_estado and nuevo_estado != self.instance.estado:
            try:
                self.instance.validar_transicion(nuevo_estado)
            except Exception as error:  # noqa: BLE001 - ValidationError de Django con el motivo
                raise serializers.ValidationError({'estado': getattr(error, 'messages', [str(error)])})
        vecino = attrs.get('vecino')
        if vecino:
            # Igual que la web: si se elige un vecino registrado, sus datos completan los del solicitante.
            attrs.setdefault('solicitante', vecino.nombre_completo)
            attrs.setdefault('solicitante_rut', vecino.rut)
            attrs.setdefault('solicitante_telefono', vecino.telefono)
        if self.instance is None and not attrs.get('solicitante'):
            raise serializers.ValidationError({'solicitante': 'Indica el vecino registrado o el nombre del solicitante.'})
        return super().validate(attrs)


class TareaPublicaSerializer(TareaSerializer):
    """RUT y teléfono del solicitante son datos personales: solo el Administrador los ve."""

    class Meta(TareaSerializer.Meta):
        extra_kwargs = {**TareaSerializer.Meta.extra_kwargs, 'solicitante_rut': {'write_only': True}, 'solicitante_telefono': {'write_only': True}}


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary='Consultar tareas del tubo', description='Filtra con ?buscar= por folio, solicitante o descripción.'),
    retrieve=extend_schema(tags=[TAG], summary='Ver una tarea con su historial'),
    create=extend_schema(tags=[TAG], summary='Crear una tarea (transacción)',
                         description='Genera el folio, crea la primera línea del historial, recalcula el avance de la delegación y audita.',
                         examples=[OpenApiExample('Tarea nueva', request_only=True, value={
                             'vecino': 1, 'organizacion': None, 'origen': 'externo', 'territorio': 'Las Compañías', 'eje': 'Gestión Social',
                             'descripcion': 'Reparar luminaria del pasaje.', 'fecha_comprometida': '2026-12-15'})]),
    update=extend_schema(tags=[TAG], summary='Modificar una tarea o cambiar su estado',
                         description='Estados: ingresado → pendiente → proceso → realizado. Cada cambio de estado agrega una línea al historial.',
                         examples=[OpenApiExample('Cambio de estado', request_only=True, value={'estado': 'proceso', 'observacion_estado': 'Cuadrilla asignada.'})]),
    partial_update=extend_schema(tags=[TAG], summary='Modificar parcialmente una tarea (por ejemplo, solo su estado)'),
    destroy=extend_schema(tags=[TAG], summary='Eliminar una tarea', description='Solo administración o coordinación. Una tarea vencida sin realizar no se elimina.'),
)
class TareaViewSet(RecursoBase):
    queryset = Compromiso.objects.none()
    serializer_class = TareaSerializer
    serializer_publico_class = TareaPublicaSerializer
    entidad = 'Compromiso'
    nombre_visible = 'tarea'
    search_fields = ['folio', 'solicitante', 'descripcion']
    ordering_fields = ['fecha_comprometida', 'fecha_ingreso', 'estado']

    def get_queryset(self):
        if not self.request.user.is_authenticated:
            return Compromiso.objects.none()
        return _compromisos_autorizados(self.request.user).prefetch_related('historial__autor').select_related('vecino', 'organizacion')

    def datos_extra(self):
        if self.action != 'create':
            return {}
        funcionario = funcionario_de(self.request.user)
        if funcionario is None:
            raise PermissionDenied('Tu cuenta no tiene un funcionario asociado.')
        datos = self.request.data if isinstance(self.request.data, dict) else {}
        extra = {}
        if not puede_ver_todo(self.request.user):
            # Delegado y Profesional crean tareas de su delegación y a su cargo (regla de la web).
            extra = {'delegacion': funcionario.delegacion, 'funcionario_responsable': funcionario}
        elif not datos.get('funcionario_responsable'):
            extra['funcionario_responsable'] = funcionario
        return extra

    def perform_create(self, serializer):
        with transaction.atomic():
            tarea = serializer.save()
            tarea.registrar_historial(funcionario_de(self.request.user), '', 'Creación de la tarea')
            self._auditar('crear', tarea)

    def update(self, request, *args, **kwargs):
        tarea = self.get_object()
        if not _editor_de_compromisos(request.user)(tarea):
            cerrada = tarea.estado == 'realizado'
            raise PermissionDenied(MENSAJE_TAREA_CERRADA if cerrada else MENSAJE_SOLO_RESPONSABLE)
        return super().update(request, *args, **kwargs)

    def perform_update(self, serializer):
        anterior = self._estado(serializer.instance)
        estado_anterior = serializer.instance.estado
        observacion = serializer.initial_data.get('observacion_estado') if isinstance(serializer.initial_data, dict) else None
        with transaction.atomic():
            tarea = serializer.save()
            if tarea.estado != estado_anterior:
                tarea.registrar_historial(funcionario_de(self.request.user), estado_anterior, observacion or None)
            self._auditar('editar', tarea, anterior)

    def motivo_no_eliminable(self, tarea):
        if not puede_ver_todo(self.request.user):
            raise PermissionDenied('Solo administración o coordinación puede eliminar tareas.')
        return tarea.motivo_no_eliminable()
