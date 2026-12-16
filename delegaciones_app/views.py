import os

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.core.paginator import Paginator
from django.http import FileResponse, Http404, JsonResponse
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from .forms import (
    ActividadForm, AjusteForm, AsignarDelegadoForm, AusenciaForm, CasoSocialForm, ComentarioForm, CompromisoForm, EvidenciaForm, IngresoTuboForm, PlazoTareaForm, RevisionForm,
)
from .informes import PLAZOS, filtrar_actividades, filtrar_compromisos, resumen_por_responsable, situacion_de_plazo
from .medicion import aporte_de_actividad, motivo_sin_aporte, periodo_vigente, promedio_general, resultados_por_delegacion
from .models import Actividad, Ajuste, Auditoria, Ausencia, CasoSocial, Comentario, Compromiso, Delegacion, Evidencia, Funcionario, Periodo, Validacion, Vecino
from .reglas import estado_tope_diario
from .rut import es_rut_valido, normalizar_rut
from .tubo import AVISO_SIN_ITEM, ingresar_actividad, ingresar_caso_social
from .permisos import (
    ADMINISTRADOR, COORDINADOR, DELEGADO, FUNCIONARIO, _denegar, delegacion_propia, funcionario_de, puede_crear_tarea, puede_eliminar_actividad,
    puede_confirmar_tarea, puede_ingresar_al_revisar, puede_ingresar_al_tubo, puede_revisar,
    puede_ver_todo, registrar_acceso_denegado, rol_requerido, tiene_rol,
)

# Decisión de la revisión -> método de Validacion que la aplica a cada evidencia pendiente. La revisión aprueba,
# rechaza con motivo o solicita más antecedentes: en los dos últimos casos quien registró corrige o completa.
DECISIONES = {'aprobar': 'aprobar_evidencia', 'rechazar': 'rechazar_evidencia', 'antecedentes': 'solicitar_antecedentes'}

# Quién revisa evidencias lo decide permisos.puede_revisar (rol revisor y permiso del perfil). El delegado
# revisa las de su delegación porque _actividades_autorizadas limita lo que ve.
MENSAJE_REVISION_PROPIA = 'No puedes revisar una actividad que registraste tú: la revisa otro delegado o la coordinación.'

def _delegaciones_visibles(user):
    """Delegaciones que el usuario puede elegir en los filtros: solo la suya si su ámbito es una delegación."""
    propia = delegacion_propia(user)
    if puede_ver_todo(user):
        return Delegacion.objects.filter(estado=True)
    return Delegacion.objects.filter(pk=propia.pk) if propia else Delegacion.objects.none()


def _funcionario_requerido(request):
    """Funcionario del usuario con sesión; si no tiene, avisa. Quien registra o revisa necesita uno
    porque queda como autor de la actividad o como verificador de la evidencia."""
    funcionario = funcionario_de(request.user)
    if funcionario is None:
        messages.error(request, 'Tu cuenta no tiene un funcionario asociado. Pide a un administrador que lo cree.')
    return funcionario


def _actividades_autorizadas(user):
    """Actividades que el usuario puede ver según su perfil y delegación."""
    actividades = Actividad.objects.select_related('delegacion', 'funcionario_autor', 'item__periodo', 'catalogo').order_by('-fecha', '-creada')
    if puede_ver_todo(user):
        return actividades
    funcionario = funcionario_de(user)
    if funcionario is None:
        return actividades.none()
    if funcionario.delegacion_id:
        return actividades.filter(delegacion_id=funcionario.delegacion_id)
    return actividades.filter(funcionario_autor=funcionario)


def _compromisos_autorizados(user):
    """Compromisos que el usuario puede ver: todos si es administrador o coordinador;
    solo los de su delegación si tiene una asignada (CU-29.1)."""
    compromisos = Compromiso.objects.select_related('delegacion', 'funcionario_responsable')
    if puede_ver_todo(user):
        return compromisos
    funcionario = funcionario_de(user)
    if funcionario is None:
        return compromisos.none()
    if funcionario.delegacion_id:
        return compromisos.filter(delegacion_id=funcionario.delegacion_id)
    return compromisos.none()


def _obtener_autorizado(request, autorizados, entidad, **filtro):
    """Registro que el usuario puede ver o 404. Si existe pero queda fuera de su ámbito, el intento
    queda en la auditoría (CU-26.1)."""
    try:
        return autorizados.get(**filtro)
    except ObjectDoesNotExist:
        if autorizados.model.objects.filter(**filtro).exists():
            registrar_acceso_denegado(request, entidad, str(next(iter(filtro.values()))), 'fuera del ámbito')
        raise Http404(f'{entidad} no encontrada.') from None


def _recordar_filtros(request, lista):
    """Guarda en la sesión los filtros con que se miró una lista, para volver a ella tal como estaba."""
    # «parcial» solo lo agrega la búsqueda dinámica para pedir el bloque de resultados: si se guardara, al volver a la
    # lista (por ejemplo, tras confirmar una tarea) se mostraría ese bloque suelto, sin la página ni sus estilos.
    filtros = request.GET.copy()
    filtros.pop('parcial', None)
    request.session[f'filtros_{lista}'] = filtros.urlencode()


def _url_de_lista(request, lista):
    """URL de la lista con los últimos filtros usados (la lista sin filtros si no hay)."""
    filtros = request.session.get(f'filtros_{lista}', '')
    return f'{reverse(lista)}?{filtros}' if filtros else reverse(lista)


MENSAJE_SOLO_AUTOR = 'Solo quien registró la actividad o la coordinación puede modificarla.'
MENSAJE_SIN_PERMISO_ELIMINAR = 'Eliminar actividades lo hace la coordinación. Si hay un error, corrígelo con «Modificar actividad».'


def _bloqueo_actividad(funcionario, actividad, ve_todo):
    """Motivo por el que el funcionario no puede modificar ni eliminar la actividad, o None.

    Una actividad aprobada queda cerrada para todos: ya suma al avance de las metas y cambiarla
    alteraría ese avance sin revisión. Tampoco se modifica si su período está cerrado (RN-013).
    """
    if actividad.estado == 'aprobada':
        return 'Actividad aprobada: ya suma al avance de las metas y no se modifica. Para corregirla, un verificador debe anular su aprobación.'
    if actividad.item_id and actividad.item.periodo.estado == 'cerrado':
        return 'El período de la actividad está cerrado: no se modifica.'
    if not (ve_todo or (funcionario and actividad.funcionario_autor_id == funcionario.pk)):
        return MENSAJE_SOLO_AUTOR
    return None


MENSAJE_SOLO_AUTOR_EVIDENCIA = 'Solo quien registró la actividad sube sus evidencias.'


def _bloqueo_evidencia(funcionario, actividad):
    """Motivo por el que el usuario no puede subir evidencia a la actividad, o None. Sube solo el autor:
    la coordinación revisa y asigna, pero no hace el trabajo operativo en nombre del delegado o funcionario."""
    if actividad.estado == 'aprobada':
        return 'Actividad aprobada: ya no admite nuevas evidencias.'
    if actividad.item_id and actividad.item.periodo.estado == 'cerrado':
        return 'El período de la actividad está cerrado: no admite nuevas evidencias.'
    if not (funcionario and actividad.funcionario_autor_id == funcionario.pk):
        return MENSAJE_SOLO_AUTOR_EVIDENCIA
    return None


def _calcular_estado_compromiso(compromiso):
    """Traduce el estado persistido de un Compromiso a una etiqueta y clase
    Bootstrap para la interfaz, calculando la alerta de vencimiento en vivo."""
    if compromiso.estado == 'realizado':
        return 'Realizada', 'success'
    if compromiso.estado == 'proceso':
        return 'En proceso', 'primary'
    if compromiso.vencido:
        return 'Alerta Roja por Vencimiento', 'danger'
    if compromiso.proximo_a_vencer:
        return 'Próxima a vencer', 'warning'
    return 'Pendiente', 'warning'


def _decorar_compromiso(compromiso):
    compromiso.estado_display, compromiso.estado_class = _calcular_estado_compromiso(compromiso)
    return compromiso


