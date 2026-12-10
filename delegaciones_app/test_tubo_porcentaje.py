"""Regresión de la PARTE 0 (presentación de diciembre): el porcentaje de la delegación sube al aprobar y al confirmar
una tarea del Tubo, y el sistema explica cuando una aprobación no suma.

Defecto reproducido con seed_demo: una tarea que ingresaba al Tubo desde una actividad quedaba con item = None
(tubo.crear_tarea no asignaba ítem), así que al confirmarla como «Realizada» el ítem «Soluciones de ingresos al tubo»
no la contaba y el porcentaje de la delegación no cambiaba. Las fechas se fijan con fijar_hoy(todo=True).
"""
from datetime import date, timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .forms import CompromisoForm
from .medicion import aporte_de_actividad, aviso_de_periodo, periodo_vigente, resultados_por_delegacion
from .models import Actividad, Cargo, Compromiso, Indicador, ItemMedible, Meta, Periodo
from .pruebas_base import EscenarioBase, crear_funcionario, fijar_hoy
from .tubo import AVISO_SIN_ITEM, item_tubo_para

HOY = date(2026, 9, 10)


class PorcentajeAlAprobarTests(EscenarioBase, TestCase):
    """El Delegado aprueba y el porcentaje sube; la tarea del Tubo lleva su ítem y suma al confirmarla."""

    def setUp(self):
        self.crear_escenario()
        fijar_hoy(self, HOY, todo=True)
        ItemMedible.objects.filter(pk=self.item.pk).update(ponderacion=70)
        self.item_tubo = ItemMedible.objects.create(
            cargo=self.cargo, periodo=self.periodo, nombre='Soluciones de ingresos al tubo', ponderacion=30, tipo_calculo='tubo',
        )
        self.meta = Meta.objects.create(item=self.item, funcionario=self.autor, valor_objetivo=4)
        self.meta_tubo = Meta.objects.create(item=self.item_tubo, funcionario=self.autor, valor_objetivo=5, unidad='tareas')
        Indicador.recalcular(Meta.objects.all())

    def _centro(self):
        return next(fila for fila in resultados_por_delegacion(self.periodo) if fila['nombre'] == 'Centro')['cumplimiento']

    def _aprobar(self, actividad, **datos):
        self.client.force_login(self.usuario_verificador)
        return self.client.post(reverse('revisar_actividad', args=[actividad.codigo_verificador, 'aprobar']), datos, follow=True)

    def _registrar_como_profesional(self, **extra):
        self.client.force_login(self.usuario_autor)
        datos = {
            'delegacion': self.centro.pk, 'item': self.item.pk, 'catalogo': self.catalogo.pk, 'fecha': '2026-09-10T10:00',
            'solicitud_problema': 'Luminaria apagada', 'accion': 'Se deriva', 'contacto_nombre': 'Ana Rojas',
            'contacto_telefono': '912345678', 'tipo_accion': 'ejecucion', **extra,
        }
        self.client.post(reverse('actividad_nueva'), datos)
        return Actividad.objects.get(solicitud_problema='Luminaria apagada')

    def test_aprobar_una_actividad_valida_sube_el_porcentaje_de_la_delegacion(self):
        """CP-REG-001 CU-07 Aprobar actividad (RN-003, RN-009, CU-17). Al aprobar sube el cumplimiento de la delegación y el mensaje dice cuánto sumó."""
        actividad = self.nueva_actividad(contacto_nombre='Ana Rojas', contacto_telefono='912345678')
        self.nueva_evidencia(actividad)
        antes = self._centro()
        respuesta = self._aprobar(actividad)
        self.assertGreater(self._centro(), antes)
        self.assertContains(respuesta, f'Actividad {actividad.codigo_verificador} aprobada. Suma 1 a la meta «Atención territorial» de autor-base (ahora 1 de 4 actividades)')
        self.assertContains(self.client.get(reverse('actividad_detalle', args=[actividad.codigo_verificador])), 'Suma 1 a la meta «Atención territorial»')

    def test_la_tarea_del_tubo_lleva_su_item_y_al_confirmarla_sube_el_porcentaje(self):
        """CP-REG-002 CU-13.2 Reflejar cierre de compromiso (RF-050, RF-059). La tarea nace con el ítem «tubo»; confirmarla Realizada sube el ítem y la delegación."""
        actividad = self._registrar_como_profesional(ingresar_al_tubo='on')
        tarea = actividad.compromiso
        self.assertEqual(tarea.item, self.item_tubo)
        self.assertEqual(tarea.fecha_ingreso, HOY)
        antes_item = Indicador.objects.filter(meta=self.meta_tubo).order_by('-fecha_calculo', '-pk').first().cumplimiento
        antes = self._centro()
        self.client.force_login(self.usuario_verificador)
        self.client.post(reverse('compromiso_estado', args=[tarea.pk, 'realizado']), {'observacion': 'Confirmado con el vecino'})
        self.assertEqual(Compromiso.objects.get(pk=tarea.pk).estado, 'realizado')
        despues_item = Indicador.objects.filter(meta=self.meta_tubo).order_by('-fecha_calculo', '-pk').first().cumplimiento
        self.assertEqual((antes_item, despues_item), (0, 100))
        self.assertGreater(self._centro(), antes)

    def test_aprobar_sin_telefono_explica_por_que_no_suma(self):
        """CP-REG-003 CU-07 Aprobar actividad (regla 1 de octubre). Sin nombre y teléfono se aprueba, el porcentaje no cambia y el mensaje dice por qué."""
        actividad = self.nueva_actividad(contacto_nombre='Ana Rojas', contacto_telefono='')
        actividad.full_clean()  # como al registrarla por el formulario: evaluar_puntaje deja cuenta_puntaje=False
        actividad.save()
        self.nueva_evidencia(actividad)
        antes = self._centro()
        respuesta = self._aprobar(actividad)
        actividad.refresh_from_db()
        self.assertEqual(actividad.estado, 'aprobada')
        self.assertEqual(self._centro(), antes)
        self.assertContains(respuesta, 'aprobada, pero no suma a ninguna meta porque falta el nombre y teléfono del usuario')
        ficha = self.client.get(reverse('actividad_detalle', args=[actividad.codigo_verificador]))
        self.assertContains(ficha, 'no suma a ninguna meta porque falta el nombre y teléfono del usuario')

    def test_los_motivos_reales_de_no_sumar(self):
        """CP-REG-004 CU-07 Aprobar actividad (RN-003, RN-013). Gestión interna, gestión previa, ítem sin metas en la delegación y período cerrado."""
        interna = self.nueva_actividad(contacto_nombre='Ana', contacto_telefono='912345678', gestion_interna=True)
        interna.full_clean()
        self.assertIn('es «otra gestión»', aporte_de_actividad(interna)[1])
        previa = self.nueva_actividad(contacto_nombre='Ana', contacto_telefono='912345678', tipo_accion='gestion_previa', solicitud_problema='Previa')
        previa.full_clean()
        self.assertIn('gestión previa', aporte_de_actividad(previa)[1])
        rural = self.nueva_actividad(contacto_nombre='Ana', contacto_telefono='912345678', delegacion=self.rural, solicitud_problema='Rural')
        self.assertEqual(aporte_de_actividad(rural), (False, 'no suma a ninguna meta porque el ítem «Atención territorial» no tiene metas en la delegación Rural'))
        Periodo.objects.filter(pk=self.periodo.pk).update(estado='cerrado')
        rural.item.periodo.refresh_from_db()
        self.assertIn('está cerrado', aporte_de_actividad(rural)[1])

    def test_sin_item_de_tubo_la_tarea_avisa_que_no_suma(self):
        """CP-REG-005 CU-01 Ingresar actividad al Tubo (RF-059). Sin ítem «tubo» con metas en el período, la tarea queda sin ítem y el mensaje lo dice."""
        self.meta_tubo.delete()
        self.client.force_login(self.usuario_autor)
        datos = {
            'delegacion': self.centro.pk, 'item': self.item.pk, 'catalogo': self.catalogo.pk, 'fecha': '2026-09-10T10:00',
            'solicitud_problema': 'Sin ítem', 'accion': 'Se deriva', 'contacto_nombre': 'Ana Rojas',
            'contacto_telefono': '912345678', 'tipo_accion': 'ejecucion', 'ingresar_al_tubo': 'on',
        }
        respuesta = self.client.post(reverse('actividad_nueva'), datos, follow=True)
        self.assertIsNone(Actividad.objects.get(solicitud_problema='Sin ítem').compromiso.item)
        self.assertContains(respuesta, AVISO_SIN_ITEM)

    def test_el_item_del_cargo_del_responsable_y_el_formulario_manual(self):
        """CP-REG-006 CU-13 Crear tarea (RF-050). Con varios ítems «tubo», se elige el del cargo del responsable; el formulario manual lo propone."""
        otro_cargo = Cargo.objects.create(nombre='Gestor social 1')
        otro_item = ItemMedible.objects.create(cargo=otro_cargo, periodo=self.periodo, nombre='Soluciones de ingresos al tubo', ponderacion=10, tipo_calculo='tubo')
        gestor = crear_funcionario('gestor-tubo', 'funcionario', cargo=otro_cargo, delegacion=self.centro).funcionario
        Meta.objects.create(item=otro_item, funcionario=gestor, valor_objetivo=3)
        self.assertEqual(item_tubo_para(self.centro, HOY, gestor), otro_item)
        self.assertEqual(item_tubo_para(self.centro, HOY, self.autor), self.item_tubo)
        self.assertIsNone(item_tubo_para(self.rural, HOY, self.autor))
        self.assertIsNone(item_tubo_para(self.centro, HOY + timedelta(days=60), self.autor))
        self.assertEqual(CompromisoForm(user=self.usuario_autor).initial.get('item'), self.item_tubo.pk)

    def test_el_panel_avisa_si_la_actividad_es_de_otro_periodo(self):
        """CP-REG-007 CU-17 Ver semáforo (RN-007). Si periodo_vigente elige otro período, la pantalla dice a cuál pertenece la actividad aprobada."""
        actividad = self.nueva_actividad(contacto_nombre='Ana Rojas', contacto_telefono='912345678')
        self.nueva_evidencia(actividad)
        self._aprobar(actividad)
        self.assertIsNone(aviso_de_periodo(Actividad.objects.all(), self.periodo))
        octubre = Periodo.objects.create(nombre='Octubre 2026', fecha_inicio=date(2026, 10, 1), fecha_termino=date(2026, 10, 31), estado='abierto')
        item_octubre = ItemMedible.objects.create(cargo=self.cargo, periodo=octubre, nombre='Atención territorial', ponderacion=100)
        Indicador.generar(Meta.objects.create(item=item_octubre, funcionario=self.autor, valor_objetivo=4))
        self.assertEqual(periodo_vigente(), octubre)
        aviso = aviso_de_periodo(Actividad.objects.all(), octubre)
        self.assertIn('Estás viendo el período «Octubre 2026»', aviso['texto'])
        self.assertIn('pertenece al período «Septiembre 2026»', aviso['texto'])
        self.assertEqual(aviso['periodo'], self.periodo)
        for url in ('panel', 'dashboard', 'semaforo'):
            with self.subTest(url=url):
                self.assertContains(self.client.get(reverse(url)), 'pertenece al período «Septiembre 2026»')


