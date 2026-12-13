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
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import permissions, serializers
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from delegaciones_app.forms import PlazoTareaForm
from delegaciones_app.models import Auditoria, Compromiso, Delegacion, Funcionario, Organizacion, Vecino
from delegaciones_app.permisos import PERFIL_DELEGADO, funcionario_de, perfil_de, puede_confirmar_tarea, puede_crear_tarea, puede_ver_todo
from delegaciones_app.tubo import AVISO_SIN_ITEM, item_tubo_para
from delegaciones_app.views import (
    MENSAJE_CONFIRMA_DELEGADO, MENSAJE_SOLO_RESPONSABLE, MENSAJE_TAREA_CERRADA, _compromisos_autorizados, _editor_de_compromisos,
    _puede_cambiar_plazo,
)

from .base import AlcancePorDelegacionMixin, OpcionesSegunPerfilMixin, RecursoBase, ValidacionDelModeloMixin

TAG = 'Tubo de trabajo'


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
class TareaSerializer(OpcionesSegunPerfilMixin, ValidacionDelModeloMixin, serializers.ModelSerializer):
    responsable = serializers.CharField(source='funcionario_responsable.nombre', read_only=True)
    vecino_nombre = serializers.CharField(source='vecino.nombre_completo', read_only=True, default=None)
    organizacion_nombre = serializers.CharField(source='organizacion.nombre', read_only=True, default=None)
    vencida = serializers.BooleanField(source='vencido', read_only=True)
    historial = serializers.SerializerMethodField()
    # Observación del cambio de estado; queda en el historial de la tarea.
    observacion_estado = serializers.CharField(write_only=True, required=False, allow_blank=True)
    # Motivo de un cambio de plazo (obligatorio para el Delegado, igual que en la ficha de la tarea en la web).
    motivo_plazo = serializers.CharField(write_only=True, required=False, allow_blank=True, max_length=500)
    campos_excluidos_de_validacion = ('folio',)

    class Meta:
        model = Compromiso
        fields = ['id', 'folio', 'tipo', 'delegacion', 'funcionario_responsable', 'responsable', 'vecino', 'vecino_nombre', 'organizacion',
                  'organizacion_nombre', 'origen', 'solicitante', 'solicitante_rut', 'solicitante_telefono', 'territorio', 'eje', 'descripcion',
                  'fecha_ingreso', 'fecha_comprometida', 'estado', 'vencida', 'observacion', 'observacion_estado', 'motivo_plazo', 'historial']
        read_only_fields = ['folio']
        extra_kwargs = {'delegacion': {'required': False}, 'funcionario_responsable': {'required': False}, 'solicitante': {'required': False}}

    def get_historial(self, tarea) -> list[dict]:
        return [{'fecha': h.fecha, 'autor': str(h.autor), 'estado_anterior': h.estado_anterior, 'estado_nuevo': h.estado_nuevo,
                 'observacion': h.observacion} for h in tarea.historial.all()] if tarea.pk else []

    def opciones(self, funcionario, ve_todo):
        # Las mismas listas que CompromisoForm en la web: Delegado y Profesional eligen solo su delegación, se asignan
        # la tarea a sí mismos y vinculan vecinos y organizaciones de su delegación. La coordinación elige entre todos.
        if ve_todo:
            return {
                'delegacion': Delegacion.objects.filter(estado=True),
                'funcionario_responsable': Funcionario.objects.filter(estado=True),
                'vecino': Vecino.objects.filter(activo=True),
                'organizacion': Organizacion.objects.filter(activa=True),
            }
        return {
            'delegacion': Delegacion.objects.filter(Q(estado=True) & self.de_su_delegacion(funcionario, 'pk')),
            'funcionario_responsable': Funcionario.objects.filter(pk=funcionario.pk if funcionario else None),
            'vecino': Vecino.objects.filter(Q(activo=True) & self.de_su_delegacion(funcionario, 'territorio__delegacion_id')),
            'organizacion': Organizacion.objects.filter(Q(activa=True) & self.de_su_delegacion(funcionario)),
        }

    def validate(self, attrs):
        attrs.pop('observacion_estado', None)
        motivo_plazo = (attrs.pop('motivo_plazo', '') or '').strip()
        usuario = self.context['request'].user
        nuevo_estado = attrs.get('estado')
        # Mismas reglas que la web (PR #27): la tarea la confirma como «Realizada» el Delegado o la coordinación, no el
        # Profesional que la ejecuta; el plazo no nace vencido y, una vez creada la tarea, solo lo mueven el Delegado
        # (con motivo, que queda en el historial) o la coordinación.
        if nuevo_estado == 'realizado' and (self.instance is None or self.instance.estado != 'realizado') and not puede_confirmar_tarea(usuario):
            raise PermissionDenied(MENSAJE_CONFIRMA_DELEGADO)
        plazo = attrs.get('fecha_comprometida')
        cambia_plazo = plazo is not None and (self.instance is None or plazo != self.instance.fecha_comprometida)
        if cambia_plazo and plazo < timezone.localdate():
            raise serializers.ValidationError({'fecha_comprometida': 'El plazo no puede ser anterior a hoy.'})
        if cambia_plazo and self.instance is not None:
            if not puede_confirmar_tarea(usuario):
                raise PermissionDenied('El plazo lo cambia el Delegado de tu delegación o la coordinación (POST /api/v1/tareas/{id}/plazo/).')
            if perfil_de(usuario) == PERFIL_DELEGADO and not motivo_plazo:
                raise serializers.ValidationError({'motivo_plazo': 'Indica el motivo del cambio de plazo; queda en el historial de la tarea.'})
        self.cambio_de_plazo = (self.instance.fecha_comprometida, plazo, motivo_plazo) if cambia_plazo and self.instance is not None else None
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
        attrs = super().validate(attrs)
        tarea = self._instancia_validada
        if self.instance is None and (tarea.tipo or 'solicitud') == 'solicitud' and tarea.item_id is None and tarea.delegacion_id:
            # Igual que la web (DEF-14): la tarea nueva recibe el ítem «tubo» de su período; sin ítem no suma al porcentaje.
            tarea.item = item_tubo_para(tarea.delegacion, timezone.localdate(), tarea.funcionario_responsable)
        return attrs


