from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db.models import Count
from django.utils import timezone


def fecha_de_hoy():
	"""Fecha local que usa el cierre semanal; las pruebas con fechas fijas la reemplazan (pruebas_base.fijar_hoy)."""
	return timezone.localdate()


def semana_abierta(fecha, hoy=None):
	"""Devuelve si una fecha de actividad todavía pertenece a una semana abierta."""
	hoy = hoy or fecha_de_hoy()
	if fecha > hoy:
		return False
	lunes_actual = hoy - timedelta(days=hoy.weekday())
	if hoy.weekday() == 0:
		return fecha >= lunes_actual - timedelta(days=7)
	return fecha >= lunes_actual


def validar_fecha_actividad(fecha, periodo, cierre_semanal=True):
	"""Regla 4: el cierre semanal solo se aplica a los ingresos (cierre_semanal=False al corregir sin cambiar la fecha)."""
	hoy = fecha_de_hoy()
	if fecha > hoy:
		raise ValidationError({'fecha': 'La fecha de la actividad no puede estar en el futuro.'})
	if cierre_semanal and not semana_abierta(fecha, hoy):
		raise ValidationError({'fecha': 'El cierre semanal impide registrar una actividad de una semana anterior.'})
	if not periodo.fecha_inicio <= fecha <= periodo.fecha_termino:
		raise ValidationError({'fecha': f'La fecha debe estar dentro del período «{periodo}».'})


def ingresos_del_dia(funcionario, fecha):
	"""Actividades del autor con fecha en ese día: lo que cuenta el tope diario (max_ingresos_diarios)."""
	from .models import Actividad
	desde = timezone.make_aware(__import__('datetime').datetime.combine(fecha, __import__('datetime').time.min))
	hasta = desde + timedelta(days=1)
	return Actividad.objects.filter(funcionario_autor=funcionario, fecha__gte=desde, fecha__lt=hasta).count()


def maximo_diario(periodo):
	return int(periodo.obtener_parametro('max_ingresos_diarios', '7'))


def validar_limite_diario(funcionario, fecha, periodo):
	maximo = maximo_diario(periodo)
	if not funcionario or maximo <= 0:
		return
	if ingresos_del_dia(funcionario, fecha) >= maximo:
		raise ValidationError({'fecha': f'El máximo de ingresos para el día es {maximo}.'})


def periodo_abierto_de(funcionario, fecha):
	"""Período abierto que contiene la fecha y en el que el funcionario tiene metas, o None."""
	from .models import Periodo
	return (Periodo.objects.filter(estado='abierto', fecha_inicio__lte=fecha, fecha_termino__gte=fecha, items__metas__funcionario=funcionario)
			.distinct().order_by('-fecha_inicio').first())


def estado_tope_diario(funcionario, fecha, periodo=None):
	"""Cuántos ingresos lleva hoy frente al máximo del período (A7): el texto explícito para la alerta y el formulario.

	«Hoy llevas X de Y ingresos permitidos.» o, al llegar al tope, «Alcanzaste el máximo de Y ingresos de hoy; los
	siguientes se rechazarán hasta mañana.» None si no hay período abierto con metas o el tope está desactivado (0).
	"""
	periodo = periodo or periodo_abierto_de(funcionario, fecha)
	if funcionario is None or periodo is None:
		return None
	maximo = maximo_diario(periodo)
	if maximo <= 0:
		return None
	ingresos = ingresos_del_dia(funcionario, fecha)
	alcanzado = ingresos >= maximo
	texto = (f'Alcanzaste el máximo de {maximo} ingresos de hoy; los siguientes se rechazarán hasta mañana.' if alcanzado
			 else f'Hoy llevas {ingresos} de {maximo} ingresos permitidos.')
	return {'ingresos': ingresos, 'maximo': maximo, 'alcanzado': alcanzado, 'texto': texto, 'nivel': 'warning' if alcanzado else 'info'}


def evaluar_puntaje(actividad):
	"""Calcula la elegibilidad operativa, conservando el historial aunque no puntúe."""
	if getattr(actividad, 'gestion_interna', False):
		return False, 'Otra gestión: actividad interna solicitada por el delegado.'
	if getattr(actividad, 'tipo_accion', 'ejecucion') == 'gestion_previa':
		return False, 'Gestión previa: no puntúa, pero conserva el historial.'
	if not getattr(actividad, 'contacto_nombre', None) or not getattr(actividad, 'contacto_telefono', None):
		return False, 'Falta el nombre y teléfono del usuario.'
	return True, ''


def dias_ausencia(funcionario, periodo, hasta=None):
	"""Cuenta días de ausencia sin duplicar fechas superpuestas."""
	hasta = hasta or periodo.fecha_termino
	desde = periodo.fecha_inicio
	dias = set()
	# Si las ausencias vienen precargadas (prefetch_related('ausencias')), se filtran aquí sin otra consulta (PARTE B).
	precargadas = getattr(funcionario, '_prefetched_objects_cache', {}).get('ausencias')
	if precargadas is None:
		ausencias = funcionario.ausencias.filter(desde__lte=hasta, hasta__gte=desde)
	else:
		ausencias = [ausencia for ausencia in precargadas if ausencia.desde <= hasta and ausencia.hasta >= desde]
	for ausencia in ausencias:
		inicio = max(desde, ausencia.desde)
		termino = min(hasta, ausencia.hasta)
		dias.update(inicio + timedelta(days=i) for i in range((termino - inicio).days + 1))
	return len(dias)


def porcentaje_esperado_ajustado(funcionario, periodo, fecha=None):
	fecha = min(fecha or timezone.localdate(), periodo.fecha_termino)
	transcurridos, total = periodo._dias_transcurridos(fecha)
	ausentes_transcurridos = dias_ausencia(funcionario, periodo, fecha)
	ausentes_total = dias_ausencia(funcionario, periodo)
	computables_transcurridos = max(transcurridos - ausentes_transcurridos, 0)
	computables_total = max(total - ausentes_total, 1)
	return (Decimal(computables_transcurridos) * 100 / Decimal(computables_total)).quantize(Decimal('0.01'))