def index(request):
    """Portada. Sin sesión muestra las cifras generales; quien trabaja una delegación ve solo las suyas."""
    ejes = [nombre for nombre, _ in Compromiso.EJES]
    delegaciones = list(Delegacion.objects.filter(estado=True).values_list('nombre', flat=True))
    compromisos = Compromiso.objects.select_related('delegacion')
    resultados = resultados_por_delegacion(periodo_vigente())
    propia = delegacion_propia(request.user)
    if request.user.is_authenticated and not puede_ver_todo(request.user) and propia is None:
        compromisos = compromisos.none()
        resultados = []
    elif propia:
        compromisos = compromisos.filter(delegacion=propia)
        resultados = [fila for fila in resultados if fila['nombre'] == propia.nombre]
    compromisos = list(compromisos)
    for compromiso in compromisos:
        _decorar_compromiso(compromiso)
    alertas = sum(1 for item in compromisos if item.estado_display == 'Alerta Roja por Vencimiento')
    cumplimiento_promedio = promedio_general(resultados)
    return render(request, 'delegaciones_app/index.html', {
        'ejes': ejes,
        'delegaciones': delegaciones,
        'total_solicitudes': len(compromisos),
        'alertas': alertas,
        'promedio': cumplimiento_promedio,
    })


@login_required
def solicitudes(request):
    query = request.GET.get('q', '').strip()
    compromisos = _compromisos_autorizados(request.user)
    if query:
        compromisos = compromisos.filter(Q(folio__icontains=query) | Q(descripcion__icontains=query) | Q(delegacion__nombre__icontains=query))
    compromisos = list(compromisos)
    for compromiso in compromisos:
        _decorar_compromiso(compromiso)

    contexto = {
        'solicitudes': compromisos,
        'query': query,
        'total': len(compromisos),
        'pendientes': sum(1 for item in compromisos if item.estado_display in ('Pendiente', 'Próxima a vencer')),
        'en_proceso': sum(1 for item in compromisos if item.estado_display == 'En proceso'),
        'alertas': sum(1 for item in compromisos if item.estado_display == 'Alerta Roja por Vencimiento'),
    }
    return render(request, 'delegaciones_app/solicitudes.html', contexto)


@login_required
def delegacion_detalle(request, nombre):
    propia = delegacion_propia(request.user)
    if not puede_ver_todo(request.user) and (propia is None or propia.nombre != nombre):
        # Como los demás registros fuera del ámbito: no existe para el usuario, y el intento queda auditado.
        registrar_acceso_denegado(request, 'Delegacion', nombre, 'fuera del ámbito')
        raise Http404('Delegación no encontrada.')
    query = request.GET.get('q', '').strip()
    compromisos = _compromisos_autorizados(request.user).filter(delegacion__nombre=nombre)
    if query:
        compromisos = compromisos.filter(Q(folio__icontains=query) | Q(descripcion__icontains=query))
    compromisos = list(compromisos)
    for compromiso in compromisos:
        _decorar_compromiso(compromiso)

    return render(request, 'delegaciones_app/delegacion_detalle.html', {
        'nombre': nombre,
        'solicitudes': compromisos,
        'query': query,
    })


@login_required
def actividad_nueva(request):
    funcionario = _funcionario_requerido(request)
    if funcionario is None:
        return redirect('inicio')
    form = ActividadForm(request.POST or None, user=request.user, compromisos=_compromisos_autorizados(request.user))
    if request.method == 'POST' and form.is_valid():
        datos = dict(form.cleaned_data)
        ingresar, plazo = datos.pop('ingresar_al_tubo', False), datos.pop('plazo_tubo', None)
        # Doble control: el formulario muestra la casilla según el perfil y aquí se vuelve a exigir el permiso. Todos los
        # perfiles, también el Profesional, ingresan al Tubo la actividad que registran (la tarea queda a su cargo).
        ingresar = ingresar and puede_ingresar_al_tubo(request.user)
        try:
            with transaction.atomic():
                actividad = funcionario.registrar_actividad(datos)
                tarea = ingresar_actividad(actividad, funcionario, plazo) if ingresar else None
                Auditoria.registrar_evento(
                    request.user, 'crear', 'Actividad', actividad.codigo_verificador, None,
                    {'delegacion': actividad.delegacion.nombre, 'item': str(actividad.item), 'tubo': tarea.folio if tarea else None},
                )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            extra = f' Ingresó al Tubo con el folio {tarea.folio}.' if tarea else ''
            messages.success(request, f'Actividad creada con código {actividad.codigo_verificador}.{extra} Ahora sube su evidencia.')
            if tarea and not tarea.item_id:
                messages.warning(request, AVISO_SIN_ITEM)
            return redirect('evidencia_subir', actividad.codigo_verificador)
    return render(request, 'delegaciones_app/actividad_form.html', {
        'form': form, 'titulo': 'Registrar actividad',
        # A7: cuántos ingresos lleva hoy frente al tope diario, arriba del botón Guardar.
        'tope_diario': estado_tope_diario(funcionario, timezone.localdate()),
    })


ACTIVIDADES_POR_PAGINA = 50


@login_required
def actividades(request):
    _recordar_filtros(request, 'actividades')
    query = request.GET.get('q', '').strip()
    registros = filtrar_actividades(_actividades_autorizadas(request.user), request.GET).annotate(
        total_evidencias=Count('evidencias', distinct=True),
        evidencias_pendientes=Count('evidencias', filter=Q(evidencias__estado_revision='pendiente'), distinct=True),
    )
    ve_todo, funcionario = puede_ver_todo(request.user), funcionario_de(request.user)
    # DEF-16: el listado se pagina (ACTIVIDADES_POR_PAGINA); los enlaces de página conservan los filtros.
    pagina = Paginator(registros.order_by('-fecha', '-creada', '-pk'), ACTIVIDADES_POR_PAGINA).get_page(request.GET.get('pagina'))
    for actividad in pagina:
        actividad.bloqueo = _bloqueo_actividad(funcionario, actividad, ve_todo)
        actividad.puede_subir_evidencia = _bloqueo_evidencia(funcionario, actividad) is None
    filtros_sin_pagina = request.GET.copy()
    filtros_sin_pagina.pop('pagina', None)
    return render(request, 'delegaciones_app/actividades.html', {
        'actividades': pagina, 'pagina': pagina, 'filtros_sin_pagina': filtros_sin_pagina.urlencode(), 'query': query, 'puede_crear': request.user.is_authenticated,
        'filtros': request.GET, 'filtrado': any(request.GET.get(clave) for clave in ('q', 'delegacion', 'estado', 'periodo', 'desde', 'hasta')),
        'delegaciones_filtro': _delegaciones_visibles(request.user), 'periodos_filtro': Periodo.objects.order_by('-fecha_inicio'),
        'estados_filtro': Actividad.ESTADOS, 'puede_eliminar': puede_eliminar_actividad(request.user),
    })


def _recorrido(actividad):
    """Pasos del «Recorrido» de la ficha de actividad, en orden de fecha: registro, evidencias, revisiones y el
    ingreso al Tubo (DEF-23: con su folio, quién lo decidió y cuándo, según el primer historial de la tarea)."""
    pasos = [{'clase': 'hecho', 'titulo': 'Registrada', 'fecha': actividad.creada, 'quien': actividad.funcionario_autor.nombre}]
    for evidencia in actividad.evidencias.all():
        pasos.append({'clase': 'hecho', 'titulo': f'Evidencia {evidencia.codigo_evidencia} subida', 'fecha': evidencia.fecha_carga})
        for validacion in evidencia.validaciones.all():
            pasos.append({'clase': validacion.decision, 'titulo': validacion.get_decision_display(), 'fecha': validacion.fecha,
                          'quien': validacion.funcionario_verificador.nombre, 'nota': validacion.observacion})
    tarea = actividad.compromiso
    if tarea:
        ingreso = tarea.historial.select_related('autor').order_by('fecha', 'pk').first()
        if ingreso and ingreso.fecha >= actividad.creada:
            pasos.append({'clase': 'hecho', 'titulo': f'Ingresada al Tubo como {tarea.folio}', 'fecha': ingreso.fecha, 'quien': ingreso.autor.nombre})
        else:
            # La actividad se vinculó a una tarea que ya estaba en el Tubo: no hay un ingreso propio que fechar.
            pasos.append({'clase': 'hecho', 'titulo': f'Vinculada a la tarea {tarea.folio} del Tubo', 'fecha': actividad.creada,
                          'nota': f'La tarea ingresó al Tubo el {timezone.localtime(ingreso.fecha):%d-%m-%Y %H:%M} ({ingreso.autor.nombre}).' if ingreso else ''})
    # sorted es estable: a igual fecha conserva el orden de arriba (registro, evidencia, revisión, Tubo).
    return sorted(pasos, key=lambda paso: paso['fecha'])


