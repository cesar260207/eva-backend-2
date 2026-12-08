"""Resultados de medición por delegación para la portada, el dashboard, el semáforo y el resumen.

Todo sale de los Indicador ya calculados (ver Indicador.generar y el comando calcular_indicadores);
aquí solo se agrupan y se presentan.
"""
from decimal import Decimal

from django.db.models import Count, Max
from django.utils import timezone

from .models import Compromiso, Delegacion, Evidencia, Funcionario, Indicador, Meta, Periodo
from .reglas import porcentaje_esperado_ajustado

# Código del semáforo (RN-008) -> etiqueta y clase de Bootstrap.
COLORES = {'verde': ('Verde', 'success'), 'ambar': ('Ámbar', 'warning'), 'rojo': ('Rojo', 'danger')}


def periodos_con_indicadores():
    return Periodo.objects.filter(indicadores__isnull=False).distinct().order_by('-fecha_inicio')


def periodo_vigente(periodo_id=None):
    """El período pedido si tiene indicadores; si no, el abierto más reciente y, en su defecto, el más reciente."""
    periodos = periodos_con_indicadores()
    if periodo_id and str(periodo_id).isdigit():
        elegido = periodos.filter(pk=int(periodo_id)).first()
        if elegido:
            return elegido
    return periodos.filter(estado='abierto').first() or periodos.first()


def _numero(valor):
    return format(Decimal(valor).normalize(), 'f')


def _semaforo(cumplimiento, esperado):
    if cumplimiento >= esperado:
        return 'verde'
    if cumplimiento >= esperado * Decimal('0.6'):
        return 'ambar'
    return 'rojo'


def resultados_por_delegacion(periodo, texto=''):
    """Una fila por delegación activa con metas en el período."""
    if periodo is None:
        return []
    hoy = timezone.localdate()
    delegaciones = Delegacion.objects.filter(estado=True, funcionarios__metas__item__periodo=periodo).distinct()
    if texto:
        delegaciones = delegaciones.filter(nombre__icontains=texto)
    resultados = []
    for delegacion in delegaciones:
        indicadores = delegacion.ultimos_indicadores(periodo)
        cumplimiento = Delegacion.promedio_ponderado(indicadores)
        equipo = list(Funcionario.objects.filter(
            delegacion=delegacion, estado=True, metas__item__periodo=periodo,
        ).distinct())
        esperado = _esperado_equipo(equipo, periodo)
        ultimo_calculo = max((timezone.localtime(i.fecha_calculo).date() for i in indicadores), default=None)
        if indicadores:
            codigo = _semaforo(cumplimiento, esperado)
            etiqueta, clase = COLORES[codigo]
        else:
            codigo = None
            etiqueta, clase = 'Sin cálculo', 'secondary'
        resultados.append({
            'nombre': delegacion.nombre,
            'cumplimiento': cumplimiento,
            'ancho': min(cumplimiento, Decimal(100)),
            'estado': etiqueta,
            'estado_class': clase,
            # CU-17: diferencia entre lo real y lo esperado al día; una desviación significativa es ámbar o rojo (RN-008).
            'diferencia': (cumplimiento - esperado).quantize(Decimal('0.01')) if indicadores else None,
            'desviacion': codigo in ('ambar', 'rojo'),
            'ultimos_datos': ultimo_calculo,
            'dias_desde_registro': (hoy - ultimo_calculo).days if ultimo_calculo else None,
            'detalle': [f'{i.meta.item.nombre}: {_numero(i.avance)} de {_numero(i.meta.valor_objetivo)} {i.meta.unidad}' for i in indicadores],
        })
    return resultados


def resultados_por_persona(periodo, delegacion=None):
    """Semáforo individual para el equipo del Delegado o la vista global de Coordinación."""
    if periodo is None:
        return []
    funcionarios = Funcionario.objects.filter(estado=True, metas__item__periodo=periodo).distinct()
    if delegacion is not None:
        funcionarios = funcionarios.filter(delegacion=delegacion)
    resultados = []
    for funcionario in funcionarios.select_related('delegacion'):
        ficha = ficha_personal(funcionario, periodo)
        resultados.append({
            'funcionario': funcionario,
            'cumplimiento': ficha['cumplimiento_total'],
            'estado': ficha['estado_total'],
            'estado_class': ficha['estado_total_class'],
            'diferencia': ficha['diferencia_total'],
        })
    return resultados


