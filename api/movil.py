"""Endpoints que necesita la app Android y que la API no tenía: opciones y registro de actividades con las mismas
reglas del formulario web, y evidencias (listar, subir y abrir el archivo).

    GET  /api/v1/formulario-actividad/                 opciones del formulario según el perfil y el tope diario
    POST /api/v1/formulario-actividad/                 registra una actividad con ActividadForm (como la web)
    GET  /api/v1/actividades/{id}/evidencias/          evidencias de la actividad y si el usuario puede subir
    POST /api/v1/actividades/{id}/evidencias/          sube una evidencia (multipart: archivo, comentario)
    GET  /api/v1/evidencias/{codigo}/archivo/          abre el archivo, solo si el usuario ve la actividad

Las reglas no se duplican: se usan ActividadForm, EvidenciaForm, registrar_actividad, subir_evidencia,
ingresar_actividad y los mismos controles de alcance de la web (_actividades_autorizadas, _bloqueo_evidencia).
"""
import os

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.http import FileResponse
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from delegaciones_app.forms import ActividadForm, EvidenciaForm
from delegaciones_app.models import Auditoria, Evidencia, SubtipoAtencion
from delegaciones_app.permisos import funcionario_de, puede_ingresar_al_tubo
from delegaciones_app.reglas import estado_tope_diario
from delegaciones_app.tubo import ingresar_actividad
from delegaciones_app.views import (
    MENSAJE_SOLO_AUTOR_EVIDENCIA, _actividades_autorizadas, _bloqueo_evidencia, _compromisos_autorizados,
)

from .base import errores_de_django

TAG = 'App móvil'

# Firma de los primeros bytes de cada formato permitido. La extensión la valida el modelo; esto evita que un
# archivo de otro tipo llegue al servidor solo con el nombre cambiado.
FIRMAS = {'.jpg': (b'\xff\xd8\xff',), '.jpeg': (b'\xff\xd8\xff',), '.png': (b'\x89PNG\r\n\x1a\n',), '.pdf': (b'%PDF-',)}

CAMPOS_DEL_FORMULARIO = (
    'delegacion', 'lugar', 'item', 'catalogo', 'subtipo_atencion', 'fecha', 'solicitud_problema', 'accion', 'contacto_nombre',
    'contacto_telefono', 'organizacion', 'hito', 'tipo_accion', 'compromiso', 'gestion_interna', 'ingresar_al_tubo', 'plazo_tubo',
)


def _funcionario_o_error(user):
    funcionario = funcionario_de(user)
    if funcionario is None:
        raise serializers.ValidationError({'detalle': 'Tu cuenta no tiene un funcionario asociado.'})
    return funcionario


def _formulario(user, datos=None):
    return ActividadForm(datos, user=user, compromisos=_compromisos_autorizados(user))


def _tope(funcionario):
    tope = estado_tope_diario(funcionario, timezone.localdate()) if funcionario else None
    return {clave: tope[clave] for clave in ('ingresos', 'maximo', 'alcanzado', 'texto')} if tope else None