@login_required
def actividad_detalle(request, codigo):
    """Detalle de la actividad, sus evidencias y, para quien revisa, la decisión. La carga de evidencias
    está en su propia pantalla (evidencia_subir)."""
    actividades = _actividades_autorizadas(request.user).prefetch_related('evidencias__validaciones__funcionario_verificador')
    actividad = _obtener_autorizado(request, actividades, 'Actividad', codigo_verificador=codigo)
    propio, ve_todo = funcionario_de(request.user), puede_ver_todo(request.user)
    bloqueo_evidencia = _bloqueo_evidencia(propio, actividad)
    es_autor = bool(propio and actividad.funcionario_autor_id == propio.pk)
    # Comentar exige permiso y una ficha de funcionario (comentario_nuevo la pide como autor).
    puede_comentar = bool(propio) and request.user.has_perm('delegaciones_app.add_comentario')
    ver_comentarios = puede_comentar or request.user.has_perm('delegaciones_app.view_comentario')
    return render(request, 'delegaciones_app/actividad_detalle.html', {
        'actividad': actividad,
        'recorrido': _recorrido(actividad),
        'url_lista': _url_de_lista(request, 'actividades'),
        'puede_subir_evidencia': bloqueo_evidencia is None,
        'puede_modificar': _bloqueo_actividad(propio, actividad, ve_todo) is None,
        # El aviso de carga es para quien sube evidencias (el autor); quien revisa no lo ve.
        'aviso_evidencia': bloqueo_evidencia if es_autor else None,
        'puede_validar': puede_revisar(request.user) and not es_autor,
        'puede_anular': puede_revisar(request.user) and not es_autor and actividad.estado == 'aprobada' and actividad.item.periodo.estado != 'cerrado',
        'hay_pendientes': any(evidencia.estado_revision == 'pendiente' for evidencia in actividad.evidencias.all()),
        # La casilla «Ingresar al Tubo» de la revisión: solo para quien puede decidirlo y si aún no hay tarea vinculada
        # (si el Profesional ya la ingresó al registrarla, no aparece).
        'revision_form': RevisionForm(ingreso_al_tubo=puede_ingresar_al_revisar(request.user) and not actividad.compromiso_id),
        # PARTE 0.2 d: qué sumó la actividad aprobada o, en cualquier estado, por qué no suma.
        'aporte': aporte_de_actividad(actividad) if actividad.estado == 'aprobada' else None,
        'motivo_sin_aporte': motivo_sin_aporte(actividad),
        # Una actividad aprobada sin tarea vinculada todavía puede ingresar al Tubo, mientras su período esté abierto.
        'ingreso_tubo_form': IngresoTuboForm() if _puede_ingresar_aprobada(request.user, actividad) else None,
        'puede_comentar': puede_comentar,
        'comentarios': actividad.comentarios.select_related('autor').order_by('creado') if ver_comentarios else None,
    })


@login_required
def evidencia_subir(request, codigo):
    """Sube una evidencia (JPG, PNG o PDF) a la actividad y la envía a revisión (CU-09)."""
    actividad = _obtener_autorizado(request, _actividades_autorizadas(request.user), 'Actividad', codigo_verificador=codigo)
    bloqueo = _bloqueo_evidencia(funcionario_de(request.user), actividad)
    if bloqueo:
        if bloqueo == MENSAJE_SOLO_AUTOR_EVIDENCIA:
            registrar_acceso_denegado(request, 'Actividad', codigo, 'no es el autor')
        messages.error(request, bloqueo)
        return redirect('actividad_detalle', codigo=codigo)
    evidencia_form = EvidenciaForm(request.POST or None, request.FILES or None)
    if request.method == 'POST':
        funcionario = _funcionario_requerido(request)
        if funcionario is None:
            return redirect('actividad_detalle', codigo=codigo)
        if evidencia_form.is_valid():
            with transaction.atomic():
                evidencia = funcionario.subir_evidencia(actividad, evidencia_form.cleaned_data['archivo_vinculo'], evidencia_form.cleaned_data['comentario'])
                Auditoria.registrar_evento(request.user, 'cargar_evidencia', 'Actividad', actividad.codigo_verificador, None, {'evidencia': evidencia.codigo_evidencia})
            messages.success(request, f'Evidencia {evidencia.codigo_evidencia} cargada y enviada a revisión.')
            return redirect('actividad_detalle', codigo=codigo)
    return render(request, 'delegaciones_app/evidencia_subir.html', {
        'actividad': actividad,
        'evidencia_form': evidencia_form,
        'evidencias': actividad.evidencias.all(),
        'tamano_maximo': settings.EVIDENCIA_TAMANO_MAXIMO_MB,
    })


@login_required
def evidencia_archivo(request, codigo):
    """CU-09 E2: abre o descarga el archivo de una evidencia solo si el usuario puede ver su actividad (RNF-017).
    Los archivos no se publican directamente: siempre pasan por esta vista y sus permisos."""
    evidencia = get_object_or_404(Evidencia.objects.select_related('actividad'), codigo_evidencia=codigo)
    _obtener_autorizado(request, _actividades_autorizadas(request.user), 'Actividad', codigo_verificador=evidencia.actividad.codigo_verificador)
    if not evidencia.archivo_vinculo:
        raise Http404('La evidencia no tiene archivo.')
    try:
        archivo = evidencia.archivo_vinculo.open('rb')
    except FileNotFoundError:
        raise Http404('El archivo de la evidencia no está disponible.') from None
    return FileResponse(archivo, as_attachment=request.GET.get('descargar') == '1', filename=os.path.basename(evidencia.archivo_vinculo.name))


