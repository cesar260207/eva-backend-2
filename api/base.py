"""Piezas comunes de la API, que usan los cuatro integrantes.

- `es_administrador`: decide qué serializer recibe cada perfil (protección de datos sensibles).
- `PermisosDelPerfil`: cada operación exige el permiso de Django del perfil (los mismos de la web).
- `ValidacionDelModeloMixin`: el serializer valida con las reglas del modelo (`clean`), igual que la web.
- `RecursoBase`: ViewSet con serializer por perfil, auditoría y transacción atómica en cada escritura.
"""
import copy

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models, transaction
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.forms.models import model_to_dict
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from delegaciones_app.models import Auditoria
from delegaciones_app.permisos import PERFIL_ADMINISTRADOR, puede_ver_todo, funcionario_de


def es_administrador(user):
    """Perfil Administrador de la Evaluación 3 (grupo de Django). Solo él ve los campos sensibles."""
    return bool(user and user.is_authenticated and (user.is_superuser or user.groups.filter(name=PERFIL_ADMINISTRADOR).exists()))


class PermisosDelPerfil(permissions.DjangoModelPermissions):
    """GET exige estar autenticado; POST, PUT, PATCH y DELETE exigen el permiso add, change o delete del modelo
    según el perfil (grupo) del usuario. Son los mismos permisos que usa la aplicación web, así que un Profesional
    no puede hacer por la API lo que tampoco puede hacer en pantalla."""


def errores_de_django(error):
    """Convierte un ValidationError de Django (modelo o formulario) en el formato de DRF."""
    if hasattr(error, 'message_dict'):
        return {('detalle' if campo == '__all__' else campo): mensajes for campo, mensajes in error.message_dict.items()}
    return {'detalle': error.messages}


class ValidacionDelModeloMixin:
    """Valida con `full_clean()` del modelo: así la API aplica las mismas reglas de negocio que la web
    (período cerrado, RUT, teléfono, fechas, solapes, etc.). La instancia ya validada es la que se guarda, para
    conservar los campos que calcula `clean()` (por ejemplo, el puntaje de una actividad)."""

    campos_excluidos_de_validacion = ()

    def armar_instancia(self, attrs):
        """Instancia con los datos recibidos, sin guardar. Los ViewSet completan los campos que no vienen del
        cliente (autor, delegación) con `serializer.save(campo=valor)` y `datos_extra`."""
        modelo = self.Meta.model
        # Al modificar se trabaja sobre una copia: si la validación falla, el registro original no cambia.
        instancia = copy.copy(self.instance) if self.instance is not None else modelo()
        for campo, valor in {**attrs, **self.context.get('datos_extra', {})}.items():
            if campo in self.campos_m2m():
                continue
            setattr(instancia, campo, valor)
        return instancia

    def campos_m2m(self):
        return {f.name for f in self.Meta.model._meta.many_to_many}

    def validate(self, attrs):
        attrs = super().validate(attrs)
        instancia = self.armar_instancia(attrs)
        try:
            instancia.full_clean(exclude=self.campos_excluidos_de_validacion)
        except DjangoValidationError as error:
            raise serializers.ValidationError(errores_de_django(error))
        self._instancia_validada = instancia
        return attrs

    def create(self, validated_data):
        # La instancia validada ya tiene los datos del cliente y los que pone el servidor (datos_extra).
        instancia = self._instancia_validada
        instancia.save()
        return instancia

    def update(self, instance, validated_data):
        return self.create(validated_data)