class FormularioActividad(APIView):
    """El mismo formulario de la web, para que la app muestre solo opciones válidas y registre con las mismas reglas."""

    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]

    @extend_schema(tags=[TAG], summary='Opciones del formulario de actividad según el perfil', responses=dict)
    def get(self, request):
        funcionario = funcionario_de(request.user)
        form = _formulario(request.user)
        subtipos = {}
        for subtipo in SubtipoAtencion.objects.filter(pk__in=form.fields['subtipo_atencion'].queryset.values('pk')).order_by('nombre'):
            subtipos.setdefault(subtipo.tipo_id, []).append({'id': subtipo.pk, 'nombre': subtipo.nombre})
        campos = form.fields
        return Response({
            'delegaciones': [{'id': d.pk, 'nombre': d.nombre} for d in campos['delegacion'].queryset.order_by('nombre')],
            'delegacion_propia': funcionario.delegacion_id if funcionario else None,
            'items': [{'id': i.pk, 'nombre': i.nombre, 'periodo': i.periodo.nombre,
                       'desde': i.periodo.fecha_inicio, 'hasta': i.periodo.fecha_termino}
                      for i in campos['item'].queryset.order_by('nombre')],
            'tipos_atencion': [{'id': c.pk, 'nombre': c.nombre, 'subtipos': subtipos.get(c.pk, [])}
                               for c in campos['catalogo'].queryset.order_by('nombre')],
            'organizaciones': [{'id': o.pk, 'nombre': o.nombre, 'delegacion': o.delegacion_id} for o in campos['organizacion'].queryset],
            'hitos': [{'id': h.pk, 'nombre': h.nombre, 'delegacion': h.delegacion_id} for h in campos['hito'].queryset.order_by('nombre')],
            'tareas': [{'id': t.pk, 'folio': t.folio, 'descripcion': t.descripcion[:120], 'delegacion': t.delegacion_id}
                       for t in campos['compromiso'].queryset.order_by('-fecha_ingreso', '-pk')[:200]],
            'tipos_accion': [{'valor': valor, 'nombre': nombre} for valor, nombre in campos['tipo_accion'].choices if valor],
            'puede_ingresar_al_tubo': 'ingresar_al_tubo' in campos,
            'tope_diario': _tope(funcionario),
        })

    @extend_schema(tags=[TAG], summary='Registrar una actividad con las reglas del formulario web (transacción)', request=dict, responses=dict)
    def post(self, request):
        funcionario = _funcionario_o_error(request.user)
        recibido = request.data if isinstance(request.data, dict) else {}
        datos = {campo: recibido.get(campo) for campo in CAMPOS_DEL_FORMULARIO if recibido.get(campo) is not None}
        # Delegado y Profesional registran en su delegación aunque la app no la envíe (igual que la web, que la fija).
        if not datos.get('delegacion') and funcionario.delegacion_id:
            datos['delegacion'] = funcionario.delegacion_id
        # El formulario web envía «Ejecución» como valor inicial del tipo de acción; la app puede omitirlo.
        datos.setdefault('tipo_accion', 'ejecucion')
        form = _formulario(request.user, datos)
        if not form.is_valid():
            raise serializers.ValidationError({('detalle' if k == '__all__' else k): v for k, v in form.errors.items()})
        limpios = dict(form.cleaned_data)
        ingresar, plazo = limpios.pop('ingresar_al_tubo', False), limpios.pop('plazo_tubo', None)
        ingresar = ingresar and puede_ingresar_al_tubo(request.user)
        try:
            with transaction.atomic():
                actividad = funcionario.registrar_actividad(limpios)
                tarea = ingresar_actividad(actividad, funcionario, plazo) if ingresar else None
                Auditoria.registrar_evento(
                    request.user, 'crear', 'Actividad', actividad.codigo_verificador, None,
                    {'delegacion': actividad.delegacion.nombre, 'item': str(actividad.item), 'tubo': tarea.folio if tarea else None,
                     'origen': 'app móvil'},
                )
        except DjangoValidationError as error:
            raise serializers.ValidationError(errores_de_django(error)) from None
        extra = f' Ingresó al Tubo con el folio {tarea.folio}.' if tarea else ''
        return Response({
            'detalle': f'Actividad creada con código {actividad.codigo_verificador}.{extra} Ahora sube su evidencia.',
            'datos': {
                'id': actividad.pk, 'codigo_verificador': actividad.codigo_verificador, 'estado': actividad.estado,
                'cuenta_puntaje': actividad.cuenta_puntaje, 'motivo_sin_puntaje': actividad.motivo_sin_puntaje or None,
                'folio_tubo': tarea.folio if tarea else None,
            },
            'tope_diario': _tope(funcionario),
        }, status=status.HTTP_201_CREATED)


def _evidencia_json(evidencia):
    extension = os.path.splitext(evidencia.archivo_vinculo.name or '')[1].lower()
    return {
        'id': evidencia.pk,
        'codigo': evidencia.codigo_evidencia,
        'estado': evidencia.estado_revision,
        'estado_nombre': evidencia.get_estado_revision_display(),
        'fecha_carga': evidencia.fecha_carga,
        'nombre_archivo': os.path.basename(evidencia.archivo_vinculo.name or ''),
        'tipo': 'pdf' if extension == '.pdf' else 'imagen',
        'comentario': (evidencia.metadatos or {}).get('comentario'),
    }


