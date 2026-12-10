"""Asigna el ítem tipo «tubo» a las tareas del Tubo de trabajo que quedaron sin ítem (PARTE 0.2 c).

Antes de esta corrección, una tarea creada desde una actividad o una gestión social (tubo.crear_tarea) quedaba con
item = None, y el ítem «Soluciones de ingresos al tubo» (tipo_calculo='tubo') no la contaba: confirmarla como
«Realizada» no cambiaba el porcentaje de la delegación. Este comando corrige esas tareas antiguas.

- Solo toca tareas tipo «solicitud» sin ítem, ingresadas dentro de un período abierto.
- El ítem se elige como al crear una tarea nueva (tubo.item_tubo_para): el del período que contiene la fecha de
  ingreso, con metas de la delegación y, si hay varios, el del cargo del responsable.
- Es idempotente: una segunda ejecución no encuentra tareas que corregir y no cambia nada.
- Al final recalcula los indicadores de las metas afectadas con Indicador.recalcular, el mecanismo de siempre.

Uso: python manage.py asignar_item_tubo [--simular]
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from delegaciones_app.models import Compromiso, Indicador, Meta, Periodo
from delegaciones_app.tubo import item_tubo_para


class Command(BaseCommand):
    help = 'Asigna el ítem tipo «tubo» a las tareas del Tubo sin ítem de períodos abiertos y recalcula los indicadores.'

    def add_arguments(self, parser):
        parser.add_argument('--simular', action='store_true', help='Muestra cuántas tareas se corregirían, sin guardar nada.')

    @transaction.atomic
    def handle(self, *args, **options):
        abiertos = list(Periodo.objects.filter(estado='abierto'))
        sin_item = Compromiso.objects.filter(tipo='solicitud', item__isnull=True).select_related('delegacion', 'funcionario_responsable')
        actualizadas, sin_candidato, items = 0, 0, set()
        for tarea in sin_item.order_by('pk'):
            if not any(p.fecha_inicio <= tarea.fecha_ingreso <= p.fecha_termino for p in abiertos):
                continue
            item = item_tubo_para(tarea.delegacion, tarea.fecha_ingreso, tarea.funcionario_responsable)
            if item is None:
                sin_candidato += 1
                continue
            if not options['simular']:
                # update() y no save(): no cambia la versión optimista ni recalcula una vez por tarea; se recalcula al final.
                Compromiso.objects.filter(pk=tarea.pk, item__isnull=True).update(item=item)
            items.add(item.pk)
            actualizadas += 1
        recalculados = 0
        if items and not options['simular']:
            recalculados = len(Indicador.recalcular(Meta.objects.filter(item_id__in=items)))
        verbo = 'se actualizarían' if options['simular'] else 'actualizadas'
        self.stdout.write(f'Tareas {verbo}: {actualizadas}. Indicadores recalculados: {recalculados}.')
        if sin_candidato:
            self.stdout.write(self.style.WARNING(
                f'{sin_candidato} tarea(s) de períodos abiertos siguen sin ítem: su período no tiene un ítem de Tubo con metas en su delegación.'
            ))
