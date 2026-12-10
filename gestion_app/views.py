from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group, User
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from delegaciones_app import medicion, salon
from . import graficos
from delegaciones_app.alertas import alertas_de
from delegaciones_app.informes import (
    TIPOS_INFORME, filas_de_actividad_reciente, filas_de_actividades, filas_de_compromisos, filas_de_cumplimiento, filas_de_resumen,
    filtrar_actividades, filtrar_compromisos, respuesta_csv, respuesta_excel,
)
from delegaciones_app.medicion import periodo_vigente, periodos_con_indicadores, promedio_general, resultados_por_delegacion, resultados_por_persona
from delegaciones_app.crud import mantenedores_visibles
from delegaciones_app.forms import MensajeDelegadoForm
from delegaciones_app.models import Actividad, Auditoria, Compromiso, Delegacion, Evidencia, Funcionario, MedicionDelegacion, MensajeDelegado, Periodo
from delegaciones_app.permisos import (
    DELEGADO, PERFIL_ADMINISTRADOR, PERFIL_COORDINADOR, PERFIL_DELEGADO, PERFILES, delegacion_propia, funcionario_de, perfil_de, puede_enviar_mensaje, regla_de_mensajes,
    puede_revisar, puede_ver_todo, registrar_acceso_denegado, roles_de,
)
from delegaciones_app.views import _delegaciones_visibles, _responsables_visibles
from delegaciones_app.views import _actividades_autorizadas, _compromisos_autorizados


def _solo_su_delegacion(user, resultados):
    """Resultados por delegación que el usuario puede ver: un delegado ve solo los de su delegación."""
    if puede_ver_todo(user):
        return resultados
    propia = delegacion_propia(user)
    return [fila for fila in resultados if fila['nombre'] == propia.nombre] if propia else []


def _contexto_medicion(request):
    """Datos comunes del dashboard, el semáforo y el resumen: período elegido y resultados por delegación."""
    periodo = periodo_vigente(request.GET.get('periodo'))
    texto = request.GET.get('q', '').strip()
    return {
        'periodo': periodo,
        'periodos': periodos_con_indicadores(),
        'query': texto,
        'delegacion_propia': delegacion_propia(request.user),
        'delegaciones': _solo_su_delegacion(request.user, resultados_por_delegacion(periodo, texto)),
        'hoy': timezone.localdate(),
        'esperado': periodo.porcentaje_esperado() if periodo else None,
        'tope': periodo.obtener_parametro('maximo_cumplimiento', '120') if periodo else None,
        # PARTE 0.2 e: si la última actividad aprobada del ámbito es de otro período, la pantalla lo dice.
        'aviso_periodo': medicion.aviso_de_periodo(_actividades_autorizadas(request.user), periodo, propia=False),
    }


def _resumen_operacional(user):
    """Cifras de actividades y compromisos dentro del ámbito del usuario, comunes a los tres paneles."""
    actividades = _actividades_autorizadas(user)
    abiertos = list(_compromisos_autorizados(user).exclude(estado='realizado'))
    return {
        'actividades_total': actividades.count(),
        'actividades_pendientes': actividades.filter(estado='pendiente').count(),
        'actividades_aprobadas': actividades.filter(estado='aprobada').count(),
        'compromisos_abiertos': len(abiertos),
        'compromisos_vencidos': sum(1 for c in abiertos if c.vencido),
        'compromisos_por_vencer': sum(1 for c in abiertos if not c.vencido and c.proximo_a_vencer),
    }


def _avance_personal(funcionario, periodo, hoy=None):
    """Metas, gráficos y análisis del funcionario en el período (PARTE A), comunes al panel y a «Mi ficha».

    Reutiliza medicion.ficha_personal (vía metas_del_periodo) y los gráficos de graficos.py: la dona del cumplimiento,
    la dona de sus actividades del período por estado (los estados de carga_de_trabajo) y la tendencia semanal.
    """
    hoy = hoy or timezone.localdate()
    datos = medicion.metas_del_periodo(funcionario, periodo, hoy)
    actividades = Actividad.objects.filter(funcionario_autor=funcionario, item__periodo=periodo)
    hasta = min(periodo.fecha_termino, max(hoy, periodo.fecha_inicio))
    analisis = medicion.analisis_de_avance(datos, periodo, hoy)
    datos.update({
        'torta_cumplimiento': graficos.torta_de_cumplimiento(datos['cumplimiento_total']) if datos['filas'] else None,
        'torta_estados': graficos.torta_de_estados(actividades),
        'tendencia_propia': graficos.tendencia_semanal(actividades, periodo.fecha_inicio, hasta),
        'analisis': analisis,
        'resumen_analisis': medicion.resumen_de_avance(analisis),
    })
    return datos