@login_required
def revisar_actividad(request, codigo, decision):
    """Aprueba o rechaza (con motivo): una Validacion por cada evidencia pendiente (RN-009). RevisionForm
    valida la decisión y el motivo antes de tocar la base de datos.

    Al aprobar, quien puede ingresar actividades al Tubo decide además si la actividad ingresa: la tarea se crea en la
    misma transacción, a cargo del autor de la actividad, con el revisor en su primer historial."""
    if request.method != 'POST' or decision not in DECISIONES:
        return redirect('actividad_detalle', codigo=codigo)
    if not puede_revisar(request.user):
        registrar_acceso_denegado(request, 'Actividad', codigo)
        return redirect('actividad_detalle', codigo=codigo)
    verificador = _funcionario_requerido(request)
    if verificador is None:
        return redirect('actividad_detalle', codigo=codigo)
    actividad = _obtener_autorizado(request, _actividades_autorizadas(request.user), 'Actividad', codigo_verificador=codigo)
    if actividad.funcionario_autor_id == verificador.pk:
        messages.error(request, MENSAJE_REVISION_PROPIA)
        return redirect('actividad_detalle', codigo=codigo)
    pendientes = list(actividad.evidencias.filter(estado_revision='pendiente'))
    if not pendientes:
        messages.error(request, 'La actividad no tiene evidencias pendientes de revisión.')
        return redirect('actividad_detalle', codigo=codigo)
    datos = request.POST.copy()
    datos['decision'] = decision
    puede_ingresar = puede_ingresar_al_revisar(request.user) and not actividad.compromiso_id
    form = RevisionForm(datos, ingreso_al_tubo=puede_ingresar)
    if not form.is_valid():
        messages.error(request, ' '.join(error for errores in form.errors.values() for error in errores))
        return redirect('actividad_detalle', codigo=codigo)
    observacion = form.cleaned_data['observacion']
    # Al rechazar o solicitar antecedentes la casilla se ignora; tampoco cuenta si ya hay una tarea vinculada.
    ingresar = puede_ingresar and decision == 'aprobar' and form.cleaned_data['ingresar_al_tubo']
    estado_anterior = actividad.estado
    tarea = None
    try:
        with transaction.atomic():
            for evidencia in pendientes:
                getattr(Validacion(evidencia=evidencia, funcionario_verificador=verificador), DECISIONES[decision])(observacion)
            # El bloqueo de las actividades aprobadas está en las vistas de modificación (_bloqueo_actividad), no en el
            # modelo: vincular la tarea a la actividad recién aprobada no choca con él. Si algo falla, no se aprueba nada.
            if ingresar:
                tarea = ingresar_actividad(actividad, actividad.funcionario_autor, form.cleaned_data['plazo_tubo'], autor_historial=verificador)
            actividad.actualizar_indicadores()
            Auditoria.registrar_evento(
                request.user, decision, 'Actividad', actividad.codigo_verificador,
                {'estado': estado_anterior},
                {'estado': actividad.estado, 'observacion': observacion, **({'tubo': tarea.folio} if tarea else {})},
            )
    except ValidationError as error:
        messages.error(request, ' '.join(error.messages))
        return redirect('actividad_detalle', codigo=codigo)
    extra = f' Ingresó al Tubo con el folio {tarea.folio}.' if tarea else ''
    if decision == 'aprobar':
        # PARTE 0.2 d: el mensaje dice qué sumó la aprobación o por qué no suma, con el avance ya recalculado.
        suma, explicacion = aporte_de_actividad(actividad)
        texto = f'Actividad {actividad.codigo_verificador} aprobada. {explicacion}.' if suma else f'Actividad {actividad.codigo_verificador} aprobada, pero {explicacion}.'
        (messages.success if suma else messages.warning)(request, texto + extra)
    else:
        messages.success(request, f'Actividad {actividad.codigo_verificador}: {actividad.get_estado_display()}.{extra}')
    if tarea and not tarea.item_id:
        messages.warning(request, AVISO_SIN_ITEM)
    return redirect('actividad_detalle', codigo=codigo)


MENSAJE_INGRESO_NO_DISPONIBLE = 'Solo se ingresa así al Tubo una actividad aprobada, sin tarea vinculada y de un período abierto.'


def _puede_ingresar_aprobada(user, actividad):
    """Si el usuario puede ingresar al Tubo, desde su ficha, una actividad ya aprobada que aún no tiene tarea."""
    return (puede_ingresar_al_revisar(user) and actividad.estado == 'aprobada' and not actividad.compromiso_id
            and actividad.item_id is not None and actividad.item.periodo.estado != 'cerrado')


@login_required
def actividad_ingresar_tubo(request, codigo):
    """Ingresa al Tubo una actividad ya aprobada que no se ingresó al registrarla ni al revisarla.

    Lo hacen Administrador, Coordinador o Delegado (permisos.puede_ingresar_al_revisar), dentro de su ámbito. La tarea
    queda a cargo del autor de la actividad, como al aprobar, y el primer historial y la auditoría nombran a quien
    decidió el ingreso. La actividad sigue aprobada y bloqueada: solo se le vincula la tarea."""
    if request.method != 'POST':
        return redirect('actividad_detalle', codigo=codigo)
    if not puede_ingresar_al_revisar(request.user):
        registrar_acceso_denegado(request, 'Actividad', codigo, 'perfil sin ingreso al Tubo')
        messages.error(request, 'Solo Administrador, Coordinador o Delegado ingresan actividades al Tubo.')
        return redirect('actividad_detalle', codigo=codigo)
    funcionario = _funcionario_requerido(request)
    if funcionario is None:
        return redirect('actividad_detalle', codigo=codigo)
    actividad = _obtener_autorizado(request, _actividades_autorizadas(request.user), 'Actividad', codigo_verificador=codigo)
    if not _puede_ingresar_aprobada(request.user, actividad):
        messages.error(request, MENSAJE_INGRESO_NO_DISPONIBLE)
        return redirect('actividad_detalle', codigo=codigo)
    form = IngresoTuboForm(request.POST)
    if not form.is_valid():
        messages.error(request, ' '.join(error for errores in form.errors.values() for error in errores))
        return redirect('actividad_detalle', codigo=codigo)
    try:
        with transaction.atomic():
            tarea = ingresar_actividad(actividad, actividad.funcionario_autor, form.cleaned_data['plazo_tubo'], autor_historial=funcionario)
            Auditoria.registrar_evento(request.user, 'ingresar_tubo', 'Actividad', actividad.codigo_verificador, None, {'tubo': tarea.folio})
    except ValidationError as error:
        messages.error(request, ' '.join(error.messages))
        return redirect('actividad_detalle', codigo=codigo)
    messages.success(request, f'La actividad {actividad.codigo_verificador} ingresó al Tubo con el folio {tarea.folio}.')
    if not tarea.item_id:
        messages.warning(request, AVISO_SIN_ITEM)
    return redirect('actividad_detalle', codigo=codigo)


@login_required
def anular_actividad(request, codigo):
    """Anula la aprobación de una actividad con un motivo; recalcula los indicadores (CU-07.2)."""
    if request.method != 'POST':
        return redirect('actividad_detalle', codigo=codigo)
    if not puede_revisar(request.user):
        registrar_acceso_denegado(request, 'Actividad', codigo)
        return redirect('actividad_detalle', codigo=codigo)
    verificador = _funcionario_requerido(request)
    if verificador is None:
        return redirect('actividad_detalle', codigo=codigo)
    actividad = _obtener_autorizado(request, _actividades_autorizadas(request.user), 'Actividad', codigo_verificador=codigo)
    if actividad.funcionario_autor_id == verificador.pk:
        messages.error(request, MENSAJE_REVISION_PROPIA)
        return redirect('actividad_detalle', codigo=codigo)
    motivo = request.POST.get('motivo', '').strip()
    try:
        with transaction.atomic():
            actividad.anular_aprobacion(motivo, verificador)
            Auditoria.registrar_evento(
                request.user, 'anular_aprobacion', 'Actividad', actividad.codigo_verificador,
                {'estado': 'aprobada'}, {'estado': actividad.estado, 'motivo': motivo},
            )
    except ValidationError as error:
        messages.error(request, ' '.join(error.messages))
    else:
        messages.success(request, f'Se anuló la aprobación de {actividad.codigo_verificador}: ya no suma al avance.')
    return redirect('actividad_detalle', codigo=codigo)


@login_required
def actividad_editar(request, codigo):
    actividad = _obtener_autorizado(request, _actividades_autorizadas(request.user), 'Actividad', codigo_verificador=codigo)
    bloqueo = _bloqueo_actividad(funcionario_de(request.user), actividad, puede_ver_todo(request.user))
    if bloqueo:
        if bloqueo == MENSAJE_SOLO_AUTOR:
            registrar_acceso_denegado(request, 'Actividad', codigo, 'no es el autor')
        messages.error(request, bloqueo)
        return redirect('actividad_detalle', codigo=codigo)
    estado_anterior = actividad.estado
    form = ActividadForm(request.POST or None, instance=actividad, user=request.user, compromisos=_compromisos_autorizados(request.user))
    if request.method == 'POST' and form.is_valid():
        actividad = form.save(commit=False)
        # Corregir una actividad rechazada o con más antecedentes solicitados la devuelve a la cola de revisión.
        devuelta_a_revision = estado_anterior in Actividad.ESTADOS_CORREGIBLES
        if devuelta_a_revision:
            actividad.estado = 'pendiente'
        try:
            with transaction.atomic():
                actividad.save()
                if devuelta_a_revision:
                    actividad.evidencias.exclude(estado_revision='aprobada').update(estado_revision='pendiente')
                Auditoria.registrar_evento(
                    request.user, 'editar', 'Actividad', actividad.codigo_verificador,
                    {'estado': estado_anterior}, {'campos': form.changed_data, 'estado': actividad.estado},
                )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, f'Actividad {actividad.codigo_verificador} actualizada.')
            return redirect('actividad_detalle', codigo=actividad.codigo_verificador)
    return render(request, 'delegaciones_app/actividad_form.html', {
        'form': form,
        'titulo': f'Modificar actividad {actividad.codigo_verificador}',
        'actividad': actividad,
    })