class OpcionesSegunPerfilMixin:
    """Limita los registros relacionados que el cliente puede elegir, igual que las listas desplegables de la web.

    Cada serializer define `opciones(funcionario, ve_todo)`: un diccionario campo → queryset permitido. Al modificar,
    se acepta además el valor que el registro ya tiene. Un id fuera de las opciones responde 400 «no existe», el mismo
    mensaje que un id inexistente: así un Profesional no mueve registros a otra delegación ni averigua datos ajenos.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get('request')
        if request is None or not request.user.is_authenticated:
            return
        funcionario = funcionario_de(request.user)
        for campo, queryset in self.opciones(funcionario, puede_ver_todo(request.user)).items():
            if campo not in self.fields or self.fields[campo].read_only:
                continue
            actual = getattr(self.instance, f'{campo}_id', None) if isinstance(self.instance, models.Model) else None
            self.fields[campo].queryset = queryset | queryset.model.objects.filter(pk=actual) if actual else queryset

    def opciones(self, funcionario, ve_todo):
        return {}

    @staticmethod
    def de_su_delegacion(funcionario, campo='delegacion_id'):
        """Filtro de la delegación del funcionario; sin delegación, ninguna."""
        if funcionario and funcionario.delegacion_id:
            return Q(**{campo: funcionario.delegacion_id})
        return Q(pk__in=[])


class AlcancePorDelegacionMixin:
    """Administración y coordinación ven y modifican todas las delegaciones; el resto, solo la suya (igual que en
    la web). `campo_delegacion` es la ruta al campo delegación del modelo (por ejemplo, 'territorio__delegacion')."""

    campo_delegacion = 'delegacion'

    def _delegacion_propia(self):
        funcionario = funcionario_de(self.request.user)
        return funcionario.delegacion if funcionario and funcionario.delegacion_id else None

    def get_queryset(self):
        queryset = super().get_queryset()
        if puede_ver_todo(self.request.user):
            return queryset
        delegacion = self._delegacion_propia()
        if delegacion is None:
            return queryset.none()
        return queryset.filter(**{f'{self.campo_delegacion}_id': delegacion.pk})

    def datos_extra(self):
        extra = super().datos_extra()
        if self.campo_delegacion == 'delegacion' and not puede_ver_todo(self.request.user) and self._delegacion_propia():
            extra['delegacion'] = self._delegacion_propia()     # se registra siempre en la delegación propia
        return extra

    def _verificar_alcance(self, serializer):
        """Un perfil local no puede crear ni mover registros a otra delegación (por ejemplo, un vecino de otro territorio)."""
        if puede_ver_todo(self.request.user):
            return
        objeto = serializer._instancia_validada
        for parte in self.campo_delegacion.split('__'):
            objeto = getattr(objeto, parte, None)
        propia = self._delegacion_propia()
        if objeto is None or propia is None or objeto.pk != propia.pk:
            raise PermissionDenied('Solo puedes registrar o modificar datos de tu propia delegación.')

    def perform_create(self, serializer):
        self._verificar_alcance(serializer)
        super().perform_create(serializer)

    def perform_update(self, serializer):
        self._verificar_alcance(serializer)
        super().perform_update(serializer)


class RecursoBase(viewsets.ModelViewSet):
    """ViewSet de un recurso del SGR.

    - `serializer_class`: serializer completo (perfil Administrador).
    - `serializer_publico_class`: serializer sin campos sensibles (los demás perfiles). Si no se define, todos ven el mismo.
    - Cada alta, cambio o eliminación ocurre dentro de `transaction.atomic()` y queda en la auditoría.
    - Si un registro tiene datos relacionados, no se borra: se desactiva (`campo_baja`) o se informa el motivo.
    """

    permission_classes = [permissions.IsAuthenticated, PermisosDelPerfil]
    serializer_publico_class = None
    entidad = None                      # nombre para la auditoría
    nombre_visible = None               # nombre en los mensajes, si difiere del de la auditoría (por ejemplo, «tarea»)
    campo_baja = None                   # 'activo', 'estado'... para desactivar en vez de borrar
    http_method_names = ['get', 'post', 'put', 'patch', 'delete', 'head', 'options']

    def datos_extra(self):
        """Campos que pone el servidor y no el cliente (autor, delegación propia). Se validan junto al resto."""
        return {}

    def get_serializer_context(self):
        contexto = super().get_serializer_context()
        if getattr(self, 'request', None) is not None and self.request.method in ('POST', 'PUT', 'PATCH'):
            contexto['datos_extra'] = self.datos_extra()
        return contexto

    def get_serializer_class(self):
        if self.serializer_publico_class and not es_administrador(self.request.user):
            return self.serializer_publico_class
        return self.serializer_class

    # ---------- auditoría
    def _auditar(self, accion, instancia, anterior=None):
        Auditoria.registrar_evento(self.request.user, accion, self.entidad or instancia._meta.verbose_name.title(),
                                   instancia.pk, anterior, self._estado(instancia) if accion != 'eliminar' else None)

    @staticmethod
    def _estado(instancia):
        return {k: v for k, v in model_to_dict(instancia).items() if not hasattr(v, 'url') and not isinstance(v, list)}

    def perform_create(self, serializer):
        with transaction.atomic():
            instancia = serializer.save()
            self._auditar('crear', instancia)

    def perform_update(self, serializer):
        anterior = self._estado(serializer.instance)
        with transaction.atomic():
            instancia = serializer.save()
            self._auditar('editar', instancia, anterior)

    # ---------- respuestas con mensaje
    def create(self, request, *args, **kwargs):
        respuesta = super().create(request, *args, **kwargs)
        respuesta.data = {'detalle': f'Se creó el registro de {self._singular()}.', 'datos': respuesta.data}
        return respuesta

    def update(self, request, *args, **kwargs):
        respuesta = super().update(request, *args, **kwargs)
        respuesta.data = {'detalle': f'Se actualizó el registro de {self._singular()}.', 'datos': respuesta.data}
        return respuesta

    def destroy(self, request, *args, **kwargs):
        instancia = self.get_object()
        motivo = self.motivo_no_eliminable(instancia)
        if motivo:
            return Response({'detalle': motivo}, status=status.HTTP_400_BAD_REQUEST)
        nombre = self.nombre_de(instancia)
        try:
            with transaction.atomic():
                anterior = self._estado(instancia)
                Auditoria.registrar_evento(request.user, 'eliminar', self.entidad or instancia._meta.verbose_name.title(), instancia.pk, anterior)
                instancia.delete()
        except ProtectedError:
            if self.campo_baja:
                with transaction.atomic():
                    setattr(instancia, self.campo_baja, False)
                    instancia.save(update_fields=[self.campo_baja])
                    Auditoria.registrar_evento(request.user, 'desactivar', self.entidad or instancia._meta.verbose_name.title(), instancia.pk,
                                               {self.campo_baja: True}, {self.campo_baja: False})
                return Response({'detalle': f'«{nombre}» tiene registros relacionados: no se eliminó, quedó desactivado.'}, status=status.HTTP_200_OK)
            return Response({'detalle': f'«{nombre}» tiene registros relacionados y no se puede eliminar.'}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'detalle': f'«{nombre}» eliminado correctamente.'}, status=status.HTTP_200_OK)

    def nombre_de(self, instancia):
        """Cómo se nombra el registro en los mensajes de eliminación."""
        return str(instancia)

    def motivo_no_eliminable(self, instancia):
        """Regla de negocio que impide eliminar; None si se puede. Cada recurso la redefine si la necesita."""
        return None

    def _singular(self):
        return (self.nombre_visible or self.entidad or self.queryset.model._meta.verbose_name).lower()