@login_required
def panel(request):
    """Panel de inicio según el perfil autenticado (Administrador, Coordinador, Delegado o Funcionario).

    Cada perfil ve un panel distinto: el administrador, la visión global con todos los mantenedores,
    las transacciones y la gestión de usuarios; el coordinador, los mantenedores y transacciones que
    sus permisos autorizan, todas las delegaciones con su delegado y la información operacional; el
    delegado, su delegación (lo que debe revisar, su tubo de trabajo y sus métricas); el funcionario, sus funciones.
    """
    user = request.user
    perfil = perfil_de(user)
    contexto = {
        'perfil': perfil,
        'funcionario': funcionario_de(user),
        'roles': sorted(roles_de(user)),
        'alertas': alertas_de(user)[:5],
        **_resumen_operacional(user),
    }
    propio = contexto['funcionario']
    if perfil in (PERFIL_ADMINISTRADOR, PERFIL_COORDINADOR, PERFIL_DELEGADO) or propio is None:
        contexto['aviso_periodo'] = medicion.aviso_de_periodo(_actividades_autorizadas(user), periodo_vigente(), propia=False)
    else:
        contexto['aviso_periodo'] = medicion.aviso_de_periodo(Actividad.objects.filter(funcionario_autor=propio), periodo_vigente())
    if perfil in (PERFIL_ADMINISTRADOR, PERFIL_COORDINADOR):
        periodo = periodo_vigente()
        delegaciones = resultados_por_delegacion(periodo) if periodo else []
        delegados = {}
        for delegado in Funcionario.objects.filter(estado=True, roles__nombre_rol=DELEGADO, delegacion__isnull=False).select_related('delegacion').distinct():
            delegados.setdefault(delegado.delegacion.nombre, []).append(delegado.nombre)
        for fila in delegaciones:
            fila['delegados'] = ', '.join(delegados.get(fila['nombre'], []))
        contexto.update({
            'mantenedores': [m for m in mantenedores_visibles(user) if m['permitido']],
            'periodo': periodo,
            'delegaciones': delegaciones,
            'promedio': promedio_general(delegaciones),
            'evidencias_pendientes': Evidencia.objects.filter(actividad__in=_actividades_autorizadas(user), estado_revision='pendiente').count(),
        })
    if perfil == PERFIL_ADMINISTRADOR:
        contexto.update({
            'usuarios_activos': User.objects.filter(is_active=True).count(),
            'usuarios_inactivos': User.objects.filter(is_active=False).count(),
            'perfiles': [
                (grupo.name, grupo.user_set.filter(is_active=True).count())
                for grupo in sorted(Group.objects.filter(name__in=PERFILES), key=lambda g: PERFILES.index(g.name))
            ],
            'funcionarios_activos': Funcionario.objects.filter(estado=True).count(),
            'delegaciones_activas': Delegacion.objects.filter(estado=True).count(),
            'periodos_abiertos': Periodo.objects.filter(estado='abierto').count(),
            'auditoria_reciente': Auditoria.objects.select_related('funcionario', 'usuario_maestro').order_by('-pk')[:6],
        })
        plantilla = 'gestion_app/panel_administrador.html'
    elif perfil == PERFIL_COORDINADOR:
        plantilla = 'gestion_app/panel_coordinador.html'
    elif perfil == PERFIL_DELEGADO:
        propia, periodo = delegacion_propia(user), periodo_vigente()
        contexto.update({
            'delegacion_propia': propia,
            'periodo': periodo,
            'resultado_delegacion': _solo_su_delegacion(user, resultados_por_delegacion(periodo))[:1] if periodo and propia else [],
            # Lo que espera su revisión: actividades de su delegación con evidencias pendientes, salvo las propias.
            'por_revisar': list(
                _actividades_autorizadas(user).filter(evidencias__estado_revision='pendiente')
                .exclude(funcionario_autor=contexto['funcionario']).distinct()[:8]
            ),
            'tareas_abiertas': list(_compromisos_autorizados(user).exclude(estado='realizado').order_by('fecha_comprometida')[:8]),
        })
        plantilla = 'gestion_app/panel_delegado.html'
    else:
        propio = contexto['funcionario']
        periodo = periodo_vigente()
        contexto.update({
            'delegacion_propia': delegacion_propia(user),
            'resultado_delegacion': _solo_su_delegacion(user, resultados_por_delegacion(periodo))[:1] if periodo and delegacion_propia(user) else [],
            'mis_actividades': Actividad.objects.filter(funcionario_autor=propio).select_related('delegacion').order_by('-fecha')[:5] if propio else [],
            'mis_compromisos': Compromiso.objects.filter(funcionario_responsable=propio).exclude(estado='realizado').order_by('fecha_comprometida')[:5] if propio else [],
            'puede_revisar': puede_revisar(user),
        })
        if propio:
            # PARTE A: mensajes sin leer de su delegado y sus metas del período vigente (el abierto en que tiene metas).
            periodo_metas = medicion.periodo_de_ficha(propio)
            contexto['mensajes'] = list(MensajeDelegado.objects.filter(destinatario=propio, leido_en__isnull=True).select_related('autor')[:5])
            contexto['periodo_metas'] = periodo_metas
            if periodo_metas:
                contexto['avance'] = _avance_personal(propio, periodo_metas)
        # DEF-22: la tarjeta «Aprobadas» cuenta solo las del período que se está viendo (el de sus metas o el vigente),
        # que son las que suman al avance; las aprobadas de otros períodos se informan aparte.
        periodo_visto = contexto.get('periodo_metas') or periodo
        aprobadas = _actividades_autorizadas(user).filter(estado='aprobada')
        if periodo_visto:
            del_periodo = aprobadas.filter(item__periodo=periodo_visto).count()
            contexto['aprobadas_otros_periodos'] = contexto['actividades_aprobadas'] - del_periodo
            contexto['actividades_aprobadas'] = del_periodo
        contexto['periodo_aprobadas'] = periodo_visto
        plantilla = 'gestion_app/panel_funcionario.html'
    return render(request, plantilla, contexto)