class EvidenciasDeActividad(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]

    def _actividad(self, request, pk):
        actividad = _actividades_autorizadas(request.user).filter(pk=pk).first()
        if actividad is None:
            raise NotFound()
        return actividad

    @extend_schema(tags=[TAG], summary='Evidencias de una actividad', responses=dict)
    def get(self, request, pk):
        actividad = self._actividad(request, pk)
        bloqueo = _bloqueo_evidencia(funcionario_de(request.user), actividad)
        return Response({
            'actividad': {'id': actividad.pk, 'codigo_verificador': actividad.codigo_verificador, 'estado': actividad.estado},
            'puede_subir': bloqueo is None,
            'motivo': bloqueo,
            'resultados': [_evidencia_json(e) for e in actividad.evidencias.order_by('fecha_carga', 'pk')],
        })

    @extend_schema(tags=[TAG], summary='Subir una evidencia (multipart: archivo y comentario)', request=dict, responses=dict)
    def post(self, request, pk):
        actividad = self._actividad(request, pk)
        funcionario = _funcionario_o_error(request.user)
        bloqueo = _bloqueo_evidencia(funcionario, actividad)
        if bloqueo == MENSAJE_SOLO_AUTOR_EVIDENCIA:
            return Response({'detalle': bloqueo, 'codigo': 'permission_denied'}, status=status.HTTP_403_FORBIDDEN)
        if bloqueo:
            raise serializers.ValidationError({'detalle': bloqueo})
        archivo = request.FILES.get('archivo')
        form = EvidenciaForm({'comentario': request.data.get('comentario', '')}, {'archivo_vinculo': archivo} if archivo else {})
        if not form.is_valid():
            errores = {('archivo' if k == 'archivo_vinculo' else 'detalle' if k == '__all__' else k): v for k, v in form.errors.items()}
            raise serializers.ValidationError(errores)
        archivo = form.cleaned_data['archivo_vinculo']
        extension = os.path.splitext(archivo.name)[1].lower()
        inicio = archivo.read(8)
        archivo.seek(0)
        if not any(inicio.startswith(firma) for firma in FIRMAS.get(extension, ())):
            raise serializers.ValidationError({'archivo': ['El contenido del archivo no corresponde a un JPG, PNG o PDF.']})
        try:
            with transaction.atomic():
                evidencia = funcionario.subir_evidencia(actividad, archivo, form.cleaned_data['comentario'])
                Auditoria.registrar_evento(request.user, 'cargar_evidencia', 'Actividad', actividad.codigo_verificador, None,
                                           {'evidencia': evidencia.codigo_evidencia, 'origen': 'app móvil'})
        except DjangoValidationError as error:
            datos = errores_de_django(error)
            if 'archivo_vinculo' in datos:
                datos['archivo'] = datos.pop('archivo_vinculo')
            raise serializers.ValidationError(datos) from None
        return Response({'detalle': f'Evidencia {evidencia.codigo_evidencia} cargada y enviada a revisión.',
                         'datos': _evidencia_json(evidencia)}, status=status.HTTP_201_CREATED)


class ArchivoDeEvidencia(APIView):
    """Los archivos no se publican en MEDIA_URL: siempre pasan por aquí, con el token y el alcance del usuario."""

    permission_classes = [IsAuthenticated]

    @extend_schema(tags=[TAG], summary='Abrir el archivo de una evidencia', responses={(200, 'application/octet-stream'): bytes})
    def get(self, request, codigo):
        evidencia = Evidencia.objects.select_related('actividad').filter(codigo_evidencia=codigo).first()
        visible = evidencia and _actividades_autorizadas(request.user).filter(pk=evidencia.actividad_id).exists()
        if not visible or not evidencia.archivo_vinculo:
            raise NotFound()
        try:
            archivo = evidencia.archivo_vinculo.open('rb')
        except FileNotFoundError:
            raise NotFound() from None
        return FileResponse(archivo, filename=os.path.basename(evidencia.archivo_vinculo.name))