@login_required
def actividad_eliminar(request, codigo):
    """Elimina la actividad y sus evidencias tras confirmar. Exige el permiso delete_actividad (Coordinador o
    Administrador): es una operación crítica que el perfil mínimo no hace (CU-26.1)."""
    actividad = _obtener_autorizado(request, _actividades_autorizadas(request.user), 'Actividad', codigo_verificador=codigo)
    if not puede_eliminar_actividad(request.user):
        registrar_acceso_denegado(request, 'Actividad', codigo, 'permiso insuficiente')
        messages.error(request, MENSAJE_SIN_PERMISO_ELIMINAR)
        return redirect('actividad_detalle', codigo=codigo)
    bloqueo = _bloqueo_actividad(funcionario_de(request.user), actividad, puede_ver_todo(request.user))
    if bloqueo:
        if bloqueo == MENSAJE_SOLO_AUTOR:
            registrar_acceso_denegado(request, 'Actividad', codigo, 'no es el autor')
        messages.error(request, bloqueo)
        return redirect('actividad_detalle', codigo=codigo)
    # Evidencia usa on_delete=CASCADE: borrar la actividad borra también sus evidencias.
    total_evidencias = actividad.evidencias.count()
    if request.method == 'POST':
        with transaction.atomic():
            Auditoria.registrar_evento(
                request.user, 'eliminar', 'Actividad', actividad.codigo_verificador,
                {'delegacion': actividad.delegacion.nombre, 'evidencias_eliminadas': total_evidencias},
            )
            actividad.delete()
        messages.success(request, f'Actividad {codigo} eliminada junto con {total_evidencias} evidencia(s).')
        return redirect(_url_de_lista(request, 'actividades'))
    return render(request, 'delegaciones_app/actividad_confirmar_eliminar.html', {
        'actividad': actividad,
        'total_evidencias': total_evidencias,
    })


@login_required
def compromiso_nuevo(request):
    if not puede_crear_tarea(request.user):
        return _denegar(request, 'rol insuficiente', 'Compromiso')
    funcionario = _funcionario_requerido(request)
    if funcionario is None:
        return redirect('inicio')
    tipo = request.GET.get('tubo') if request.GET.get('tubo') in dict(Compromiso.TIPOS) else 'solicitud'
    form = CompromisoForm(request.POST or None, user=request.user, initial={'delegacion': request.GET.get('delegacion'), 'tipo': tipo})
    if request.method == 'POST' and form.is_valid():
        compromiso = form.save(commit=False)
        if not puede_ver_todo(request.user):
            compromiso.funcionario_responsable = funcionario
        compromiso.folio = Compromiso.generar_folio(compromiso.tipo)
        with transaction.atomic():
            compromiso.save()
            compromiso.registrar_historial(funcionario, '', 'Creación de la tarea' if compromiso.tipo == 'solicitud' else 'Ingreso de la carta')
            Auditoria.registrar_evento(request.user, 'crear', 'Compromiso', compromiso.folio, None, {'delegacion': compromiso.delegacion.nombre, 'tipo': compromiso.tipo})
        messages.success(request, f'{"Carta registrada" if compromiso.tipo == "carta" else "Tarea creada"} con folio {compromiso.folio}.')
        if compromiso.tipo == 'solicitud' and not compromiso.item_id:
            messages.warning(request, 'La tarea no tiene ítem medible: aunque se confirme como Realizada, no suma al porcentaje de la delegación.')
        return redirect(f'{reverse("agenda")}?tubo=carta' if compromiso.tipo == 'carta' else 'agenda')
    titulo = 'Registrar carta en el Tubo de cartas' if tipo == 'carta' else 'Agregar al tubo de trabajo'
    return render(request, 'delegaciones_app/compromiso_form.html', {'form': form, 'titulo': titulo, 'asigna': puede_ver_todo(request.user)})


@login_required
def compromiso_estado(request, pk, estado):
    if request.method != 'POST' or estado not in {'ingresado', 'pendiente', 'proceso', 'realizado'}:
        return redirect(_url_de_lista(request, 'agenda'))
    funcionario = _funcionario_requerido(request)
    if funcionario is None:
        return redirect(_url_de_lista(request, 'agenda'))
    compromiso = _obtener_autorizado(request, _compromisos_autorizados(request.user), 'Compromiso', pk=pk)
    # Confirmar (llevar a «Realizada») lo hacen el Delegado y la coordinación, también en tareas de otro responsable de
    # su ámbito; el Profesional avanza las suyas hasta «En proceso».
    confirma = estado == 'realizado' and puede_confirmar_tarea(request.user)
    if estado == 'realizado' and not confirma and _editor_de_compromisos(request.user)(compromiso):
        registrar_acceso_denegado(request, 'Compromiso', compromiso.folio, 'confirmación reservada')
        messages.error(request, MENSAJE_CONFIRMA_DELEGADO)
        return redirect(_url_de_lista(request, 'agenda'))
    if not confirma and _denegar_edicion_de_tarea(request, compromiso):
        return redirect(_url_de_lista(request, 'agenda'))
    anterior = compromiso.estado
    observacion = request.POST.get('observacion', '').strip()
    try:
        with transaction.atomic():
            compromiso.set_estado(estado, funcionario, observacion or None)
            nuevo = {'estado': estado, 'observacion': observacion} if observacion else estado
            Auditoria.registrar_evento(request.user, 'cambio_estado', 'Compromiso', compromiso.folio, anterior, nuevo)
    except ValidationError as error:
        messages.error(request, ' '.join(error.messages))
    else:
        messages.success(request, f'La tarea {compromiso.folio} cambió a {compromiso.get_estado_display()}.')
    # Desde la ficha de la tarea se vuelve a la ficha, para ver el cambio en su historial.
    if request.POST.get('volver') == 'ficha':
        return redirect('compromiso_detalle', pk=compromiso.pk)
    return redirect(_url_de_lista(request, 'agenda'))


MENSAJE_SOLO_RESPONSABLE = 'No tienes permiso para modificar esta tarea: lo hace su responsable o la coordinación.'
MENSAJE_TAREA_CERRADA = 'La tarea ya está realizada: queda cerrada y solo la coordinación puede reabrirla.'
MENSAJE_CONFIRMA_DELEGADO = ('Marcar una tarea como Realizada lo confirma el Delegado de tu delegación o la coordinación. '
                             'Déjala En proceso con una observación de lo que hiciste.')


def _estados_de_tarea(user):
    """Función que da los estados a los que el usuario puede llevar cada tarea: los botones del Tubo.

    Quien modifica la tarea (su responsable o la coordinación) la avanza; «Realizada» solo aparece si además puede
    confirmar (permisos.puede_confirmar_tarea). El Delegado confirma también las tareas de los demás responsables de
    su delegación, sin poder cambiarles otro estado."""
    editor, confirma = _editor_de_compromisos(user), puede_confirmar_tarea(user)

    def estados(compromiso):
        permitidos = compromiso.estados_permitidos()
        if editor(compromiso):
            return [(valor, etiqueta) for valor, etiqueta in permitidos if confirma or valor != 'realizado']
        if confirma:
            return [(valor, etiqueta) for valor, etiqueta in permitidos if valor == 'realizado']
        return []
    return estados


def _editor_de_compromisos(user):
    """Función que dice si el usuario modifica una tarea (sus datos y su estado).

    Todos los funcionarios de la delegación consultan el Tubo, pero cada uno modifica solo sus propios registros
    mientras no estén cerrados (realizados); la coordinación modifica todos y es la única que reabre uno realizado.
    Consulta los roles una sola vez para toda una lista."""
    if puede_ver_todo(user):
        return lambda compromiso: True
    funcionario = funcionario_de(user)
    if funcionario is None or not tiene_rol(user, DELEGADO, FUNCIONARIO):
        return lambda compromiso: False
    return lambda compromiso: compromiso.funcionario_responsable_id == funcionario.pk and compromiso.estado != 'realizado'


