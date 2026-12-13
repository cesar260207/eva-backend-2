"""INTEGRANTE 1 · Mantenedores Catálogo e Ítems medibles; transacción Registro de actividades.

Problema del negocio: cada funcionario registra lo que hace en terreno. La actividad se clasifica con un elemento
del catálogo y suma a un ítem medible de su cargo en el período. Al registrarla, el sistema genera su código
verificador (EVD), evalúa si cuenta puntaje y deja el evento en la auditoría, todo en una sola transacción.

Endpoints:
    /api/v1/catalogo/        GET, POST         /api/v1/catalogo/{id}/       GET, PUT, PATCH, DELETE
    /api/v1/items/           GET, POST         /api/v1/items/{id}/          GET, PUT, PATCH, DELETE
    /api/v1/actividades/     GET, POST         /api/v1/actividades/{id}/    GET, PUT, PATCH, DELETE
"""
from django.db.models import Count, Q
from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from delegaciones_app.models import Actividad, Catalogo, Delegacion, ItemMedible, Organizacion
from delegaciones_app.permisos import funcionario_de, puede_ver_todo
from delegaciones_app.informes import filtrar_actividades
from delegaciones_app.views import MENSAJE_SOLO_AUTOR, _actividades_autorizadas, _bloqueo_actividad, _bloqueo_evidencia

from .base import OpcionesSegunPerfilMixin, RecursoBase, ValidacionDelModeloMixin

TAG = 'Actividades'


# ---------------------------------------------------------------- Mantenedor 1: Catálogo
class CatalogoSerializer(ValidacionDelModeloMixin, serializers.ModelSerializer):
    class Meta:
        model = Catalogo
        fields = ['id', 'codigo', 'nombre', 'tipo', 'subtipo', 'area', 'activo']


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary='Listar el catálogo', description='Filtra con ?buscar= por código, nombre o área.'),
    retrieve=extend_schema(tags=[TAG], summary='Ver un elemento del catálogo'),
    create=extend_schema(tags=[TAG], summary='Crear un elemento del catálogo', examples=[OpenApiExample(
        'Nuevo tipo de atención', request_only=True,
        value={'codigo': 'AT-099', 'nombre': 'Orientación previsional', 'tipo': 'atencion', 'area': 'Gestión Social', 'activo': True})]),
    update=extend_schema(tags=[TAG], summary='Modificar un elemento del catálogo'),
    partial_update=extend_schema(tags=[TAG], summary='Modificar parcialmente un elemento del catálogo'),
    destroy=extend_schema(tags=[TAG], summary='Eliminar un elemento del catálogo',
                          description='Si ya lo usan actividades, no se borra: queda desactivado.'),
)
class CatalogoViewSet(RecursoBase):
    queryset = Catalogo.objects.all()
    serializer_class = CatalogoSerializer
    entidad = 'Catálogo'
    campo_baja = 'activo'
    search_fields = ['codigo', 'nombre', 'area']
    ordering_fields = ['tipo', 'nombre', 'codigo']


# ---------------------------------------------------------------- Mantenedor 2: Ítems medibles
class ItemMedibleSerializer(ValidacionDelModeloMixin, serializers.ModelSerializer):
    periodo_nombre = serializers.CharField(source='periodo.nombre', read_only=True)
    cargo_nombre = serializers.CharField(source='cargo.nombre', read_only=True)

    class Meta:
        model = ItemMedible
        fields = ['id', 'nombre', 'servicio', 'cargo', 'cargo_nombre', 'periodo', 'periodo_nombre', 'ponderacion', 'tipo_calculo']


class ItemMediblePublicoSerializer(ItemMedibleSerializer):
    """Los perfiles operativos ven el ítem para registrar actividades, pero no su ponderación (peso en la evaluación
    del funcionario). La coordinación, que sí mantiene ítems, puede enviarla aunque la respuesta no la muestre."""

    class Meta(ItemMedibleSerializer.Meta):
        extra_kwargs = {'ponderacion': {'write_only': True}}


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary='Listar ítems medibles'),
    retrieve=extend_schema(tags=[TAG], summary='Ver un ítem medible'),
    create=extend_schema(tags=[TAG], summary='Crear un ítem medible', description='Las ponderaciones del cargo en el período no pueden superar 100 %.',
                         examples=[OpenApiExample('Ítem nuevo', request_only=True,
                                                  value={'nombre': 'Reuniones con dirigentes', 'cargo': 1, 'periodo': 1, 'ponderacion': '10.00', 'tipo_calculo': 'actividades'})]),
    update=extend_schema(tags=[TAG], summary='Modificar un ítem medible'),
    partial_update=extend_schema(tags=[TAG], summary='Modificar parcialmente un ítem medible'),
    destroy=extend_schema(tags=[TAG], summary='Eliminar un ítem medible', description='No se elimina si tiene actividades o metas.'),
)
class ItemMedibleViewSet(RecursoBase):
    queryset = ItemMedible.objects.select_related('cargo', 'periodo')
    serializer_class = ItemMedibleSerializer
    serializer_publico_class = ItemMediblePublicoSerializer
    entidad = 'Ítem medible'
    search_fields = ['nombre', 'servicio', 'cargo__nombre', 'periodo__nombre']
    ordering_fields = ['nombre', 'ponderacion']