@login_required
def dashboard(request):
    return render(request, 'gestion_app/dashboard.html', _contexto_medicion(request))


@login_required
def semaforo(request):
    contexto = _contexto_medicion(request)
    if puede_ver_todo(request.user):
        contexto['personas'] = resultados_por_persona(contexto['periodo'])
    elif contexto['delegacion_propia']:
        contexto['personas'] = resultados_por_persona(contexto['periodo'], contexto['delegacion_propia'])
    else:
        contexto['personas'] = []
    # A9: el Delegado (a su delegación), el Coordinador y el Administrador envían un mensaje desde la fila de cada uno.
    acepta = regla_de_mensajes(request.user)
    contexto['puede_enviar_mensajes'] = acepta is not None
    for persona in contexto['personas']:
        persona['puede_recibir_mensaje'] = acepta is not None and acepta(persona['funcionario'])
    # Regla 9: el delegado ingresa las ausencias de su equipo desde el semáforo.
    contexto['puede_registrar_ausencia'] = (
        perfil_de(request.user) == PERFIL_DELEGADO and request.user.has_perm('delegaciones_app.add_ausencia')
    )
    return render(request, 'gestion_app/semaforo.html', contexto)


@login_required
def resumen(request):
    contexto = _contexto_medicion(request)
    delegaciones, periodo = contexto['delegaciones'], contexto['periodo']
    promedio = promedio_general(delegaciones)
    contexto.update({
        'promedio': promedio,
        'mejor': max(delegaciones, key=lambda fila: fila['cumplimiento'], default={}),
        'critico': min(delegaciones, key=lambda fila: fila['cumplimiento'], default={}),
        'alcanza_umbral': periodo.alcanza_umbral(promedio) if periodo else None,
        'mediciones_historicas': (
            MedicionDelegacion.objects.select_related('delegacion')
            if puede_ver_todo(request.user) else
            MedicionDelegacion.objects.select_related('delegacion').filter(delegacion=contexto['delegacion_propia'])
            if contexto['delegacion_propia'] else MedicionDelegacion.objects.none()
        )[:12],
    })
    return render(request, 'gestion_app/resumen.html', contexto)