def _denegar_edicion_de_tarea(request, compromiso):
    """True (y deja el aviso y la auditoría) si el usuario no puede modificar la tarea ni cambiar su estado."""
    if _editor_de_compromisos(request.user)(compromiso):
        return False
    cerrada = compromiso.estado == 'realizado' and compromiso.funcionario_responsable_id == getattr(funcionario_de(request.user), 'pk', None)
    registrar_acceso_denegado(request, 'Compromiso', compromiso.folio, 'tarea realizada' if cerrada else 'no es el responsable')
    messages.error(request, MENSAJE_TAREA_CERRADA if cerrada else MENSAJE_SOLO_RESPONSABLE)
    return True


@login_required
def compromiso_editar(request, pk):
    compromiso = _obtener_autorizado(request, _compromisos_autorizados(request.user), 'Compromiso', pk=pk)
    if _denegar_edicion_de_tarea(request, compromiso):
        return redirect(_url_de_lista(request, 'agenda'))
    form = CompromisoForm(request.POST or None, instance=compromiso, user=request.user)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                compromiso = form.save()
                Auditoria.registrar_evento(request.user, 'editar', 'Compromiso', compromiso.folio, None, {'campos': form.changed_data})
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, f'Tarea {compromiso.folio} actualizada.')
            return redirect(_url_de_lista(request, 'agenda'))
    return render(request, 'delegaciones_app/compromiso_form.html', {
        'form': form,
        'titulo': f'Modificar tarea {compromiso.folio}',
        'compromiso': compromiso,
        'asigna': puede_ver_todo(request.user),
    })


@login_required
def compromiso_detalle(request, pk):
    """Ficha de una tarea del Tubo con su historial: quién la ingresó y cada cambio de estado, con su autor, fecha y
    observación. La consulta quien ve la tarea en el Tubo (toda su delegación y la coordinación)."""
    compromiso = _obtener_autorizado(request, _compromisos_autorizados(request.user).select_related('item', 'organizacion'), 'Compromiso', pk=pk)
    compromiso.estado_display, compromiso.estado_class = situacion_de_plazo(compromiso)
    etiquetas = dict(Compromiso.ESTADOS)
    historial = [
        {'registro': registro, 'anterior': etiquetas.get(registro.estado_anterior, registro.estado_anterior), 'nuevo': etiquetas.get(registro.estado_nuevo, registro.estado_nuevo)}
        for registro in compromiso.historial.select_related('autor').order_by('fecha', 'pk')
    ]
    return render(request, 'delegaciones_app/compromiso_detalle.html', {
        'compromiso': compromiso,
        'historial': historial,
        # Registros que originaron la tarea, si el usuario puede verlos.
        'actividades': _actividades_autorizadas(request.user).filter(compromiso=compromiso),
        'botones_estado': _estados_de_tarea(request.user)(compromiso),
        'puede_modificar': _editor_de_compromisos(request.user)(compromiso),
        'plazo_form': PlazoTareaForm(initial={'fecha_comprometida': compromiso.fecha_comprometida}) if _puede_cambiar_plazo(request.user, compromiso) else None,
        'puede_eliminar': puede_ver_todo(request.user),
        'confirma_tareas': puede_confirmar_tarea(request.user),
        'url_lista': _url_de_lista(request, 'agenda'),
    })


def _puede_cambiar_plazo(user, compromiso):
    """El plazo de una tarea abierta lo mueven el Delegado (en su delegación) y la coordinación, no el Profesional."""
    return puede_confirmar_tarea(user) and compromiso.estado != 'realizado'


@login_required
def compromiso_plazo(request, pk):
    """Cambia el plazo de una tarea con su motivo. Queda en el historial (sin cambio de estado) y en la auditoría."""
    compromiso = _obtener_autorizado(request, _compromisos_autorizados(request.user), 'Compromiso', pk=pk)
    if request.method != 'POST':
        return redirect('compromiso_detalle', pk=pk)
    if not _puede_cambiar_plazo(request.user, compromiso):
        registrar_acceso_denegado(request, 'Compromiso', compromiso.folio, 'cambio de plazo reservado')
        messages.error(request, 'El plazo de una tarea abierta lo cambia el Delegado de la delegación o la coordinación.')
        return redirect('compromiso_detalle', pk=pk)
    funcionario = _funcionario_requerido(request)
    if funcionario is None:
        return redirect('compromiso_detalle', pk=pk)
    form = PlazoTareaForm(request.POST)
    if not form.is_valid():
        messages.error(request, ' '.join(error for errores in form.errors.values() for error in errores))
        return redirect('compromiso_detalle', pk=pk)
    anterior, nuevo = compromiso.fecha_comprometida, form.cleaned_data['fecha_comprometida']
    with transaction.atomic():
        compromiso.fecha_comprometida = nuevo
        compromiso.save(update_fields=['fecha_comprometida'])
        compromiso.registrar_historial(funcionario, compromiso.estado, f'Plazo cambiado del {anterior:%d-%m-%Y} al {nuevo:%d-%m-%Y}: {form.cleaned_data["motivo"]}')
        Auditoria.registrar_evento(request.user, 'cambiar_plazo', 'Compromiso', compromiso.folio, anterior.isoformat(), nuevo.isoformat())
    messages.success(request, f'El plazo de la tarea {compromiso.folio} quedó para el {nuevo:%d-%m-%Y}.')
    return redirect('compromiso_detalle', pk=pk)


@login_required
def compromiso_eliminar(request, pk):
    if not puede_ver_todo(request.user):
        registrar_acceso_denegado(request, 'Compromiso', str(pk), 'rol insuficiente')
        messages.error(request, 'Solo administración o coordinación puede eliminar tareas.')
        return redirect('agenda')
    compromiso = get_object_or_404(Compromiso, pk=pk)
    motivo = compromiso.motivo_no_eliminable()
    if request.method == 'POST':
        folio = compromiso.folio
        try:
            with transaction.atomic():
                compromiso.delete()
                Auditoria.registrar_evento(request.user, 'eliminar', 'Compromiso', folio, {'delegacion': compromiso.delegacion.nombre})
        except ValidationError as error:
            messages.error(request, ' '.join(error.messages))
        else:
            messages.success(request, f'Tarea {folio} eliminada.')
        return redirect(_url_de_lista(request, 'agenda'))
    return render(request, 'delegaciones_app/compromiso_confirmar_eliminar.html', {
        'compromiso': compromiso,
        'bloqueo': motivo,
    })


def _responsables_visibles(user):
    """Funcionarios que el usuario puede elegir en el filtro «Funcionario» del Tubo (los de su ámbito)."""
    funcionarios = Funcionario.objects.filter(estado=True).select_related('delegacion').order_by('nombre')
    if puede_ver_todo(user):
        return funcionarios
    propia = delegacion_propia(user)
    return funcionarios.filter(delegacion=propia) if propia else funcionarios.none()


