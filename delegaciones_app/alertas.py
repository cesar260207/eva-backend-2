"""Alertas (RF-037): vencimientos, evidencias pendientes, ausencia de registros y avance bajo el umbral.

Desde diciembre 2026 (A7), el Profesional recibe además alertas sobre sí mismo: «Hoy aún no registras actividades»,
«No alcanzarías tu meta de ...» (proyección RN-PRY) y cuántos ingresos lleva hoy frente al tope diario.

Cada alerta identifica su motivo, el responsable, la fecha y un enlace al elemento afectado. Solo se calculan
sobre lo que el usuario ya puede ver, así que no revelan nada fuera de su ámbito.
"""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db.models import Max, Min
from django.urls import reverse
from django.utils.formats import number_format
from django.utils import timezone

from .medicion import metas_del_periodo, periodo_vigente, resultados_por_delegacion
from .reglas import estado_tope_diario, ingresos_del_dia, periodo_abierto_de, porcentaje_esperado_ajustado
from .models import Actividad, Funcionario, Validacion
from .permisos import ADMINISTRADOR, COORDINADOR, DELEGADO, PERFIL_FUNCIONARIO, funcionario_de, perfil_de, puede_ver_todo, tiene_rol
from .views import _actividades_autorizadas, _compromisos_autorizados

ORDEN_NIVEL = {'danger': 0, 'warning': 1, 'info': 2}


def _alerta(tipo, etiqueta, nivel, motivo, responsable, fecha, url):
    return {'tipo': tipo, 'etiqueta': etiqueta, 'nivel': nivel, 'motivo': motivo, 'responsable': responsable, 'fecha': fecha, 'url': url}


def _plural(cantidad, singular, plural):
    return f'{cantidad} {singular if abs(cantidad) == 1 else plural}'


def alertas_de_vencimiento(user, hoy):
    """Compromisos vencidos o próximos a vencer dentro de los días de alerta (RF-019)."""
    alertas = []
    for compromiso in _compromisos_autorizados(user).exclude(estado='realizado'):
        url = f"{reverse('agenda')}?q={compromiso.folio}"
        if compromiso.vencido:
            motivo = f'Tarea {compromiso.folio} vencida hace {_plural(-compromiso.dias_para_vencer, "día", "días")}'
            nivel = 'danger'
        elif compromiso.proximo_a_vencer:
            cuando = 'vence hoy' if compromiso.dias_para_vencer == 0 else f'vence en {_plural(compromiso.dias_para_vencer, "día", "días")}'
            motivo, nivel = f'Tarea {compromiso.folio}: {cuando}', 'warning'
        else:
            continue
        alertas.append(_alerta('vencimiento', 'Vencimiento', nivel, motivo, compromiso.funcionario_responsable.nombre, compromiso.fecha_comprometida, url))
    return alertas


def alertas_de_evidencias_pendientes(user, hoy):
    """Actividades con evidencias esperando revisión; solo las ve quien puede revisarlas."""
    if not tiene_rol(user, ADMINISTRADOR, COORDINADOR, DELEGADO):
        return []
    pendientes = (
        _actividades_autorizadas(user).filter(evidencias__estado_revision='pendiente')
        .annotate(desde=Min('evidencias__fecha_carga')).distinct()
    )
    alertas = []
    for actividad in pendientes:
        fecha = timezone.localtime(actividad.desde).date()
        espera = (hoy - fecha).days
        motivo = f'Evidencia de {actividad.codigo_verificador} pendiente de revisión desde hace {_plural(espera, "día", "días")}'
        alertas.append(_alerta(
            'evidencia', 'Evidencia pendiente', 'warning' if espera < 3 else 'danger', motivo,
            actividad.funcionario_autor.nombre, fecha, reverse('actividad_detalle', args=[actividad.codigo_verificador]),
        ))
    return alertas


def alertas_de_antecedentes(user, hoy):
    """Evaluación 3: actividades propias en las que el verificador pidió más antecedentes; el autor debe completarlas."""
    funcionario = funcionario_de(user)
    if funcionario is None:
        return []
    alertas = []
    for actividad in Actividad.objects.filter(funcionario_autor=funcionario, estado='antecedentes').order_by('actualizada'):
        ultima = Validacion.objects.filter(evidencia__actividad=actividad, decision='antecedentes').order_by('-fecha').first()
        detalle = f': {ultima.observacion}' if ultima and ultima.observacion else ''
        alertas.append(_alerta(
            'antecedentes', 'Antecedentes solicitados', 'warning', f'{actividad.codigo_verificador} requiere más antecedentes{detalle}',
            funcionario.nombre, timezone.localtime(actividad.actualizada).date(), reverse('actividad_detalle', args=[actividad.codigo_verificador]),
        ))
    return alertas


def _funcionarios_a_vigilar(user):
    """Funcionarios con metas en un período abierto que el usuario puede supervisar."""
    funcionarios = Funcionario.objects.filter(estado=True, metas__item__periodo__estado='abierto').select_related('delegacion').distinct()
    if puede_ver_todo(user):
        return funcionarios
    propio = funcionario_de(user)
    if propio is None:
        return funcionarios.none()
    if tiene_rol(user, DELEGADO) and propio.delegacion_id:
        return funcionarios.filter(delegacion_id=propio.delegacion_id)
    return funcionarios.filter(pk=propio.pk)


def _sin_registros_hace_tiempo(ultimo, hoy):
    """Condición de la alerta «Sin registros»: nunca registró o lleva más de ALERTA_DIAS_SIN_REGISTRO días sin hacerlo."""
    return ultimo is None or (hoy - ultimo).days > settings.ALERTA_DIAS_SIN_REGISTRO