@login_required
def ficha_personal(request):
    """Ficha personal del funcionario: metas, avance, cumplimiento, semáforo, evidencias y compromisos (CU-06, RF-008)."""
    funcionario = funcionario_de(request.user)
    if funcionario is None:
        messages.error(request, 'Tu cuenta no tiene un funcionario asociado, así que no tiene ficha personal.')
        return redirect('inicio')
    periodo = medicion.periodo_de_ficha(funcionario, request.GET.get('periodo'))
    contexto = {
        'funcionario': funcionario,
        'roles': sorted(roles_de(request.user)),
        'periodo': periodo,
        'periodos': medicion.periodos_de(funcionario),
        'hoy': timezone.localdate(),
        'compromisos': medicion.resumen_de_compromisos(funcionario),
    }
    contexto['mensajes_leidos'] = MensajeDelegado.objects.filter(destinatario=funcionario, leido_en__isnull=False).select_related('autor')[:20]
    contexto['mensajes_sin_leer'] = MensajeDelegado.objects.filter(destinatario=funcionario, leido_en__isnull=True).count()
    if periodo:
        # metas_del_periodo es ficha_personal más los mensajes, el ritmo, la proyección y los días restantes (PARTE A).
        avance = _avance_personal(funcionario, periodo)
        contexto.update(avance)
        contexto['avance_graficos'] = avance
        contexto['evidencias'] = medicion.resumen_de_evidencias(funcionario, periodo)
        propias = medicion.actividad_reciente(Actividad.objects.filter(funcionario_autor=funcionario), periodo)
        contexto['reciente'] = propias[0] if propias else None
    return render(request, 'gestion_app/ficha.html', contexto)


@login_required
def informe(request):
    """Informe filtrable de actividades, compromisos o cumplimiento, en pantalla, para imprimir o en CSV (RF-033).

    Solo incluye lo que el usuario ya puede ver en las listas; cada exportación queda en la auditoría.
    """
    tipo = request.GET.get('tipo') if request.GET.get('tipo') in dict(TIPOS_INFORME) else 'actividades'
    formato = request.GET.get('formato')
    periodo = periodo_vigente(request.GET.get('periodo')) if tipo in ('cumplimiento', 'reciente') else None
    if tipo == 'actividades':
        columnas, filas = filas_de_actividades(filtrar_actividades(_actividades_autorizadas(request.user), request.GET))
    elif tipo == 'compromisos':
        columnas, filas = filas_de_compromisos(filtrar_compromisos(_compromisos_autorizados(request.user), request.GET))
    elif tipo == 'resumen':
        columnas, filas = filas_de_resumen(filtrar_compromisos(_compromisos_autorizados(request.user), request.GET))
    elif tipo == 'reciente':
        actividades = filtrar_actividades(_actividades_autorizadas(request.user), {**request.GET.dict(), 'periodo': ''})
        columnas, filas = filas_de_actividad_reciente(medicion.actividad_reciente(actividades, periodo))
    else:
        resultados = _solo_su_delegacion(request.user, resultados_por_delegacion(periodo, ''))
        if request.GET.get('delegacion', '').isdigit():
            elegida = Delegacion.objects.filter(pk=int(request.GET['delegacion'])).first()
            resultados = [fila for fila in resultados if elegida and fila['nombre'] == elegida.nombre]
        columnas, filas = filas_de_cumplimiento(resultados, periodo.porcentaje_esperado() if periodo else '')
    if formato == 'csv':
        Auditoria.registrar_evento(request.user, 'exportar', 'Informe', tipo, None, {'filtros': request.GET.urlencode(), 'filas': len(filas)})
        return respuesta_csv(f'informe_{tipo}_{timezone.localdate():%Y%m%d}.csv', columnas, filas)
    if formato == 'excel':
        Auditoria.registrar_evento(request.user, 'exportar', 'Informe', tipo, None, {'filtros': request.GET.urlencode(), 'filas': len(filas)})
        return respuesta_excel(f'informe_{tipo}_{timezone.localdate():%Y%m%d}.xlsx', columnas, filas)
    parametros = request.GET.copy()
    parametros.pop('formato', None)
    return render(request, 'gestion_app/informe.html', {
        'tipo': tipo, 'nombre_tipo': dict(TIPOS_INFORME)[tipo], 'tipos': TIPOS_INFORME, 'columnas': columnas, 'filas': filas, 'filtros': request.GET,
        'imprimir': formato == 'imprimir', 'consulta': parametros.urlencode(), 'hoy': timezone.localdate(),
        'delegaciones_filtro': _delegaciones_visibles(request.user), 'periodos_filtro': Periodo.objects.order_by('-fecha_inicio'),
        'estados_filtro': Actividad.ESTADOS if tipo in ('actividades', 'reciente') else Compromiso.ESTADOS,
        'periodo_informe': periodo,
    })