@login_required
def agenda(request):
    """Tubo de seguimiento (solicitudes) o Tubo de cartas, según ?tipo=. Toda la delegación lo consulta."""
    _recordar_filtros(request, 'agenda')
    delegacion_id = request.GET.get('delegacion')
    estado = request.GET.get('estado')
    query = request.GET.get('q', '').strip()
    tipo = request.GET.get('tubo') if request.GET.get('tubo') in dict(Compromiso.TIPOS) else 'solicitud'
    filtros = request.GET.copy()
    filtros['tubo'] = tipo
    compromisos = list(filtrar_compromisos(_compromisos_autorizados(request.user), filtros).select_related('vecino'))
    puede_modificar, estados_de = _editor_de_compromisos(request.user), _estados_de_tarea(request.user)
    for compromiso in compromisos:
        compromiso.estado_display, compromiso.estado_class = situacion_de_plazo(compromiso)
        compromiso.puede_modificar = puede_modificar(compromiso)
        compromiso.botones_estado = estados_de(compromiso)
    resumen_responsables, resumen_total = resumen_por_responsable(compromisos)
    # Búsqueda dinámica: al escribir, el navegador pide solo el tablero (parcial=1) y lo reemplaza sin recargar.
    plantilla = 'delegaciones_app/_tubo_resultados.html' if request.GET.get('parcial') == '1' else 'delegaciones_app/agenda.html'
    return render(request, plantilla, {
        'tipo_tubo': tipo,
        'es_cartas': tipo == 'carta',
        'responsables_filtro': _responsables_visibles(request.user),
        'compromisos': compromisos,
        'delegaciones_filtro': _delegaciones_visibles(request.user),
        'estado_filtro': estado or '',
        'estados_filtro': Compromiso.ESTADOS,
        'puede_crear_compromiso': puede_crear_tarea(request.user),
        'confirma_tareas': puede_confirmar_tarea(request.user),
        'puede_eliminar_compromiso': puede_ver_todo(request.user),
        'delegacion_filtro': delegacion_id or '',
        'filtros': request.GET,
        'resumen_responsables': resumen_responsables,
        'resumen_total': resumen_total,
        'plazos_filtro': PLAZOS,
        'query': query,
        'proximos': sum(1 for item in compromisos if item.estado != 'realizado' and not item.vencido),
        'por_vencer': sum(1 for item in compromisos if item.proximo_a_vencer),
        'dias_alerta': settings.COMPROMISO_DIAS_ALERTA,
        'vencidos': sum(1 for item in compromisos if item.vencido),
        'realizados': sum(1 for item in compromisos if item.estado == 'realizado'),
    })


@rol_requerido(ADMINISTRADOR, COORDINADOR)
def delegados(request):
    """Coordinación: delegados de cada delegación, su carga de trabajo y su asignación.

    Es la función propia del coordinador frente al delegado: el delegado trabaja su delegación;
    el coordinador ve todas y asigna (o cambia) el delegado de cada una con AsignarDelegadoForm.
    """
    form = AsignarDelegadoForm(request.POST or None)
    candidatos = form.fields['funcionario'].queryset
    if request.method == 'POST' and form.is_valid():
        funcionario, delegacion = form.cleaned_data['funcionario'], form.cleaned_data['delegacion']
        anterior = funcionario.delegacion.nombre if funcionario.delegacion_id else None
        with transaction.atomic():
            funcionario.delegacion = delegacion
            funcionario.save(update_fields=['delegacion'])
            Auditoria.registrar_evento(request.user, 'asignar_delegado', 'Funcionario', funcionario.identificador_institucional, {'delegacion': anterior}, {'delegacion': delegacion.nombre})
        messages.success(request, f'{funcionario.nombre} quedó asignado a la delegación {delegacion.nombre}.')
        return redirect('delegados')

    periodo = periodo_vigente()
    cumplimiento = {fila['nombre']: fila for fila in resultados_por_delegacion(periodo)} if periodo else {}
    abiertos = list(Compromiso.objects.exclude(estado='realizado').only('delegacion_id', 'fecha_comprometida', 'estado'))
    pendientes = dict(Actividad.objects.filter(estado='pendiente').values_list('delegacion').annotate(total=Count('pk')).order_by())
    filas = []
    for delegacion in Delegacion.objects.filter(estado=True):
        propios = [c for c in abiertos if c.delegacion_id == delegacion.pk]
        filas.append({
            'delegacion': delegacion,
            'delegados': [f for f in candidatos if f.delegacion_id == delegacion.pk],
            'compromisos_abiertos': len(propios),
            'compromisos_vencidos': sum(1 for c in propios if c.vencido),
            'actividades_pendientes': pendientes.get(delegacion.pk, 0),
            'cumplimiento': cumplimiento.get(delegacion.nombre),
        })
    return render(request, 'delegaciones_app/delegados.html', {
        'form': form,
        'filas': filas,
        'candidatos': candidatos,
        'sin_delegacion': [f for f in candidatos if not f.delegacion_id],
        'periodo': periodo,
    })


def institucional(request):
    delegaciones = [
        ('Avenida del Mar', 'Borde costero, turismo, residencial y servicios', 'Coordinación estacional, espacios públicos, seguridad y prevención.'),
        ('Centro', 'Centro histórico, administrativo, comercial y patrimonial', 'Atención territorial, convivencia urbana y gestión del espacio público.'),
        ('La Antena', 'Sector urbano oriental y barrios asociados', 'Participación vecinal, apoyo social y coordinación de servicios.'),
        ('Las Compañías', 'Sector urbano norte de alta densidad', 'Gestión comunitaria, acceso a programas y operativos sociales.'),
        ('La Pampa', 'Sector urbano sur y áreas residenciales', 'Asistencia social, subsidios, aseo, alumbrado y plazas.'),
        ('Rural', 'Localidades y comunidades rurales dispersas', 'Acercamiento de servicios, emergencias y coordinación intersectorial.'),
    ]
    return render(request, 'delegaciones_app/institucional.html', {
        'delegaciones': delegaciones,
        'poblacion': '250.141',
        'urbano': '88,0 %',
        'rural': '12,0 %',
        'fuente_poblacion': 'Censo de Población y Vivienda 2024, INE',
    })


@login_required
def ajuste_nuevo(request):
    if not request.user.has_perm('delegaciones_app.add_ajuste'):
        registrar_acceso_denegado(request, 'Ajuste', request.path, 'permiso insuficiente')
        raise Http404('Recurso no encontrado.')
    funcionario = _funcionario_requerido(request)
    if not funcionario:
        return redirect('inicio')
    form = AjusteForm(request.POST or None, request.FILES or None, user=request.user)
    if request.method == 'POST' and form.is_valid():
        ajuste = form.save(commit=False)
        ajuste.informado_por = funcionario
        ajuste.save()
        Auditoria.registrar_evento(request.user, 'informar_ajuste', 'Ajuste', ajuste.pk, None, {'tipo': ajuste.tipo})
        messages.success(request, 'El ajuste fue informado y quedó pendiente de validación.')
        return redirect('inicio')
    return render(request, 'delegaciones_app/formulario_nuevo.html', {'form': form, 'titulo': 'Informar felicitación o reclamo'})


@login_required
def ajuste_decidir(request, pk, decision):
    if not request.user.has_perm('delegaciones_app.change_ajuste'):
        registrar_acceso_denegado(request, 'Ajuste', str(pk), 'permiso insuficiente')
        raise Http404('Recurso no encontrado.')
    funcionario = _funcionario_requerido(request)
    if not funcionario:
        return redirect('inicio')
    lista = reverse('mantenedor_lista', args=['ajustes'])
    ajuste = get_object_or_404(Ajuste, pk=pk, estado='informado')
    if request.method != 'POST' or decision not in ('aplicar', 'rechazar'):
        return redirect(lista)
    ajuste.estado = 'aplicado' if decision == 'aplicar' else 'rechazado'
    ajuste.aplicado_por = funcionario
    ajuste.aplicado_en = timezone.now()
    try:
        with transaction.atomic():
            ajuste.save(update_fields=['estado', 'aplicado_por', 'aplicado_en'])
            Auditoria.registrar_evento(request.user, f'{decision}_ajuste', 'Ajuste', ajuste.pk, {'estado': 'informado'}, {'estado': ajuste.estado})
    except ValidationError as error:
        # RN-013: el ajuste de un período cerrado no se decide.
        messages.error(request, ' '.join(error.messages))
        return redirect(lista)
    messages.success(request, f'El ajuste fue {ajuste.get_estado_display().lower()}.')
    return redirect(lista)