# ---------------------------------------------------------------- Transacción: Registro de actividades
class ActividadSerializer(OpcionesSegunPerfilMixin, ValidacionDelModeloMixin, serializers.ModelSerializer):
    autor = serializers.CharField(source='funcionario_autor.nombre', read_only=True)
    delegacion_nombre = serializers.CharField(source='delegacion.nombre', read_only=True)
    item_nombre = serializers.CharField(source='item.nombre', read_only=True)
    catalogo_nombre = serializers.CharField(source='catalogo.nombre', read_only=True, default=None)
    folio_tubo = serializers.CharField(source='compromiso.folio', read_only=True, default=None)
    evidencias = serializers.SerializerMethodField()
    puede_subir_evidencia = serializers.SerializerMethodField()
    # El código EVD lo genera el sistema; se excluye de la validación porque aún no existe.
    campos_excluidos_de_validacion = ('codigo_verificador',)

    class Meta:
        model = Actividad
        fields = ['id', 'codigo_verificador', 'autor', 'delegacion', 'delegacion_nombre', 'item', 'item_nombre', 'catalogo',
                  'catalogo_nombre', 'fecha', 'lugar', 'solicitud_problema', 'accion', 'contacto_nombre', 'contacto_telefono',
                  'organizacion', 'tipo_accion', 'estado', 'cuenta_puntaje', 'motivo_sin_puntaje', 'creada', 'actualizada',
                  'folio_tubo', 'evidencias', 'puede_subir_evidencia']
        read_only_fields = ['codigo_verificador', 'estado', 'cuenta_puntaje', 'motivo_sin_puntaje', 'creada', 'actualizada']
        extra_kwargs = {'delegacion': {'required': False}}

    def opciones(self, funcionario, ve_todo):
        # Las mismas listas que ActividadForm en la web: el perfil local registra en su delegación, con ítems de su
        # cargo en períodos abiertos y organizaciones de su delegación.
        if ve_todo:
            return {
                'delegacion': Delegacion.objects.filter(estado=True),
                'item': ItemMedible.objects.filter(periodo__estado='abierto'),
                'organizacion': Organizacion.objects.filter(activa=True),
            }
        return {
            'delegacion': Delegacion.objects.filter(Q(estado=True) & self.de_su_delegacion(funcionario, 'pk')),
            'item': ItemMedible.objects.filter(periodo__estado='abierto', cargo_id=getattr(funcionario, 'cargo_id', None)),
            'organizacion': Organizacion.objects.filter(Q(activa=True) & self.de_su_delegacion(funcionario)),
        }

    def get_evidencias(self, actividad) -> int:
        total = getattr(actividad, 'total_evidencias', None)
        return total if total is not None else actividad.evidencias.count()

    def get_puede_subir_evidencia(self, actividad) -> bool:
        # Mismo criterio que el botón «Subir evidencia» de la web: solo el autor, y nunca aprobada ni de período cerrado.
        request = self.context.get('request')
        if not request:
            return False
        # El funcionario se busca una sola vez por respuesta, no una vez por cada actividad del listado.
        if '_funcionario' not in self.context:
            self.context['_funcionario'] = funcionario_de(request.user)
        return _bloqueo_evidencia(self.context['_funcionario'], actividad) is None

    def validate_catalogo(self, catalogo):
        if catalogo and not catalogo.activo:
            raise serializers.ValidationError('El elemento del catálogo está desactivado.')
        return catalogo