@login_required
def alertas(request):
    """Alertas del usuario: vencimientos, evidencias pendientes, ausencia de registros y avance bajo el umbral (RF-037)."""
    lista = alertas_de(request.user)
    return render(request, 'gestion_app/alertas.html', {
        'alertas': lista,
        'peligro': sum(1 for alerta in lista if alerta['nivel'] == 'danger'),
        'advertencia': sum(1 for alerta in lista if alerta['nivel'] == 'warning'),
        'dias_sin_registro': settings.ALERTA_DIAS_SIN_REGISTRO,
        'dias_alerta': settings.COMPROMISO_DIAS_ALERTA,
    })


@login_required
def tablero_analitico(request):
    """Dashboard con gráficos y semáforo por delegación y por funcionario (Evaluación 3).

    Filtros: período, delegación, funcionario y rango de fechas. Todo se limita al ámbito del usuario: el delegado y el
    profesional ven su delegación; la coordinación, todas.
    """
    periodo = periodo_vigente(request.GET.get('periodo'))
    delegaciones_visibles = _delegaciones_visibles(request.user)
    funcionarios_visibles = _responsables_visibles(request.user)
    delegacion = delegaciones_visibles.filter(pk=request.GET['delegacion']).first() if request.GET.get('delegacion', '').isdigit() else None
    funcionario = funcionarios_visibles.filter(pk=request.GET['funcionario']).first() if request.GET.get('funcionario', '').isdigit() else None
    if funcionario and delegacion is None and not puede_ver_todo(request.user):
        delegacion = funcionario.delegacion
    desde, hasta = graficos.rango_de_fechas(request.GET, periodo)

    resultados = _solo_su_delegacion(request.user, resultados_por_delegacion(periodo)) if periodo else []
    if delegacion:
        resultados = [fila for fila in resultados if fila['nombre'] == delegacion.nombre]
    elif funcionario and funcionario.delegacion_id:
        resultados = [fila for fila in resultados if fila['nombre'] == funcionario.delegacion.nombre]
    if periodo:
        alcance = delegacion or (None if puede_ver_todo(request.user) else delegacion_propia(request.user))
        if alcance is None and not puede_ver_todo(request.user):
            personas = []
        else:
            personas = resultados_por_persona(periodo, alcance)
        if funcionario:
            personas = [fila for fila in personas if fila['funcionario'].pk == funcionario.pk]
    else:
        personas = []
    for fila in personas:
        fila['ancho'] = min(fila['cumplimiento'], 100)

    compromisos = graficos.filtro_compromisos(_compromisos_autorizados(request.user), delegacion, funcionario)
    actividades = graficos.filtro_actividades(_actividades_autorizadas(request.user), desde, hasta, delegacion, funcionario)
    esperado = periodo.porcentaje_esperado() if periodo else None
    return render(request, 'gestion_app/tablero.html', {
        'periodo': periodo, 'periodos': periodos_con_indicadores(), 'esperado': esperado,
        'delegaciones_filtro': delegaciones_visibles, 'funcionarios_filtro': funcionarios_visibles,
        'delegacion': delegacion, 'funcionario': funcionario, 'desde': desde, 'hasta': hasta,
        'resultados': resultados, 'personas': personas, 'promedio': promedio_general(resultados),
        'estado_compromisos': graficos.estado_de_compromisos(compromisos),
        'carga': graficos.carga_de_trabajo(actividades, compromisos),
        'tendencia': graficos.tendencia_semanal(actividades, desde, hasta),
        'tareas_abiertas': compromisos.exclude(estado='realizado').count(),
        'tareas_vencidas': graficos.compromisos_vencidos(compromisos),
        'actividades_aprobadas': actividades.filter(estado='aprobada').count(),
        'actividades_total': actividades.count(),
        'series_tareas': graficos.ESTADOS_TAREA, 'series_carga': graficos.ESTADOS_CARGA,
    })