@login_required
def ausencia_nueva(request):
    if not request.user.has_perm('delegaciones_app.add_ausencia'):
        registrar_acceso_denegado(request, 'Ausencia', request.path, 'permiso insuficiente')
        raise Http404('Recurso no encontrado.')
    funcionario = _funcionario_requerido(request)
    if not funcionario:
        return redirect('inicio')
    form = AusenciaForm(request.POST or None, user=request.user)
    if request.method == 'POST' and form.is_valid():
        ausencia = form.save(commit=False)
        ausencia.registrada_por = funcionario
        ausencia.save()
        Auditoria.registrar_evento(request.user, 'crear', 'Ausencia', ausencia.pk, None, {'funcionario': ausencia.funcionario_id, 'tipo': ausencia.tipo})
        messages.success(request, 'La ausencia fue registrada.')
        return redirect('semaforo')
    return render(request, 'delegaciones_app/formulario_nuevo.html', {'form': form, 'titulo': 'Registrar ausencia'})


@login_required
def caso_social_nuevo(request):
    if not request.user.has_perm('delegaciones_app.add_casosocial'):
        registrar_acceso_denegado(request, 'CasoSocial', request.path, 'permiso insuficiente')
        raise Http404('Recurso no encontrado.')
    funcionario = _funcionario_requerido(request)
    if not funcionario:
        return redirect('inicio')
    form = CasoSocialForm(request.POST or None, user=request.user)
    if request.method == 'POST' and form.is_valid():
        caso = form.save(commit=False)
        caso.funcionario = funcionario
        if CasoSocial.objects.filter(funcionario=funcionario, nombre_usuario=caso.nombre_usuario).count() >= 3:
            form.add_error('nombre_usuario', 'Este usuario ya tiene el máximo de tres gestiones.')
        else:
            try:
                with transaction.atomic():
                    caso.save()
                    tarea = ingresar_caso_social(caso, funcionario, form.cleaned_data.get('plazo_tubo')) if form.cleaned_data.get('ingresar_al_tubo') else None
                    Auditoria.registrar_evento(request.user, 'crear', 'CasoSocial', caso.pk, None,
                                               {'tipo': caso.tipo, 'etapa': caso.etapa, 'tubo': tarea.folio if tarea else None})
            except ValidationError as error:
                form.add_error('ingresar_al_tubo', error)
            else:
                extra = f' Ingresó al Tubo con el folio {tarea.folio}.' if tarea else ''
                messages.success(request, f'La gestión social fue registrada.{extra}')
                if tarea and not tarea.item_id:
                    messages.warning(request, AVISO_SIN_ITEM)
                return redirect('casos_sociales')
    return render(request, 'delegaciones_app/formulario_nuevo.html', {'form': form, 'titulo': 'Registrar atención social'})


def _casos_autorizados(user):
    """Gestiones sociales visibles: todas para coordinación; las de la delegación para el delegado; las propias para el resto."""
    casos = CasoSocial.objects.select_related('funcionario__delegacion', 'compromiso', 'vecino').order_by('-creado')
    if puede_ver_todo(user):
        return casos
    funcionario = funcionario_de(user)
    if funcionario is None:
        return casos.none()
    if tiene_rol(user, DELEGADO) and funcionario.delegacion_id:
        return casos.filter(funcionario__delegacion_id=funcionario.delegacion_id)
    return casos.filter(funcionario=funcionario)


@login_required
def casos_sociales(request):
    """Lista de gestiones sociales con su vínculo al Tubo; cada funcionario modifica solo las suyas."""
    if not (request.user.has_perm('delegaciones_app.view_casosocial') or request.user.has_perm('delegaciones_app.add_casosocial')):
        registrar_acceso_denegado(request, 'CasoSocial', request.path, 'permiso insuficiente')
        raise Http404('Recurso no encontrado.')
    casos = _casos_autorizados(request.user)
    query = request.GET.get('q', '').strip()
    if query:
        casos = casos.filter(Q(nombre_usuario__icontains=query) | Q(subtipo__icontains=query) | Q(vecino__rut__icontains=normalizar_rut(query) or query))
    propio = funcionario_de(request.user)
    casos = list(casos)
    for caso in casos:
        caso.puede_modificar = bool(propio) and caso.funcionario_id == propio.pk and request.user.has_perm('delegaciones_app.change_casosocial')
        caso.lista_plazos = caso.plazos()
    return render(request, 'delegaciones_app/casos_sociales.html', {
        'casos': casos, 'query': query, 'puede_crear': request.user.has_perm('delegaciones_app.add_casosocial'),
        'plazo_visita': CasoSocial.PLAZO_PROGRAMAR_VISITA, 'plazo_informe': CasoSocial.PLAZO_INFORME_TRAS_VISITA,
        'plazo_total': CasoSocial.PLAZO_TOTAL_INFORME,
    })


@login_required
def caso_social_editar(request, pk):
    caso = _obtener_autorizado(request, _casos_autorizados(request.user), 'CasoSocial', pk=pk)
    propio = funcionario_de(request.user)
    if not (propio and caso.funcionario_id == propio.pk and request.user.has_perm('delegaciones_app.change_casosocial')):
        registrar_acceso_denegado(request, 'CasoSocial', str(pk), 'no es el autor')
        messages.error(request, 'Solo quien registró la gestión social puede modificarla.')
        return redirect('casos_sociales')
    form = CasoSocialForm(request.POST or None, instance=caso, user=request.user)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                caso = form.save()
                tarea = ingresar_caso_social(caso, propio, form.cleaned_data.get('plazo_tubo')) if form.cleaned_data.get('ingresar_al_tubo') else None
                Auditoria.registrar_evento(request.user, 'editar', 'CasoSocial', caso.pk, None, {'campos': form.changed_data, 'tubo': tarea.folio if tarea else None})
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, 'La gestión social fue actualizada.')
            if tarea and not tarea.item_id:
                messages.warning(request, AVISO_SIN_ITEM)
            return redirect('casos_sociales')
    return render(request, 'delegaciones_app/formulario_nuevo.html', {'form': form, 'titulo': 'Modificar gestión social'})


@login_required
def vecino_buscar(request):
    """Autocompletado: datos de un vecino registrado por su RUT o su id, dentro del ámbito del usuario (JSON)."""
    if not request.user.has_perm('delegaciones_app.view_vecino'):
        return JsonResponse({'encontrado': False}, status=403)
    vecinos = Vecino.objects.filter(activo=True).select_related('territorio__delegacion')
    if not puede_ver_todo(request.user):
        propia = delegacion_propia(request.user)
        vecinos = vecinos.filter(territorio__delegacion=propia) if propia else vecinos.none()
    rut, pk = request.GET.get('rut', ''), request.GET.get('id', '')
    if pk.isdigit():
        vecino = vecinos.filter(pk=int(pk)).first()
    elif es_rut_valido(rut):
        vecino = vecinos.filter(rut=normalizar_rut(rut)).first()
    else:
        return JsonResponse({'encontrado': False, 'rut_valido': False})
    if vecino is None:
        return JsonResponse({'encontrado': False, 'rut_valido': True})
    return JsonResponse({
        'encontrado': True, 'id': vecino.pk, 'rut': vecino.rut, 'nombre': vecino.nombre_completo, 'telefono': vecino.telefono,
        'territorio': vecino.territorio.nombre, 'delegacion': vecino.territorio.delegacion.nombre,
    })


@login_required
def comentario_nuevo(request, codigo):
    if not request.user.has_perm('delegaciones_app.add_comentario'):
        registrar_acceso_denegado(request, 'Comentario', codigo, 'permiso insuficiente')
        raise Http404('Recurso no encontrado.')
    funcionario = _funcionario_requerido(request)
    if not funcionario:
        registrar_acceso_denegado(request, 'Comentario', codigo, 'funcionario no asociado')
        raise Http404('Recurso no encontrado.')
    actividad = _obtener_autorizado(request, _actividades_autorizadas(request.user), 'Actividad', codigo_verificador=codigo)
    # La actividad y el autor van en la instancia antes de validar: Comentario.clean exige la actividad.
    form = ComentarioForm(request.POST or None, instance=Comentario(actividad=actividad, autor=funcionario))
    if request.method == 'POST' and form.is_valid():
        comentario = form.save()
        Auditoria.registrar_evento(request.user, 'crear', 'Comentario', comentario.pk, None, {'actividad': codigo})
        return redirect('actividad_detalle', codigo=codigo)
    return render(request, 'delegaciones_app/formulario_nuevo.html', {'form': form, 'titulo': 'Comentar actividad'})