class AsignarItemTuboTests(EscenarioBase, TestCase):
    """El comando asignar_item_tubo corrige las tareas antiguas sin ítem y es idempotente."""

    def setUp(self):
        self.crear_escenario()
        fijar_hoy(self, HOY, todo=True)
        ItemMedible.objects.filter(pk=self.item.pk).update(ponderacion=70)
        self.item_tubo = ItemMedible.objects.create(cargo=self.cargo, periodo=self.periodo, nombre='Soluciones de ingresos al tubo', ponderacion=30, tipo_calculo='tubo')
        self.meta_tubo = Meta.objects.create(item=self.item_tubo, funcionario=self.autor, valor_objetivo=2)

    def _ejecutar(self):
        salida = StringIO()
        call_command('asignar_item_tubo', stdout=salida)
        return salida.getvalue()

    def test_corrige_las_tareas_antiguas_y_la_segunda_vez_no_hace_nada(self):
        """CP-REG-008 CU-13 Comando de corrección (RF-050). Asigna el ítem, recalcula y una segunda ejecución no cambia nada."""
        datos = {'solicitante_telefono': '912345678', 'fecha_ingreso': date(2026, 9, 5)}
        realizada = self.nuevo_compromiso(folio='AGR-OLD-1', estado='realizado', **datos)
        abierta = self.nuevo_compromiso(folio='AGR-OLD-2', **datos)
        rural = self.nuevo_compromiso(folio='AGR-OLD-R', delegacion=self.rural, **datos)
        carta = self.nuevo_compromiso(folio='CAR-OLD-1', tipo='carta', **datos)
        fuera = self.nuevo_compromiso(folio='AGR-OLD-F', solicitante_telefono='912345678', fecha_ingreso=date(2026, 8, 20))
        Compromiso.objects.update(item=None)
        salida = self._ejecutar()
        self.assertIn('Tareas actualizadas: 2.', salida)
        self.assertIn('1 tarea(s) de períodos abiertos siguen sin ítem', salida)
        self.assertEqual(Compromiso.objects.get(pk=realizada.pk).item, self.item_tubo)
        self.assertEqual(Compromiso.objects.get(pk=abierta.pk).item, self.item_tubo)
        for sin_cambio in (rural, carta, fuera):
            self.assertIsNone(Compromiso.objects.get(pk=sin_cambio.pk).item)
        ultimo = Indicador.objects.filter(meta=self.meta_tubo).order_by('-fecha_calculo', '-pk').first()
        self.assertEqual((ultimo.avance, ultimo.cumplimiento), (1, 50))
        indicadores = Indicador.objects.count()
        self.assertIn('Tareas actualizadas: 0. Indicadores recalculados: 0.', self._ejecutar())
        self.assertEqual(Indicador.objects.count(), indicadores)
