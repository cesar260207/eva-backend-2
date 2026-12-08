"""Resultados de medición por delegación para la portada, el dashboard, el semáforo y el resumen.

Todo sale de los Indicador ya calculados (ver Indicador.generar y el comando calcular_indicadores);
aquí solo se agrupan y se presentan.
"""
from decimal import Decimal

from django.db.models import Count, Max, prefetch_related_objects
from django.utils import timezone
from django.utils.formats import number_format

from .models import Compromiso, Delegacion, Evidencia, Funcionario, Indicador, Meta, Periodo
from .reglas import dias_ausencia, porcentaje_esperado_ajustado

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


def texto_diferencia(diferencia, esperado, dias_ausencia=0):
    """DEF-21: «−1,25 puntos frente a 74,73 % (descuenta 1 día de ausencia)». Cada fila se compara con su propio
    esperado, que descuenta los días de ausencia (regla 9); por eso puede diferir del esperado del período."""
    if diferencia is None:
        return ''
    signo = '−' if diferencia < 0 else ('+' if diferencia > 0 else '')
    texto = f'{signo}{number_format(abs(diferencia), 2)} puntos frente a {number_format(Decimal(esperado), 2)} %'
    if dias_ausencia:
        texto += f' (descuenta {dias_ausencia} {"día" if dias_ausencia == 1 else "días"} de ausencia)'
    return texto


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
            # DEF-21: el esperado de la delegación es el promedio de los esperados de su equipo, ajustados por ausencias
            # (regla 9); la pantalla lo muestra junto a la diferencia para que se entienda contra qué se compara.
            'esperado': esperado,
            'texto_diferencia': texto_diferencia((cumplimiento - esperado).quantize(Decimal('0.01')) if indicadores else None, esperado),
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
    # PARTE B: sin una consulta por persona. Ausencias e indicadores del equipo se leen de una vez y el total se calcula
    # con _totales_de, el mismo cálculo de ficha_personal (RN-005 y RN-008).
    funcionarios = list(funcionarios.select_related('delegacion').prefetch_related('ausencias'))
    ultimos = {}
    indicadores = (Indicador.objects.filter(periodo=periodo, meta__item__periodo=periodo, meta__funcionario__in=funcionarios)
                   .select_related('meta').order_by('fecha_calculo', 'pk'))
    for indicador in indicadores:
        ultimos[indicador.meta_id] = indicador
    por_funcionario = {}
    for indicador in ultimos.values():
        por_funcionario.setdefault(indicador.meta.funcionario_id, []).append(indicador)
    resultados = []
    for funcionario in funcionarios:
        esperado = porcentaje_esperado_ajustado(funcionario, periodo)
        ausente = dias_ausencia(funcionario, periodo)
        totales = _totales_de(por_funcionario.get(funcionario.pk, []), esperado)
        resultados.append({
            'funcionario': funcionario,
            'cumplimiento': totales['cumplimiento_total'],
            'estado': totales['estado_total'],
            'estado_class': totales['estado_total_class'],
            'diferencia': totales['diferencia_total'],
            # DEF-21: su propio esperado (descuenta sus días de ausencia del período, regla 9) y cuántos días descuenta.
            'esperado': esperado,
            'dias_ausencia': ausente,
            'texto_diferencia': texto_diferencia(totales['diferencia_total'], esperado, ausente),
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
    return {'filas': filas, 'esperado': esperado, 'tope': tope, **_totales_de(list(ultimos.values()), esperado)}


def _totales_de(indicadores, esperado):
    """Cumplimiento total de una persona (promedio ponderado de sus últimos indicadores, RN-005) y su semáforo (RN-008)."""
    total = Delegacion.promedio_ponderado(indicadores)
    etiqueta, clase = COLORES[_semaforo(total, esperado)] if indicadores else ('Sin cálculo', 'secondary')
    return {
        'cumplimiento_total': total, 'estado_total': etiqueta, 'estado_total_class': clase,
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
    funcionarios = list(funcionarios)
    prefetch_related_objects(funcionarios, 'ausencias')  # una consulta para todo el equipo, no una por funcionario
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


# --- PARTE A: panel del funcionario (metas visibles, ritmo, proyección y análisis) --------------------------------

def _es(valor):
    """Número para un texto en español: sin ceros sobrantes y con coma decimal («12,5»)."""
    return _numero(valor).replace('.', ',')


def _entero(valor):
    """Número entero sin decimales para los mensajes («12 de 20»), o con hasta 2 decimales si no es entero."""
    return _es(Decimal(valor).quantize(Decimal('0.01')))


def _dias(cantidad):
    return f'{cantidad} día' if cantidad == 1 else f'{cantidad} días'


def dias_restantes(periodo, hoy=None):
    """Días corridos desde hoy hasta la fecha de término, incluido hoy (A4). 0 si el período ya terminó."""
    hoy = hoy or timezone.localdate()
    return max((periodo.fecha_termino - max(hoy, periodo.fecha_inicio)).days + 1, 0) if hoy <= periodo.fecha_termino else 0


def texto_dias_restantes(periodo, hoy=None):
    """«Quedan N días del período «X» (termina el dd-mm-aaaa).» o «El período termina hoy» (A4)."""
    hoy = hoy or timezone.localdate()
    if hoy == periodo.fecha_termino:
        return f'El período «{periodo.nombre}» termina hoy ({periodo.fecha_termino:%d-%m-%Y}).'
    if hoy > periodo.fecha_termino:
        return f'El período «{periodo.nombre}» terminó el {periodo.fecha_termino:%d-%m-%Y}.'
    restantes = dias_restantes(periodo, hoy)
    verbo = 'Queda' if restantes == 1 else 'Quedan'
    return f'{verbo} {_dias(restantes)} del período «{periodo.nombre}» (termina el {periodo.fecha_termino:%d-%m-%Y}).'


def _cuenta_actividades(fila):
    """Las metas de un ítem que cuenta actividades (no las del Tubo, que se miden en % de tareas)."""
    return fila['meta'].item.tipo_calculo not in ('tubo', 'tubo_pendientes')


def proyeccion_de_meta(fila, periodo, hoy=None):
    """RN-PRY (regla propuesta por el equipo, por validar con el cliente): ¿se alcanzaría la meta al cierre?

    - ritmo actual = avance / días transcurridos del período (mínimo 1 día; hoy cuenta como transcurrido);
    - avance proyectado al cierre = avance + ritmo actual × días restantes (los que quedan después de hoy);
    - la meta «no se alcanzaría» si el avance proyectado es menor que el objetivo.

    `fila` es una fila de ficha_personal (avance, objetivo, unidad, meta). Solo se aplica a ítems que cuentan
    actividades; para los del Tubo devuelve None. Una meta ya cumplida se alcanza. El primer día del período el
    ritmo es el avance de ese día: con avance 0 la proyección es 0 y la meta «no se alcanzaría» (punto a validar).
    """
    if not _cuenta_actividades(fila):
        return None
    hoy = hoy or timezone.localdate()
    avance, objetivo = Decimal(fila['avance']), Decimal(fila['objetivo'])
    referencia = min(max(hoy, periodo.fecha_inicio), periodo.fecha_termino)
    transcurridos = max((referencia - periodo.fecha_inicio).days + 1, 1)
    despues_de_hoy = max((periodo.fecha_termino - referencia).days, 0)
    ritmo = avance / transcurridos
    proyectado = avance + ritmo * despues_de_hoy
    alcanzaria = avance >= objetivo or proyectado >= objetivo
    # Se muestra hacia abajo: si no alcanza, el número mostrado nunca iguala el objetivo.
    mostrado = proyectado.to_integral_value(rounding='ROUND_FLOOR')
    porcentaje = (proyectado * 100 / objetivo).to_integral_value(rounding='ROUND_FLOOR')
    final = 'alcanzarías tu meta' if alcanzaria else 'no alcanzarías tu meta'
    return {
        'ritmo_diario': ritmo.quantize(Decimal('0.01')), 'ritmo_semanal': (ritmo * 7).quantize(Decimal('0.1')),
        'proyectado': proyectado.quantize(Decimal('0.01')), 'porcentaje': porcentaje, 'alcanzaria': alcanzaria,
        'dias_transcurridos': transcurridos, 'dias_despues_de_hoy': despues_de_hoy,
        'mensaje': f'A tu ritmo actual llegarías a {_entero(mostrado)} de {_entero(objetivo)} {fila["unidad"]} '
                   f'({porcentaje} %) al cierre: {final}.',
    }


def _techo(numerador, denominador):
    return -(-numerador // denominador)


def ritmo_necesario(fila, periodo, hoy=None, maximo_diario=None):
    """Cuánto hay que registrar por semana y por día, redondeado hacia arriba, para cumplir la meta al cierre (A5).

    Los días son los que quedan del período, incluido hoy. Si el ritmo diario supera el máximo de ingresos del día
    (parámetro max_ingresos_diarios), lo dice. None si la meta está cumplida, no cuenta actividades o el período terminó.
    """
    if not _cuenta_actividades(fila):
        return None
    falta = Decimal(fila['objetivo']) - Decimal(fila['avance'])
    restantes = dias_restantes(periodo, hoy)
    if falta <= 0 or restantes <= 0:
        return None
    falta_entera = int(falta.to_integral_value(rounding='ROUND_CEILING'))
    por_dia = _techo(falta_entera, restantes)
    por_semana = falta_entera if restantes < 7 else _techo(falta_entera * 7, restantes)
    if maximo_diario is None:
        maximo_diario = int(periodo.obtener_parametro('max_ingresos_diarios', '7'))
    supera = maximo_diario > 0 and por_dia > maximo_diario
    # DEF-20: con menos de 1 por día, redondear hacia arriba mostraba «1 por día» aunque bastara mucho menos.
    # Entonces se dice cada cuántos días: N = días que quedan / actividades que faltan, hacia abajo (así alcanza).
    # El redondeo hacia arriba solo se aplica cuando el ritmo es 1 o más por día.
    cada_dias = restantes // falta_entera if falta_entera < restantes else None
    if cada_dias:
        frecuencia = 'cada día' if cada_dias == 1 else f'cada {cada_dias} días'
        mensaje = f'Para cumplirla necesitas aproximadamente 1 {frecuencia} hasta el cierre.'
    else:
        mensaje = f'Para cumplirla necesitas {por_semana} por semana ({por_dia} por día) hasta el cierre.'
    if supera:
        mensaje += f' Aunque registres el máximo diario ({maximo_diario}), no alcanzarías esta meta.'
    return {'por_semana': por_semana, 'por_dia': por_dia, 'cada_dias': cada_dias, 'supera_tope': supera,
            'maximo_diario': maximo_diario, 'mensaje': mensaje}


def mensaje_de_meta(fila):
    """Frase explícita bajo cada meta (A3): cuánto lleva y cuánto le falta, o que la cumplió."""
    objetivo, avance, unidad = Decimal(fila['objetivo']), Decimal(fila['avance']), fila['unidad']
    if not _cuenta_actividades(fila):
        if fila['sin_calculo']:
            return 'Este ítem se mide con las tareas del Tubo de tu delegación y todavía no tiene cálculo.'
        return f'Este ítem se mide con las tareas del Tubo de tu delegación: lleva {_es(fila["cumplimiento"])} % de cumplimiento.'
    if avance >= objetivo:
        return f'Cumpliste tu meta de {_entero(objetivo)} {unidad}.'
    porcentaje = (avance * 100 / objetivo).quantize(Decimal('1'))
    falta = objetivo - avance
    verbo = 'Te falta' if falta == 1 else 'Te faltan'
    return f'Llevas {_entero(avance)} de {_entero(objetivo)} {unidad} ({porcentaje} %). {verbo} {_entero(falta)} para cumplir tu meta.'


def metas_del_periodo(funcionario, periodo, hoy=None):
    """Las metas del período con todo lo que muestra el panel (A1 a A6): ficha_personal más el mensaje, el ritmo
    necesario, la proyección (RN-PRY), los días restantes y la barra (avance y marca del esperado, escala 0 a 100)."""
    hoy = hoy or timezone.localdate()
    ficha = ficha_personal(funcionario, periodo)
    maximo = int(periodo.obtener_parametro('max_ingresos_diarios', '7'))
    for fila in ficha['filas']:
        fila['mensaje'] = mensaje_de_meta(fila)
        fila['ritmo'] = None if fila['cumplida'] else ritmo_necesario(fila, periodo, hoy, maximo)
        fila['proyeccion'] = proyeccion_de_meta(fila, periodo, hoy)
        fila['barra'] = min(Decimal(fila['cumplimiento']), Decimal(100))
        fila['marca_esperado'] = min(Decimal(fila['esperado']), Decimal(100))
    ficha.update({
        'dias_restantes': dias_restantes(periodo, hoy), 'texto_dias': texto_dias_restantes(periodo, hoy),
        'maximo_diario': maximo,
    })
    return ficha


def analisis_de_avance(datos, periodo, hoy=None):
    """Frases del análisis (A8), solo con los datos calculados: cumplimiento frente a lo esperado, meta más atrasada
    y más avanzada, ritmo actual por semana, proyección al cierre y días restantes. `datos` es metas_del_periodo."""
    filas = [fila for fila in datos['filas'] if not fila['sin_calculo']]
    if not filas:
        return [datos['texto_dias'], 'Todavía no hay cálculos de tus metas en este período: aparecerán cuando se apruebe tu primera actividad.']
    frases = []
    diferencia = datos['diferencia_total']
    if diferencia is not None:
        if diferencia >= 0:
            frases.append(f'Tu cumplimiento es {_es(datos["cumplimiento_total"])} %, {_es(diferencia)} puntos sobre lo esperado a la fecha ({_es(datos["esperado"])} %).')
        else:
            frases.append(f'Tu cumplimiento es {_es(datos["cumplimiento_total"])} %, {_es(-diferencia)} puntos bajo lo esperado a la fecha ({_es(datos["esperado"])} %).')
    if len(filas) > 1:
        atrasada = min(filas, key=lambda fila: fila['cumplimiento'])
        avanzada = max(filas, key=lambda fila: fila['cumplimiento'])
        frases.append(f'Tu meta más atrasada es «{atrasada["item"]}» ({_es(atrasada["cumplimiento"])} %) y la más avanzada, «{avanzada["item"]}» ({_es(avanzada["cumplimiento"])} %).')
    for fila in filas:
        proyeccion = fila['proyeccion']
        if proyeccion:
            frases.append(f'En «{fila["item"]}» tu ritmo actual es {_es(proyeccion["ritmo_semanal"])} {fila["unidad"]} por semana. {proyeccion["mensaje"]}')
    frases.append(datos['texto_dias'])
    return frases


def resumen_de_avance(frases):
    """Resumen para el panel (A8): la primera frase (cumplimiento frente a lo esperado), la primera proyección que
    no alcanza (o la primera proyección) y los días restantes; como máximo tres frases."""
    if len(frases) <= 3:
        return frases
    proyecciones = [frase for frase in frases[1:-1] if 'llegarías' in frase]
    elegida = next((frase for frase in proyecciones if 'no alcanzarías' in frase), proyecciones[0] if proyecciones else frases[1])
    return [frases[0], elegida, frases[-1]]