class ActividadPublicaSerializer(ActividadSerializer):
    """Los perfiles que no son Administrador pueden enviar el contacto de la persona atendida, pero la respuesta
    no lo muestra: nombre y teléfono de un vecino son datos personales (Ley 19.628)."""

    class Meta(ActividadSerializer.Meta):
        extra_kwargs = {'delegacion': {'required': False}, 'contacto_nombre': {'write_only': True}, 'contacto_telefono': {'write_only': True}}


EJEMPLO_ACTIVIDAD = {
    'item': 1, 'catalogo': 1, 'fecha': '2026-11-30T10:30:00-03:00', 'lugar': 'Sede junta de vecinos Las Compañías',
    'solicitud_problema': 'Vecinos solicitan reparación de luminarias.', 'accion': 'Se levanta la solicitud y se deriva a Alumbrado.',
    'contacto_nombre': 'María Pérez', 'contacto_telefono': '+56 9 1234 5678',
}


@extend_schema_view(
    list=extend_schema(tags=[TAG], summary='Consultar actividades', description='Cada perfil ve solo las actividades de su alcance.'),
    retrieve=extend_schema(tags=[TAG], summary='Ver una actividad'),
    create=extend_schema(tags=[TAG], summary='Registrar una actividad (transacción)',
                         description='Genera el código EVD, evalúa el puntaje y audita, en una sola transacción. El autor es el usuario del token.',
                         examples=[OpenApiExample('Actividad nueva', request_only=True, value=EJEMPLO_ACTIVIDAD)]),
    update=extend_schema(tags=[TAG], summary='Modificar una actividad', description='Solo el autor o la coordinación, y nunca una actividad aprobada.'),
    partial_update=extend_schema(tags=[TAG], summary='Modificar parcialmente una actividad'),
    destroy=extend_schema(tags=[TAG], summary='Eliminar una actividad', description='Requiere el permiso delete_actividad (Coordinador o Administrador).'),
)
class ActividadViewSet(RecursoBase):
    queryset = Actividad.objects.none()
    serializer_class = ActividadSerializer
    serializer_publico_class = ActividadPublicaSerializer
    entidad = 'Actividad'
    search_fields = ['codigo_verificador', 'solicitud_problema', 'accion', 'lugar']
    ordering_fields = ['fecha', 'creada', 'estado']

    def get_queryset(self):
        # Mismo alcance que la web: coordinación ve todo; los demás, su delegación.
        if not self.request.user.is_authenticated:
            return Actividad.objects.none()
        actividades = _actividades_autorizadas(self.request.user).select_related('compromiso')
        if self.action != 'list':
            return actividades
        # Filtros del listado (los mismos de la web): ?delegacion=, ?estado=, ?periodo=, ?desde= y ?hasta= (AAAA-MM-DD);
        # ?mias=1 deja solo las que registró quien usa el token. Se aplican dentro del alcance, nunca lo amplían.
        actividades = filtrar_actividades(actividades, {clave: self.request.query_params.get(clave)
                                                        for clave in ('delegacion', 'estado', 'periodo', 'desde', 'hasta')})
        if self.request.query_params.get('mias') in ('1', 'true'):
            funcionario = funcionario_de(self.request.user)
            actividades = actividades.filter(funcionario_autor=funcionario) if funcionario else actividades.none()
        return actividades.annotate(total_evidencias=Count('evidencias', distinct=True))

    def datos_extra(self):
        if self.action != 'create':
            return {}
        funcionario = funcionario_de(self.request.user)
        if funcionario is None:
            raise serializers.ValidationError({'detalle': 'Tu cuenta no tiene un funcionario asociado.'})
        extra = {'funcionario_autor': funcionario}
        delegacion = self.request.data.get('delegacion') if isinstance(self.request.data, dict) else None
        if not (puede_ver_todo(self.request.user) and delegacion):
            # Profesional y Delegado registran siempre en su propia delegación.
            if not funcionario.delegacion_id:
                raise serializers.ValidationError({'delegacion': 'Indica la delegación de la actividad.'})
            extra['delegacion'] = funcionario.delegacion
        return extra

    def update(self, request, *args, **kwargs):
        # Antes de validar: una actividad aprobada, de un período cerrado o ajena no se modifica (regla de la web).
        motivo = self.motivo_no_eliminable(self.get_object())
        if motivo == MENSAJE_SOLO_AUTOR:
            raise PermissionDenied(motivo)
        if motivo:
            raise serializers.ValidationError({'detalle': motivo})
        return super().update(request, *args, **kwargs)

    def motivo_no_eliminable(self, instancia):
        return _bloqueo_actividad(funcionario_de(self.request.user), instancia, puede_ver_todo(self.request.user))
