"""Defectos menores de la prueba manual del 8 de diciembre (DEF-21 a DEF-24; DEF-20 está en test_panel_funcionario)."""
from datetime import date, datetime
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .alertas import alertas_de_avance_bajo
from .models import Actividad, Ausencia, Indicador, ItemMedible, Meta, Periodo
from .pruebas_base import EscenarioBase, fijar_hoy
from .tubo import ingresar_actividad

JUEVES = date(2026, 9, 10)


class EsperadoConAusenciasTests(EscenarioBase, TestCase):
    """DEF-21: cada fila del semáforo muestra su diferencia junto a su propio esperado, ajustado por ausencias (regla 9).

    Septiembre 2026 (30 días), hoy 10-09: el esperado del período es 10/30 = 33,33 %. El Profesional tiene 1 día de
    ausencia (01-09): 9/29 = 31,03 %. El Delegado no tiene ausencias: 33,33 %. La delegación: (31,03 + 33,33) / 2 = 32,18 %.
    """

    def setUp(self):
        self.crear_escenario()
        fijar_hoy(self, JUEVES, todo=True)
        # La ausencia va primero: registrarla recalcula los indicadores del funcionario (regla 9).
        Ausencia.objects.create(funcionario=self.autor, periodo=self.periodo, tipo='administrativo', desde=date(2026, 9, 1),
                                hasta=date(2026, 9, 1), registrada_por=self.verificador)
        for funcionario, cumplimiento in ((self.autor, 10), (self.verificador, 20)):
            meta = Meta.objects.create(item=self.item, funcionario=funcionario, valor_objetivo=10, unidad='atenciones')
            Indicador.objects.create(meta=meta, periodo=self.periodo, avance=cumplimiento // 10, cumplimiento=cumplimiento, ponderacion=cumplimiento)
        self.client.force_login(self.usuario_verificador)

    def test_cada_fila_muestra_su_esperado_y_la_nota_de_ausencia(self):
        """DEF-21 CU-16 Semáforo de cumplimiento (regla 9). Con 1 día de ausencia: su esperado ajustado y «descuenta 1 día»; sin ausencias, sin nota."""
        respuesta = self.client.get(reverse('semaforo'))
        filas = {persona['funcionario'].pk: persona for persona in respuesta.context['personas']}
        self.assertEqual(filas[self.autor.pk]['texto_diferencia'], '−21,03 puntos frente a 31,03 % (descuenta 1 día de ausencia)')
        self.assertEqual(filas[self.verificador.pk]['texto_diferencia'], '−13,33 puntos frente a 33,33 %')
        self.assertNotIn('ausencia', filas[self.verificador.pk]['texto_diferencia'])
        self.assertContains(respuesta, '−21,03 puntos frente a 31,03 % (descuenta 1 día de ausencia)')

    def test_el_encabezado_explica_el_ajuste_y_la_delegacion_usa_el_promedio(self):
        """DEF-21 CU-16 Semáforo de cumplimiento (regla 9). Encabezado con 33,33 % y la explicación; la delegación, frente a 32,18 %."""
        respuesta = self.client.get(reverse('semaforo'))
        self.assertContains(respuesta, '33,33 % esperado al día. Con ausencias el esperado baja: el de cada persona descuenta sus '
                                       'días de ausencia y el de la delegación es el promedio de su equipo.')
        self.assertContains(respuesta, 'Diferencia con lo esperado: −17,18 puntos frente a 32,18 %')

    def test_la_alerta_usa_el_mismo_esperado_que_el_semaforo(self):
        """DEF-21 CU-31 Consultar alertas (RN-008). La alerta «Avance bajo el umbral» dice la diferencia frente al esperado de la delegación."""
        Indicador.objects.filter(meta__funcionario__in=[self.autor, self.verificador]).update(cumplimiento=5, ponderacion=5)
        alerta, = alertas_de_avance_bajo(self.usuario_verificador, JUEVES)
        self.assertEqual(alerta['motivo'], 'Cumplimiento de 5,00 %: −27,18 puntos frente a 32,18 % esperado al día en Septiembre 2026')


class AprobadasDelPeriodoTests(EscenarioBase, TestCase):
    """DEF-22: la tarjeta «Aprobadas» del panel del Profesional cuenta solo las del período que se está viendo."""

    def setUp(self):
        self.crear_escenario()
        fijar_hoy(self, JUEVES, todo=True)
        meta = Meta.objects.create(item=self.item, funcionario=self.autor, valor_objetivo=20, unidad='atenciones')
        Indicador.objects.create(meta=meta, periodo=self.periodo, avance=1, cumplimiento=Decimal(5), ponderacion=Decimal(5))
        agosto = Periodo.objects.create(nombre='Agosto 2026', fecha_inicio=date(2026, 8, 1), fecha_termino=date(2026, 8, 31), estado='abierto')
        item_agosto = ItemMedible.objects.create(cargo=self.cargo, periodo=agosto, nombre='Atención territorial', ponderacion=100)
        self.nueva_actividad(estado='aprobada')
        for dia in (5, 6):
            self.nueva_actividad(item=item_agosto, estado='aprobada', fecha=timezone.make_aware(datetime(2026, 8, dia, 10, 0)))
        self.client.force_login(self.usuario_autor)

    def test_cuenta_las_del_periodo_y_avisa_las_de_otros(self):
        """DEF-22 CU-06 Consultar ficha personal. 1 aprobada en septiembre y 2 en agosto: la tarjeta dice 1 y avisa las 2 aparte."""
        respuesta = self.client.get(reverse('panel'))
        self.assertEqual(respuesta.context['actividades_aprobadas'], 1)
        self.assertEqual(respuesta.context['aprobadas_otros_periodos'], 2)
        self.assertContains(respuesta, 'del período «Septiembre 2026», suman al avance de las metas')
        self.assertContains(respuesta, '2 más de otros períodos (no suman a este)')

    def test_sin_aprobadas_de_otros_periodos_no_agrega_el_aviso(self):
        """DEF-22 CU-06 Consultar ficha personal. Sin aprobadas de otros períodos, la tarjeta no muestra el aviso."""
        Actividad.objects.filter(item__periodo__nombre='Agosto 2026').delete()
        respuesta = self.client.get(reverse('panel'))
        self.assertEqual(respuesta.context['actividades_aprobadas'], 1)
        self.assertNotContains(respuesta, 'de otros períodos (no suman a este)')


class RecorridoConTuboTests(EscenarioBase, TestCase):
    """DEF-23: el Recorrido de la ficha de actividad muestra el ingreso al Tubo, con quién y cuándo."""

    def setUp(self):
        self.crear_escenario()
        self.client.force_login(self.usuario_autor)

    def test_muestra_el_ingreso_al_tubo_con_su_folio_quien_y_cuando(self):
        """DEF-23 CU-12 Tubo de trabajo. Ingresada por el delegado al aprobar: «Ingresada al Tubo como <folio>», fecha y nombre."""
        actividad = self.nueva_actividad()
        tarea = ingresar_actividad(actividad, self.autor, autor_historial=self.verificador)
        ingreso = tarea.historial.get()
        respuesta = self.client.get(reverse('actividad_detalle', args=[actividad.codigo_verificador]))
        pasos = [paso['titulo'] for paso in respuesta.context['recorrido']]
        self.assertEqual(pasos, ['Registrada', f'Ingresada al Tubo como {tarea.folio}'])
        cuando = timezone.localtime(ingreso.fecha).strftime('%d-%m-%Y %H:%M')
        self.assertContains(respuesta, f'<strong>Ingresada al Tubo como {tarea.folio}</strong><small>{cuando} · {self.verificador.nombre}</small>', html=False)

    def test_una_tarea_ya_existente_se_muestra_como_vinculada(self):
        """DEF-23 CU-12 Tubo de trabajo. Si la actividad se vinculó a una tarea que ya estaba en el Tubo, lo dice así."""
        tarea = self.nuevo_compromiso()
        actividad = self.nueva_actividad(compromiso=tarea)
        respuesta = self.client.get(reverse('actividad_detalle', args=[actividad.codigo_verificador]))
        self.assertContains(respuesta, f'Vinculada a la tarea {tarea.folio} del Tubo')
        self.assertNotContains(respuesta, 'Ingresada al Tubo como')

    def test_sin_tarea_no_hay_paso_del_tubo(self):
        """DEF-23 CU-12 Tubo de trabajo. Una actividad sin tarea vinculada no muestra pasos del Tubo."""
        actividad = self.nueva_actividad()
        respuesta = self.client.get(reverse('actividad_detalle', args=[actividad.codigo_verificador]))
        self.assertEqual([paso['titulo'] for paso in respuesta.context['recorrido']], ['Registrada'])


class TareaVinculadaVaciaTests(EscenarioBase, TestCase):
    """DEF-24 (no reproducido): la lista «Tarea del tubo de trabajo vinculada» viene vacía en el formulario nuevo."""

    def setUp(self):
        self.crear_escenario()
        fijar_hoy(self, JUEVES, todo=True)
        self.nuevo_compromiso(folio='UNI-1')
        self.nuevo_compromiso(folio='UNI-2')
        self.client.force_login(self.usuario_autor)

    def test_el_formulario_nuevo_no_elige_una_tarea(self):
        """DEF-24 CU-01.1 Registrar actividad. Con tareas abiertas en el Tubo, la opción elegida es la vacía «---------»."""
        respuesta = self.client.get(reverse('actividad_nueva'))
        formulario = respuesta.context['form']
        self.assertIsNone(formulario['compromiso'].value())
        self.assertEqual(formulario.fields['compromiso'].queryset.count(), 2)
        lista = str(formulario['compromiso'])
        self.assertIn('<option value="" selected>---------</option>', lista)
        self.assertEqual(lista.count('selected'), 1)
        self.assertIn(lista, respuesta.content.decode())