@login_required
def matriz_cargos(request):
    """Matriz por cargos (hoja SALON de la Matriz SGR, RF-031): ítems, ponderador, meta, avance y ponderado de cada
    funcionario, agrupados por área, con el calendario del período y el resumen de los tubos.

    La coordinación ve todas las delegaciones (y puede filtrar una); el delegado, su equipo; el funcionario, solo su fila.
    """
    periodo = periodo_vigente(request.GET.get('periodo'))
    delegaciones = _delegaciones_visibles(request.user)
    delegacion = delegaciones.filter(pk=request.GET['delegacion']).first() if request.GET.get('delegacion', '').isdigit() else None
    funcionarios = _responsables_visibles(request.user)
    propio = funcionario_de(request.user)
    if not puede_ver_todo(request.user) and perfil_de(request.user) != PERFIL_DELEGADO:
        funcionarios = funcionarios.filter(pk=propio.pk) if propio else funcionarios.none()
    if delegacion:
        funcionarios = funcionarios.filter(delegacion=delegacion)
    bloques = salon.matriz_por_cargos(periodo, funcionarios)
    if request.GET.get('formato') == 'excel' and periodo:
        columnas, filas = salon.filas_para_exportar(bloques)
        Auditoria.registrar_evento(request.user, 'exportar', 'Informe', 'matriz_cargos', None, {'filtros': request.GET.urlencode(), 'filas': len(filas)})
        return respuesta_excel(f'matriz_cargos_{timezone.localdate():%Y%m%d}.xlsx', columnas, filas)
    compromisos = _compromisos_autorizados(request.user)
    if delegacion:
        compromisos = compromisos.filter(delegacion=delegacion)
    parametros = request.GET.copy()
    parametros.pop('formato', None)
    return render(request, 'gestion_app/matriz_cargos.html', {
        'periodo': periodo, 'periodos': periodos_con_indicadores(), 'delegaciones_filtro': delegaciones, 'delegacion': delegacion,
        'calendario': salon.calendario(periodo) if periodo else None, 'bloques': bloques,
        'tope': periodo.obtener_parametro('maximo_cumplimiento', '120') if periodo else None,
        'tubos': salon.resumen_de_tubos(compromisos, periodo), 'consulta': parametros.urlencode(),
    })


@login_required
def mensaje_nuevo(request, destinatario):
    """Mensaje del Delegado a un funcionario (A9), desde el botón «Enviar mensaje» del semáforo.

    El permiso se valida en el servidor (permisos.puede_enviar_mensaje): el Delegado escribe solo a funcionarios de su
    delegación; Coordinador y Administrador, a cualquiera; el Profesional no. Sin permiso responde 403 y el intento
    queda en la auditoría; cada envío también.
    """
    funcionario = get_object_or_404(Funcionario.objects.select_related('delegacion'), pk=destinatario)
    if not puede_enviar_mensaje(request.user, funcionario):
        registrar_acceso_denegado(request, 'MensajeDelegado', funcionario.pk, 'sin permiso para enviar mensajes a este funcionario')
        raise PermissionDenied('No puedes enviar mensajes a este funcionario.')
    form = MensajeDelegadoForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        mensaje = form.save(commit=False)
        mensaje.autor, mensaje.destinatario = funcionario_de(request.user), funcionario
        mensaje.full_clean()
        with transaction.atomic():
            mensaje.save()
            Auditoria.registrar_evento(request.user, 'enviar_mensaje', 'MensajeDelegado', mensaje.pk, None,
                                       {'destinatario': funcionario.nombre, 'caracteres': len(mensaje.texto)})
        messages.success(request, f'Mensaje enviado a {funcionario.nombre}. Lo verá arriba de su panel.')
        return redirect('semaforo')
    return render(request, 'gestion_app/mensaje_form.html', {'form': form, 'destinatario': funcionario})


@login_required
def mensaje_leido(request, pk):
    """El destinatario marca un mensaje como leído; los leídos quedan en «Mi ficha». Solo por POST."""
    if request.method != 'POST':
        return redirect('panel')
    mensaje = MensajeDelegado.objects.filter(pk=pk, destinatario=funcionario_de(request.user)).first()
    if mensaje is None:
        registrar_acceso_denegado(request, 'MensajeDelegado', pk, 'no es el destinatario')
        raise PermissionDenied('Solo el destinatario marca su mensaje como leído.')
    mensaje.marcar_leido()
    messages.success(request, 'Mensaje marcado como leído. Lo encuentras en «Mi ficha».')
    return redirect('panel')