def promedio_general(resultados):
    if not resultados:
        return Decimal('0.00')
    return (sum(fila['cumplimiento'] for fila in resultados) / len(resultados)).quantize(Decimal('0.01'))


def periodos_de(funcionario):
    """Períodos en los que el funcionario tiene metas."""
    return Periodo.objects.filter(items__metas__funcionario=funcionario).distinct().order_by('-fecha_inicio')


def periodo_de_ficha(funcionario, periodo_id=None):
    """El período pedido si el funcionario tiene metas en él; si no, el abierto más reciente y, en su defecto, el más reciente."""
    periodos = periodos_de(funcionario)
    if periodo_id and str(periodo_id).isdigit():
        elegido = periodos.filter(pk=int(periodo_id)).first()
        if elegido:
            return elegido
    return periodos.filter(estado='abierto').first() or periodos.first()


def _formula(meta, indicador, tope):
    """Detalle verificable del cálculo de una meta (CU-07.3): meta, avance, fórmula, ponderación y resultado."""
    if meta.item.tipo_calculo == 'tubo_pendientes':
        bruto = Indicador.puntaje_por_pendientes(indicador.avance)
        calculo = (f'Tareas pendientes del tubo = {_numero(indicador.avance)} % de las ingresadas; tramos: hasta 10 % vale 100 %, '
                   f'hasta 50 % vale 50 %, sobre 50 % vale 0 % → {_numero(bruto)} %')
    elif meta.item.tipo_calculo == 'tubo':
        calculo = f'Cumplimiento = tareas realizadas / tareas ingresadas × 100 ({_numero(indicador.avance)} realizadas)'
        bruto = indicador.cumplimiento - (indicador.ajuste or 0)
    else:
        bruto = meta.evaluar_progreso(indicador.avance)
        calculo = f'Cumplimiento = avance / meta × 100 = {_numero(indicador.avance)} / {_numero(meta.valor_objetivo)} × 100 = {_numero(bruto)} %'
    return [
        calculo,
        f'Máximo computable: {_numero(tope)} %' + (f'; se aplica el tope y queda en {_numero(indicador.cumplimiento)} %' if bruto > tope else ''),
        f'Cumplimiento ponderado = ponderador × cumplimiento = {_numero(meta.ponderador)} % × {_numero(indicador.cumplimiento)} % = {_numero(indicador.ponderacion)}',
    ]


def ficha_personal(funcionario, periodo):
    """Metas del funcionario en el período con su avance, cumplimiento, semáforo y detalle (CU-06, CU-17, CU-07.3)."""
    esperado = porcentaje_esperado_ajustado(funcionario, periodo)
    tope = Decimal(periodo.obtener_parametro('maximo_cumplimiento', '120'))
    metas = list(Meta.objects.filter(funcionario=funcionario, item__periodo=periodo).select_related('item', 'funcionario').order_by('item__nombre'))
    ultimos = {}
    for indicador in Indicador.objects.filter(meta__in=metas, periodo=periodo).select_related('meta').order_by('fecha_calculo', 'pk'):
        ultimos[indicador.meta_id] = indicador
    filas = []
    for meta in metas:
        indicador = ultimos.get(meta.pk)
        fila = {
            'meta': meta, 'item': meta.item.nombre, 'objetivo': meta.valor_objetivo, 'unidad': meta.unidad,
            'ponderador': meta.ponderador, 'sin_calculo': indicador is None, 'esperado': esperado,
            'actividades': list(meta.actividades_que_aportan(periodo)[:20]),
        }
        if indicador is None:
            fila.update(avance=0, cumplimiento=Decimal('0.00'), ponderacion=Decimal('0.00'), estado='Sin cálculo', estado_class='secondary',
                        diferencia=None, desviacion=False, cumplida=False, formula=[])
        else:
            codigo = _semaforo(indicador.cumplimiento, esperado)
            etiqueta, clase = COLORES[codigo]
            fila.update(
                avance=indicador.avance, cumplimiento=indicador.cumplimiento, ponderacion=indicador.ponderacion,
                estado=etiqueta, estado_class=clase, diferencia=(indicador.cumplimiento - esperado).quantize(Decimal('0.01')),
                desviacion=codigo in ('ambar', 'rojo'),
                # CU-06.2: la meta se destaca como cumplida cuando el avance alcanza el objetivo.
                cumplida=indicador.avance >= meta.valor_objetivo, formula=_formula(meta, indicador, tope),
            )
        filas.append(fila)
    indicadores = list(ultimos.values())
    total = Delegacion.promedio_ponderado(indicadores)
    etiqueta, clase = COLORES[_semaforo(total, esperado)] if indicadores else ('Sin cálculo', 'secondary')
    return {
        'filas': filas, 'esperado': esperado, 'tope': tope, 'cumplimiento_total': total,
        'estado_total': etiqueta, 'estado_total_class': clase,
        'diferencia_total': (total - esperado).quantize(Decimal('0.01')) if indicadores else None,
    }