class ConfirmarTareaSerializer(serializers.Serializer):
    observacion = serializers.CharField(required=False, allow_blank=True, max_length=500)


class PlazoTareaSerializer(serializers.Serializer):
    """Solo para la documentación: la validación la hace PlazoTareaForm, el mismo formulario de la web."""
    fecha_comprometida = serializers.DateField()
    motivo = serializers.CharField(max_length=500)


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
        tareas = _compromisos_autorizados(self.request.user).prefetch_related('historial__autor').select_related('vecino', 'organizacion')
        if self.action != 'list':
            return tareas
        # ?mias=1: tareas a cargo de quien usa el token (su Tubo personal). ?estado=: ingresado, pendiente, proceso o realizado.
        if self.request.query_params.get('mias') in ('1', 'true'):
            funcionario = funcionario_de(self.request.user)
            tareas = tareas.filter(funcionario_responsable=funcionario) if funcionario else tareas.none()
        if self.request.query_params.get('estado') in dict(Compromiso.ESTADOS):
            tareas = tareas.filter(estado=self.request.query_params['estado'])
        return tareas

    def datos_extra(self):
        if self.action != 'create':
            return {}
        funcionario = funcionario_de(self.request.user)
        if funcionario is None:
            raise PermissionDenied('Tu cuenta no tiene un funcionario asociado.')
        if not puede_crear_tarea(self.request.user):
            raise PermissionDenied('Tu perfil no puede crear tareas del Tubo.')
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
        self._tarea_creada = tarea

    def create(self, request, *args, **kwargs):
        respuesta = super().create(request, *args, **kwargs)
        tarea = getattr(self, '_tarea_creada', None)
        if tarea is not None and tarea.tipo == 'solicitud' and tarea.item_id is None:
            respuesta.data['aviso'] = AVISO_SIN_ITEM
        return respuesta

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
            autor = funcionario_de(self.request.user)
            if tarea.estado != estado_anterior:
                tarea.registrar_historial(autor, estado_anterior, observacion or None)
            cambio = getattr(serializer, 'cambio_de_plazo', None)
            if cambio:
                antes, despues, motivo = cambio
                texto = f'Plazo cambiado del {antes:%d-%m-%Y} al {despues:%d-%m-%Y}' + (f': {motivo}' if motivo else '')
                tarea.registrar_historial(autor, tarea.estado, texto)
            self._auditar('editar', tarea, anterior)

    # ---------- acciones del Delegado y la coordinación (las mismas de la ficha de la tarea en la web)
    def get_permissions(self):
        # Confirmar y cambiar el plazo no dependen del permiso «modificar tarea» del perfil: el Delegado los hace también
        # en tareas de otros responsables de su delegación. Cada acción revisa su propia regla (puede_confirmar_tarea).
        if self.action in ('confirmar', 'plazo'):
            return [permissions.IsAuthenticated()]
        return super().get_permissions()

    @extend_schema(
        tags=[TAG], summary='Confirmar una tarea como «Realizada»', request=ConfirmarTareaSerializer, responses=TareaSerializer,
        description='Solo el Delegado (en su delegación) y la coordinación. Agrega una línea al historial y queda en la auditoría.',
        examples=[OpenApiExample('Confirmar', request_only=True, value={'observacion': 'Revisado en terreno.'})],
    )
    @action(detail=True, methods=['post'])
    def confirmar(self, request, pk=None):
        tarea = self.get_object()
        if not puede_confirmar_tarea(request.user):
            raise PermissionDenied(MENSAJE_CONFIRMA_DELEGADO)
        funcionario = funcionario_de(request.user)
        if funcionario is None:
            raise PermissionDenied('Tu cuenta no tiene un funcionario asociado.')
        datos = ConfirmarTareaSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        observacion = datos.validated_data.get('observacion', '').strip()
        anterior = tarea.estado
        try:
            with transaction.atomic():
                tarea.set_estado('realizado', funcionario, observacion or None)
                nuevo = {'estado': 'realizado', 'observacion': observacion} if observacion else 'realizado'
                Auditoria.registrar_evento(request.user, 'cambio_estado', 'Compromiso', tarea.folio, anterior, nuevo)
        except DjangoValidationError as error:
            raise serializers.ValidationError({'estado': error.messages})
        return Response({'detalle': f'La tarea {tarea.folio} quedó Realizada.', 'datos': self._representar(tarea)})

    @extend_schema(
        tags=[TAG], summary='Cambiar el plazo de una tarea', request=PlazoTareaSerializer, responses=TareaSerializer,
        description='Solo el Delegado (en su delegación) y la coordinación, con motivo. El plazo no puede ser anterior a hoy. '
                    'El cambio queda en el historial de la tarea y en la auditoría.',
        examples=[OpenApiExample('Nuevo plazo', request_only=True, value={'fecha_comprometida': '2026-12-30', 'motivo': 'Falta material.'})],
    )
    @action(detail=True, methods=['post'])
    def plazo(self, request, pk=None):
        tarea = self.get_object()
        if not _puede_cambiar_plazo(request.user, tarea):
            mensaje = MENSAJE_TAREA_CERRADA if tarea.estado == 'realizado' and puede_confirmar_tarea(request.user) else \
                'El plazo de una tarea abierta lo cambia el Delegado de la delegación o la coordinación.'
            raise PermissionDenied(mensaje)
        funcionario = funcionario_de(request.user)
        if funcionario is None:
            raise PermissionDenied('Tu cuenta no tiene un funcionario asociado.')
        datos = request.data if isinstance(request.data, dict) else {}
        form = PlazoTareaForm({'fecha_comprometida': datos.get('fecha_comprometida'), 'motivo': datos.get('motivo')})
        if not form.is_valid():
            raise serializers.ValidationError({campo: [e['message'] for e in errores] for campo, errores in form.errors.get_json_data().items()})
        anterior, nuevo = tarea.fecha_comprometida, form.cleaned_data['fecha_comprometida']
        with transaction.atomic():
            tarea.fecha_comprometida = nuevo
            tarea.save(update_fields=['fecha_comprometida'])
            tarea.registrar_historial(funcionario, tarea.estado, f'Plazo cambiado del {anterior:%d-%m-%Y} al {nuevo:%d-%m-%Y}: {form.cleaned_data["motivo"]}')
            Auditoria.registrar_evento(request.user, 'cambiar_plazo', 'Compromiso', tarea.folio, anterior.isoformat(), nuevo.isoformat())
        return Response({'detalle': f'El plazo de la tarea {tarea.folio} quedó para el {nuevo:%d-%m-%Y}.', 'datos': self._representar(tarea)})

    def _representar(self, tarea):
        # Sin get_serializer: en un POST armaría datos_extra(), que es de la creación de tareas.
        tarea = self.get_queryset().get(pk=tarea.pk)
        return self.get_serializer_class()(tarea, context={'request': self.request}).data

    def motivo_no_eliminable(self, tarea):
        if not puede_ver_todo(self.request.user):
            raise PermissionDenied('Solo administración o coordinación puede eliminar tareas.')
        return tarea.motivo_no_eliminable()