def alertas_de_ausencia_de_registros(user, hoy):
    """Funcionarios con metas abiertas que no registran actividades hace más de ALERTA_DIAS_SIN_REGISTRO días."""
    ultimos = dict(Actividad.objects.order_by().values_list('funcionario_autor').annotate(ultimo=Max('creada')))
    alertas = []
    for funcionario in _funcionarios_a_vigilar(user):
        ultimo = timezone.localtime(ultimos[funcionario.pk]).date() if funcionario.pk in ultimos else None
        if not _sin_registros_hace_tiempo(ultimo, hoy):
            continue
        if ultimo is None:
            motivo, fecha = f'{funcionario.nombre} aún no registra actividades', None
        else:
            motivo, fecha = f'{funcionario.nombre} lleva {_plural((hoy - ultimo).days, "día", "días")} sin registrar actividades', ultimo
        alertas.append(_alerta('sin_registro', 'Sin registros', 'warning', motivo, funcionario.nombre, fecha, f"{reverse('informe')}?tipo=reciente"))
    return alertas


def alertas_de_avance_bajo(user, hoy):
    """Delegaciones cuyo cumplimiento está en rojo: no llega al 60 % de lo esperado al día (RN-008)."""
    periodo = periodo_vigente()
    if periodo is None:
        return []
    propio = funcionario_de(user)
    resultados = resultados_por_delegacion(periodo)
    if not puede_ver_todo(user):
        nombre = propio.delegacion.nombre if propio and propio.delegacion_id else None
        resultados = [fila for fila in resultados if fila['nombre'] == nombre]
    if propio and propio.delegacion_id and not puede_ver_todo(user):
        equipo = Funcionario.objects.filter(
            delegacion=propio.delegacion, estado=True, metas__item__periodo=periodo,
        ).distinct().prefetch_related('ausencias')
        valores = [porcentaje_esperado_ajustado(funcionario, periodo, hoy) for funcionario in equipo]
        esperado = sum(valores) / len(valores) if valores else periodo.porcentaje_esperado(hoy)
    else:
        esperado = periodo.porcentaje_esperado(hoy)
    return [
        _alerta(
            'avance_bajo', 'Avance bajo el umbral', 'danger',
            # Formato regional con 2 decimales, como el resto de la interfaz (DEF-18): «Cumplimiento de 25,00 % frente a 50,00 %».
            f'Cumplimiento de {number_format(fila["cumplimiento"], 2)} % frente a {number_format(Decimal(esperado), 2)} % esperado al día en {periodo.nombre}',
            f'Delegación {fila["nombre"]}', hoy, f"{reverse('dashboard')}?periodo={periodo.pk}&q={fila['nombre']}",
        )
        for fila in resultados if fila['estado'] == 'Rojo'
    ]


def alertas_del_funcionario(user, hoy):
    """A7: alertas del Profesional sobre sí mismo (las del Delegado sobre su equipo no cambian).

    - Advertencia «Hoy aún no registras actividades» en un día hábil (lunes a viernes) si tiene metas en un período
      abierto y no registró ninguna con fecha de hoy. Si ya corresponde «Sin registros» (más de
      ALERTA_DIAS_SIN_REGISTRO días sin registrar), solo se muestra esa.
    - Peligro «No alcanzarías tu meta de <ítem>» por cada meta cuya proyección (RN-PRY) no llega al objetivo.
    - Información «Hoy llevas X de Y ingresos permitidos»; al llegar al tope, advertencia.
    """
    if perfil_de(user) != PERFIL_FUNCIONARIO:
        return []
    funcionario = funcionario_de(user)
    periodo = periodo_abierto_de(funcionario, hoy) if funcionario else None
    if periodo is None:
        return []
    alertas = []
    if hoy.weekday() < 5 and ingresos_del_dia(funcionario, hoy) == 0:
        ultimo = Actividad.objects.filter(funcionario_autor=funcionario).aggregate(ultimo=Max('creada'))['ultimo']
        if not _sin_registros_hace_tiempo(timezone.localtime(ultimo).date() if ultimo else None, hoy):
            alertas.append(_alerta(
                'sin_registro_hoy', 'Sin registros hoy', 'warning',
                f'Hoy aún no registras actividades. Tienes metas abiertas en «{periodo.nombre}»: registra lo que hiciste hoy.',
                funcionario.nombre, hoy, reverse('actividad_nueva'),
            ))
    for fila in metas_del_periodo(funcionario, periodo, hoy)['filas']:
        proyeccion = fila['proyeccion']
        if proyeccion and not proyeccion['alcanzaria']:
            alertas.append(_alerta(
                'proyeccion', 'No alcanzarías tu meta', 'danger', f'No alcanzarías tu meta de «{fila["item"]}». {proyeccion["mensaje"]}',
                funcionario.nombre, hoy, reverse('ficha_personal'),
            ))
    tope = estado_tope_diario(funcionario, hoy, periodo)
    if tope:
        alertas.append(_alerta('tope_diario', 'Tope diario', tope['nivel'], tope['texto'], funcionario.nombre, hoy, reverse('actividad_nueva')))
    return alertas


def alertas_de(user, hoy=None):
    """Todas las alertas del usuario, las más graves primero y, dentro de cada nivel, por fecha."""
    hoy = hoy or timezone.localdate()
    alertas = [
        *alertas_de_vencimiento(user, hoy), *alertas_de_evidencias_pendientes(user, hoy), *alertas_de_antecedentes(user, hoy),
        *alertas_de_ausencia_de_registros(user, hoy), *alertas_de_avance_bajo(user, hoy), *alertas_del_funcionario(user, hoy),
    ]
    return sorted(alertas, key=lambda alerta: (ORDEN_NIVEL[alerta['nivel']], alerta['fecha'] is None, alerta['fecha'] or hoy))