def _motivo_como_frase(motivo):
    """«Falta el nombre y teléfono del usuario.» -> «falta el nombre y teléfono del usuario», para «porque ...»."""
    motivo = (motivo or '').strip().rstrip('.')
    if motivo.startswith('Otra gestión:'):
        return 'es «otra gestión»: ' + motivo.split(':', 1)[1].strip()
    if motivo.startswith('Gestión previa:'):
        return 'es una gestión previa, que ' + motivo.split(':', 1)[1].strip()
    return motivo[:1].lower() + motivo[1:]


def metas_de_actividad(actividad):
    """Metas a las que aporta la actividad: las del ítem cuyo funcionario no tiene delegación o es de la delegación de
    la actividad (el mismo criterio de Actividad.actualizar_indicadores y Meta.actividades_que_aportan)."""
    if not actividad.item_id:
        return []
    return [meta for meta in actividad.item.metas.select_related('funcionario').order_by('pk')
            if meta.funcionario.delegacion_id in (None, actividad.delegacion_id)]


def motivo_sin_aporte(actividad):
    """Por qué la actividad no suma a ninguna meta, o None si suma (o sumará al aprobarse).

    Son los motivos reales del cálculo: motivo_sin_puntaje (falta nombre y teléfono, gestión interna o gestión previa,
    ver reglas.evaluar_puntaje), un ítem que se mide con las tareas del Tubo, el ítem sin metas en la delegación, la
    fecha fuera del período o el período cerrado.
    """
    if not actividad.cuenta_puntaje:
        return _motivo_como_frase(actividad.motivo_sin_puntaje)
    if actividad.tipo_accion != 'ejecucion':
        return 'es una gestión previa'
    item = actividad.item
    if item is None:
        return 'no tiene ítem de medición'
    periodo = item.periodo
    if periodo.estado == 'cerrado':
        return f'el período «{periodo.nombre}» está cerrado'
    fecha = timezone.localtime(actividad.fecha).date()
    if not periodo.fecha_inicio <= fecha <= periodo.fecha_termino:
        return f'su fecha ({fecha:%d-%m-%Y}) está fuera del período «{periodo.nombre}»'
    if item.tipo_calculo in item.TIPOS_TUBO:
        return f'el ítem «{item.nombre}» se mide con las tareas del Tubo, no con actividades'
    if not metas_de_actividad(actividad):
        return f'el ítem «{item.nombre}» no tiene metas en la delegación {actividad.delegacion.nombre}'
    return None


def aporte_de_actividad(actividad):
    """Texto que explica qué sumó una actividad aprobada (PARTE 0.2 d).

    «Suma 1 a la meta «Atención territorial» de Ana (ahora 5 de 20)» por cada meta, con el avance del último indicador;
    o «no suma a ninguna meta porque <motivo>». Devuelve (suma, texto).
    """
    motivo = motivo_sin_aporte(actividad)
    if motivo:
        return False, f'no suma a ninguna meta porque {motivo}'
    partes = []
    for meta in metas_de_actividad(actividad):
        indicador = meta.indicadores.order_by('-fecha_calculo', '-pk').first()
        avance = _numero(indicador.avance) if indicador else '0'
        partes.append(f'Suma 1 a la meta «{meta.item.nombre}» de {meta.funcionario.nombre} '
                      f'(ahora {avance} de {_numero(meta.valor_objetivo)} {meta.unidad})')
    return True, '; '.join(partes)


def aviso_de_periodo(actividades, periodo, propia=True):
    """Si la última actividad aprobada del ámbito es de otro período que el que se muestra, el aviso para la pantalla
    (PARTE 0.2 e): periodo_vigente elige el abierto más reciente y la actividad puede pertenecer a otro.

    `actividades` ya viene limitado al ámbito del usuario. Devuelve None o un diccionario con el texto y, si ese
    período tiene indicadores, el período para enlazarlo (?periodo=).
    """
    if periodo is None:
        return None
    ultima = actividades.filter(estado='aprobada').select_related('item__periodo').order_by('-actualizada', '-pk').first()
    if ultima is None or ultima.item is None or ultima.item.periodo_id == periodo.pk:
        return None
    otro = ultima.item.periodo
    quien = f'tu actividad {ultima.codigo_verificador}, la última aprobada,' if propia else         f'la actividad {ultima.codigo_verificador}, la última aprobada de tu ámbito,'
    return {
        'texto': f'Estás viendo el período «{periodo.nombre}»; {quien} pertenece al período «{otro.nombre}».',
        'periodo': otro if periodos_con_indicadores().filter(pk=otro.pk).exists() else None,
    }


def _esperado_equipo(funcionarios, periodo):
    if not funcionarios:
        return periodo.porcentaje_esperado()
    valores = [porcentaje_esperado_ajustado(funcionario, periodo) for funcionario in funcionarios]
    return (sum(valores) / len(valores)).quantize(Decimal('0.01'))


def resumen_de_evidencias(funcionario, periodo):
    """Cuántas evidencias del funcionario hay en cada estado de revisión, en el período."""
    conteo = {estado: 0 for estado, _ in Evidencia.ESTADOS_REVISION}
    filas = Evidencia.objects.filter(funcionario_autor=funcionario, actividad__item__periodo=periodo).values('estado_revision').annotate(total=Count('pk'))
    for fila in filas:
        conteo[fila['estado_revision']] = fila['total']
    etiquetas = dict(Evidencia.ESTADOS_REVISION)
    return [{'estado': estado, 'etiqueta': etiquetas[estado], 'total': total} for estado, total in conteo.items()]


def resumen_de_compromisos(funcionario):
    """Compromisos que el funcionario tiene como responsable, agrupados por su situación respecto del plazo."""
    compromisos = list(Compromiso.objects.filter(funcionario_responsable=funcionario))
    vencidos = sum(1 for c in compromisos if c.vencido)
    por_vencer = sum(1 for c in compromisos if c.proximo_a_vencer)
    realizados = sum(1 for c in compromisos if c.estado == 'realizado')
    return {
        'total': len(compromisos), 'vencidos': vencidos, 'por_vencer': por_vencer, 'realizados': realizados,
        'vigentes': len(compromisos) - vencidos - por_vencer - realizados,
    }


def actividad_reciente(actividades, periodo=None, hoy=None):
    """RF-030: por funcionario, cantidad de registros, fecha del último ingreso, días sin ingreso y promedio diario.

    `actividades` ya viene limitado al ámbito del usuario. Con un período, solo cuentan las de ese período y el
    promedio diario se calcula sobre los días transcurridos de él (mínimo uno).
    """
    hoy = hoy or timezone.localdate()
    if periodo:
        actividades = actividades.filter(item__periodo=periodo)
    dias = max(periodo.dias_computables - periodo.calcular_dias_restantes(hoy), 1) if periodo else None
    datos = (
        actividades.order_by('funcionario_autor__nombre')
        .values('funcionario_autor', 'funcionario_autor__nombre', 'funcionario_autor__delegacion__nombre')
        .annotate(cantidad=Count('pk'), ultimo=Max('creada'))
    )
    resultados = []
    for fila in datos:
        ultimo = timezone.localtime(fila['ultimo']).date()
        resultados.append({
            'nombre': fila['funcionario_autor__nombre'],
            'delegacion': fila['funcionario_autor__delegacion__nombre'] or 'Alcance global',
            'cantidad': fila['cantidad'],
            'ultimo': ultimo,
            'dias_sin_ingreso': (hoy - ultimo).days,
            'promedio_diario': (Decimal(fila['cantidad']) / dias).quantize(Decimal('0.01')) if dias else None,
        })
    return resultados
