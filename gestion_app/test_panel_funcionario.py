"""PARTE A (presentación de diciembre): el funcionario ve sus metas, sus gráficos de avance y avisos explícitos.

Las fechas se fijan con fijar_hoy(todo=True): las pruebas no dependen del día en que se ejecutan. Escenario base:
período «Septiembre 2026» (1 al 30), ítem «Atención territorial» y una meta de 20 atenciones del Profesional.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from delegaciones_app.alertas import alertas_de
from delegaciones_app.medicion import metas_del_periodo, proyeccion_de_meta, ritmo_necesario, texto_dias_restantes
from delegaciones_app.models import Actividad, Auditoria, Indicador, MensajeDelegado, Meta, ParametroVersionado
from delegaciones_app.pruebas_base import EscenarioBase, crear_funcionario, fijar_hoy

from . import graficos

JUEVES = date(2026, 9, 10)
SABADO = date(2026, 9, 12)


class BasePanel(EscenarioBase):
    def preparar(self, hoy=JUEVES, avance=12, objetivo=20):
        self.crear_escenario()
        self.hoy = fijar_hoy(self, hoy, todo=True)
        self.meta = Meta.objects.create(item=self.item, funcionario=self.autor, valor_objetivo=objetivo, unidad='atenciones')
        cumplimiento = Decimal(avance) * 100 / Decimal(objetivo)
        Indicador.objects.create(meta=self.meta, periodo=self.periodo, avance=avance, cumplimiento=cumplimiento, ponderacion=cumplimiento)

    def actividad_del_dia(self, dia, **cambios):
        return self.nueva_actividad(fecha=timezone.make_aware(datetime.combine(dia, datetime.min.time()).replace(hour=10)), **cambios)

    def fila(self, avance, objetivo=20):
        return {'avance': Decimal(avance), 'objetivo': Decimal(objetivo), 'unidad': 'atenciones', 'meta': self.meta,
                'cumplimiento': Decimal(avance) * 100 / objetivo, 'sin_calculo': False}


class MetasVisiblesTests(BasePanel, TestCase):
    """A1, A3, A4 y A5 en el panel del Profesional."""

    def setUp(self):
        self.preparar()
        self.client.force_login(self.usuario_autor)

    def test_el_panel_muestra_sus_metas_cuanto_falta_y_los_dias_restantes(self):
        """CP-PAN-001 CU-06 Consultar ficha personal (RF-008, CU-17). Metas del período con «Te faltan N», días restantes, barra y torta."""
        respuesta = self.client.get(reverse('panel'))
        self.assertContains(respuesta, 'Mis metas de este período')
        self.assertContains(respuesta, 'Llevas 12 de 20 atenciones (60 %). Te faltan 8 para cumplir tu meta.')
        self.assertContains(respuesta, 'Quedan 21 días del período «Septiembre 2026» (termina el 30-09-2026).')
        self.assertContains(respuesta, 'Para cumplirla necesitas aproximadamente 1 cada 2 días hasta el cierre.')
        self.assertContains(respuesta, 'A tu ritmo actual llegarías a 36 de 20 atenciones (180 %) al cierre: alcanzarías tu meta.')
        self.assertContains(respuesta, 'Mi cumplimiento total')
        self.assertContains(respuesta, 'Mis actividades del período por estado')
        self.assertContains(respuesta, 'Resumen de tu avance')

    def test_una_meta_cumplida_lo_dice(self):
        """CP-PAN-002 CU-06.2 Destacar meta cumplida (RF-008). «Cumpliste tu meta de 20 atenciones.», sin ritmo ni «Te faltan»."""
        Indicador.objects.create(meta=self.meta, periodo=self.periodo, avance=20, cumplimiento=100, ponderacion=100)
        respuesta = self.client.get(reverse('panel'))
        self.assertContains(respuesta, 'Cumpliste tu meta de 20 atenciones.')
        self.assertNotContains(respuesta, 'Te faltan')
        self.assertNotContains(respuesta, 'Para cumplirla')

    def test_el_ultimo_dia_dice_que_el_periodo_termina_hoy(self):
        """CP-PAN-003 CU-17 Ver semáforo (RN-007). El día de término: «termina hoy»."""
        self.assertEqual(texto_dias_restantes(self.periodo, date(2026, 9, 30)), 'El período «Septiembre 2026» termina hoy (30-09-2026).')
        self.assertEqual(texto_dias_restantes(self.periodo, date(2026, 9, 29)), 'Quedan 2 días del período «Septiembre 2026» (termina el 30-09-2026).')

    def test_sin_metas_lo_dice_con_el_enlace_a_mi_ficha(self):
        """CP-PAN-004 CU-06 Consultar ficha personal (RF-008). Sin período con metas, un mensaje claro con el enlace a «Mi ficha»."""
        self.meta.indicadores.all().delete()
        self.meta.delete()
        respuesta = self.client.get(reverse('panel'))
        self.assertContains(respuesta, 'No hay un período vigente con metas para ti.')
        self.assertContains(respuesta, f'href="{reverse("ficha_personal")}"')

    def test_si_el_ritmo_supera_el_tope_diario_lo_avisa(self):
        """CP-PAN-005 CU-06 Consultar ficha personal (RF-008, regla 3). Si el ritmo diario necesario supera max_ingresos_diarios, lo dice."""
        self.hoy.return_value = date(2026, 9, 25)
        Meta.objects.filter(pk=self.meta.pk).update(valor_objetivo=300)
        respuesta = self.client.get(reverse('panel'))
        self.assertContains(respuesta, 'Para cumplirla necesitas 288 por semana (48 por día) hasta el cierre.')
        self.assertContains(respuesta, 'Aunque registres el máximo diario (7), no alcanzarías esta meta.')

    def test_mi_ficha_trae_el_analisis_y_los_graficos(self):
        """CP-PAN-006 CU-06 Consultar ficha personal (RF-008). «Análisis de tu avance» con cifras reales, tortas y tendencia."""
        respuesta = self.client.get(reverse('ficha_personal'))
        self.assertContains(respuesta, 'Análisis de tu avance')
        self.assertContains(respuesta, 'Tu cumplimiento es 60 %, ')
        self.assertContains(respuesta, 'En «Atención territorial» tu ritmo actual es 8,4 atenciones por semana.')
        self.assertContains(respuesta, 'Tendencia semanal de mis actividades')
        self.assertContains(respuesta, 'Llevas 12 de 20 atenciones (60 %). Te faltan 8 para cumplir tu meta.')


class TortaTests(TestCase):
    """A2: la geometría de la torta."""

    def test_los_segmentos_suman_100(self):
        """CP-PAN-007 Sin CU (gráficos, RF-060). Los porcentajes de la torta suman exactamente 100 % y el trazo cabe en la circunferencia."""
        datos = graficos.torta([{'etiqueta': e, 'valor': v, 'serie': i} for i, (e, v) in enumerate((('A', 1), ('B', 1), ('C', 1)), start=1)])
        self.assertEqual(sum(s['porcentaje'] for s in datos['segmentos']), 100)
        self.assertEqual([s['porcentaje'] for s in datos['segmentos']], [Decimal('33.4'), Decimal('33.3'), Decimal('33.3')])
        self.assertTrue(all(s['largo'] + s['resto_trazo'] == 100 for s in datos['segmentos']))
        cumplimiento = graficos.torta_de_cumplimiento(Decimal('60'))
        self.assertEqual([s['porcentaje'] for s in cumplimiento['segmentos']], [60, 40])
        self.assertEqual(graficos.torta_de_cumplimiento(Decimal('135'))['centro'], Decimal('135'))

    def test_sin_datos_no_dibuja_segmentos(self):
        """CP-PAN-008 Sin CU (gráficos, RF-060). Sin datos la torta queda vacía y la plantilla lo dice en texto."""
        datos = graficos.torta([{'etiqueta': 'A', 'valor': 0, 'serie': 1}, {'etiqueta': 'B', 'valor': 0, 'serie': 2}])
        self.assertTrue(datos['vacio'])
        self.assertTrue(all(s['largo'] == 0 for s in datos['segmentos']))
        self.assertEqual(graficos.torta([])['total'], 0)


class ProyeccionTests(BasePanel, TestCase):
    """A6: la regla RN-PRY (proyeccion_de_meta)."""

    def setUp(self):
        self.preparar()

    def test_una_meta_que_se_alcanzaria(self):
        """CP-PAN-009 CU-17 Proyección RN-PRY (propuesta). 12 en 10 días de 30: llegaría a 36 de 20."""
        proyeccion = proyeccion_de_meta(self.fila(12), self.periodo, JUEVES)
        self.assertTrue(proyeccion['alcanzaria'])
        self.assertEqual((proyeccion['dias_transcurridos'], proyeccion['dias_despues_de_hoy'], proyeccion['proyectado']), (10, 20, Decimal('36.00')))

    def test_una_meta_que_no_se_alcanzaria(self):
        """CP-PAN-010 CU-17 Proyección RN-PRY (propuesta). 5 en 10 días: llegaría a 15 de 20 (75 %) y no alcanzaría."""
        proyeccion = proyeccion_de_meta(self.fila(5), self.periodo, JUEVES)
        self.assertFalse(proyeccion['alcanzaria'])
        self.assertEqual(proyeccion['mensaje'], 'A tu ritmo actual llegarías a 15 de 20 atenciones (75 %) al cierre: no alcanzarías tu meta.')

    def test_un_periodo_que_empieza_hoy(self):
        """CP-PAN-011 CU-17 Proyección RN-PRY (propuesta). El primer día cuenta como 1 día transcurrido: sin avance no alcanzaría; con 1, sí."""
        inicio = self.periodo.fecha_inicio
        sin_avance = proyeccion_de_meta(self.fila(0), self.periodo, inicio)
        self.assertEqual((sin_avance['dias_transcurridos'], sin_avance['alcanzaria'], sin_avance['proyectado']), (1, False, Decimal('0.00')))
        self.assertTrue(proyeccion_de_meta(self.fila(1), self.periodo, inicio)['alcanzaria'])

    def test_una_meta_ya_cumplida(self):
        """CP-PAN-012 CU-06.2 Destacar meta cumplida. Una meta cumplida se alcanza y no pide ritmo."""
        self.assertTrue(proyeccion_de_meta(self.fila(20), self.periodo, JUEVES)['alcanzaria'])
        self.assertIsNone(ritmo_necesario(self.fila(20), self.periodo, JUEVES))

    def test_un_item_del_tubo_no_se_proyecta(self):
        """CP-PAN-013 CU-17 Proyección RN-PRY (propuesta). Los ítems del Tubo se miden en % de tareas: sin proyección ni ritmo."""
        self.item.tipo_calculo = 'tubo'
        self.assertIsNone(proyeccion_de_meta(self.fila(1), self.periodo, JUEVES))
        self.assertIsNone(ritmo_necesario(self.fila(1), self.periodo, JUEVES))

    def test_con_menos_de_uno_por_dia_dice_cada_cuantos_dias(self):
        """DEF-20 CU-06 Consultar ficha personal. Faltan 2 en 24 días: «aproximadamente 1 cada 12 días», sin «por día»."""
        ritmo = ritmo_necesario(self.fila(18), self.periodo, date(2026, 9, 7))
        self.assertEqual(ritmo['mensaje'], 'Para cumplirla necesitas aproximadamente 1 cada 12 días hasta el cierre.')
        self.assertNotIn('por día', ritmo['mensaje'])
        self.assertEqual(ritmo['cada_dias'], 12)

    def test_con_uno_o_mas_por_dia_redondea_hacia_arriba(self):
        """DEF-20 CU-06 Consultar ficha personal. Faltan 30 en 21 días (1,43 por día): se redondea hacia arriba a 2 por día."""
        ritmo = ritmo_necesario(self.fila(0, objetivo=30), self.periodo, JUEVES)
        self.assertEqual(ritmo['mensaje'], 'Para cumplirla necesitas 10 por semana (2 por día) hasta el cierre.')
        self.assertIsNone(ritmo['cada_dias'])


class AlertasDelFuncionarioTests(BasePanel, TestCase):
    """A7: alertas del Profesional sobre sí mismo."""

    def setUp(self):
        self.preparar()

    def _motivos(self, usuario=None):
        return [alerta['motivo'] for alerta in alertas_de(usuario or self.usuario_autor, self.hoy.return_value)]

    def test_hoy_aun_no_registras_en_dia_habil(self):
        """CP-PAN-014 CU-31 Consultar alertas (RF-037). Jueves sin registros de hoy: advertencia «Hoy aún no registras actividades»."""
        self.actividad_del_dia(date(2026, 9, 9))
        self.assertTrue(any(m.startswith('Hoy aún no registras actividades.') for m in self._motivos()))

    def test_no_aparece_en_fin_de_semana_ni_si_ya_registro(self):
        """CP-PAN-015 CU-31 Consultar alertas (RF-037). No aparece el sábado ni si ya registró hoy."""
        self.actividad_del_dia(date(2026, 9, 9))
        self.hoy.return_value = SABADO
        self.assertFalse(any(m.startswith('Hoy aún no registras') for m in self._motivos()))
        self.hoy.return_value = JUEVES
        self.actividad_del_dia(JUEVES)
        self.assertFalse(any(m.startswith('Hoy aún no registras') for m in self._motivos()))

    def test_no_se_repite_con_la_alerta_sin_registros(self):
        """CP-PAN-016 CU-31 Consultar alertas (RF-037). Si nunca registró, solo queda la alerta existente «Sin registros»."""
        motivos = self._motivos()
        self.assertIn('autor-base aún no registra actividades', motivos)
        self.assertFalse(any(m.startswith('Hoy aún no registras') for m in motivos))

    def test_peligro_si_la_proyeccion_no_alcanza(self):
        """CP-PAN-017 CU-31 Consultar alertas (RF-037, RN-PRY). «No alcanzarías tu meta de ...» con el mensaje explícito y el enlace a «Mi ficha»."""
        Indicador.objects.create(meta=self.meta, periodo=self.periodo, avance=5, cumplimiento=25, ponderacion=25)
        alertas = [a for a in alertas_de(self.usuario_autor, JUEVES) if a['tipo'] == 'proyeccion']
        self.assertEqual(len(alertas), 1)
        self.assertEqual(alertas[0]['nivel'], 'danger')
        self.assertEqual(alertas[0]['url'], reverse('ficha_personal'))
        self.assertEqual(alertas[0]['motivo'], 'No alcanzarías tu meta de «Atención territorial». A tu ritmo actual llegarías a 15 de 20 atenciones (75 %) al cierre: no alcanzarías tu meta.')

    def test_el_tope_diario_muestra_x_de_y_y_cambia_al_llegar_al_maximo(self):
        """CP-PAN-018 CU-47 Rechazar por tope diario (regla 3, RF-037). «Hoy llevas X de Y»; al tope, advertencia; también en el formulario."""
        for _ in range(2):
            self.actividad_del_dia(JUEVES)
        self.assertIn('Hoy llevas 2 de 7 ingresos permitidos.', self._motivos())
        tope = next(a for a in alertas_de(self.usuario_autor, JUEVES) if a['tipo'] == 'tope_diario')
        self.assertEqual(tope['nivel'], 'info')
        ParametroVersionado.objects.create(periodo=self.periodo, clave='max_ingresos_diarios', valor='2')
        texto = 'Alcanzaste el máximo de 2 ingresos de hoy; los siguientes se rechazarán hasta mañana.'
        tope = next(a for a in alertas_de(self.usuario_autor, JUEVES) if a['tipo'] == 'tope_diario')
        self.assertEqual((tope['nivel'], tope['motivo']), ('warning', texto))
        self.client.force_login(self.usuario_autor)
        self.assertContains(self.client.get(reverse('actividad_nueva')), texto)

    def test_el_delegado_no_recibe_las_alertas_del_profesional(self):
        """CP-PAN-019 CU-31 Consultar alertas (RF-037). Las alertas sobre uno mismo son del Profesional; las del Delegado no cambian."""
        Meta.objects.create(item=self.item, funcionario=self.verificador, valor_objetivo=5)
        self.assertFalse([a for a in alertas_de(self.usuario_verificador, JUEVES) if a['tipo'] in ('sin_registro_hoy', 'proyeccion', 'tope_diario')])

    def test_avance_bajo_usa_coma_decimal(self):
        """CP-PAN-026 CU-31 Consultar alertas (RF-037, RN-008). Regresión DEF-18: «Avance bajo el umbral» con coma decimal, como el resto de la interfaz."""
        Indicador.objects.create(meta=self.meta, periodo=self.periodo, avance=1, cumplimiento=Decimal('5.50'), ponderacion=Decimal('5.50'))
        alerta = next(a for a in alertas_de(self.usuario_verificador, JUEVES) if a['tipo'] == 'avance_bajo')
        self.assertRegex(alerta['motivo'], r'^Cumplimiento de 5,50 %: −\d+,\d{2} puntos frente a \d+,\d{2} % esperado al día en Septiembre 2026$')


class MensajesDelDelegadoTests(BasePanel, TestCase):
    """A9: mensajes del Delegado al funcionario."""

    def setUp(self):
        self.preparar()
        self.rural_prof = crear_funcionario('prof-rural-msg', 'funcionario', cargo=self.cargo, delegacion=self.rural).funcionario

    def _enviar(self, usuario, destinatario, texto='Buen trabajo, sigue así.'):
        self.client.force_login(usuario)
        return self.client.post(reverse('mensaje_nuevo', args=[destinatario.pk]), {'texto': texto})

    def test_el_delegado_escribe_a_alguien_de_su_delegacion_y_queda_auditado(self):
        """CP-PAN-020 CU-17 Ver semáforo (A9). El Delegado envía desde el semáforo a un funcionario de su delegación; el envío queda en la auditoría."""
        self.client.force_login(self.usuario_verificador)
        self.assertContains(self.client.get(reverse('semaforo')), reverse('mensaje_nuevo', args=[self.autor.pk]))
        respuesta = self._enviar(self.usuario_verificador, self.autor)
        self.assertRedirects(respuesta, reverse('semaforo'))
        mensaje = MensajeDelegado.objects.get()
        self.assertEqual((mensaje.autor, mensaje.destinatario, mensaje.leido_en), (self.verificador, self.autor, None))
        self.assertTrue(Auditoria.objects.filter(evento='enviar_mensaje', identificador_registro=str(mensaje.pk), funcionario=self.verificador).exists())

    def test_a_otra_delegacion_no_puede(self):
        """CP-PAN-021 CU-26.1 Denegar acceso por ámbito (A9). El Delegado no escribe a otra delegación: 403 y auditoría."""
        self.assertEqual(self._enviar(self.usuario_verificador, self.rural_prof).status_code, 403)
        self.assertEqual(self.client.get(reverse('mensaje_nuevo', args=[self.rural_prof.pk])).status_code, 403)
        self.assertFalse(MensajeDelegado.objects.exists())
        self.assertTrue(Auditoria.objects.filter(evento='acceso_denegado', entidad='MensajeDelegado').exists())

    def test_un_profesional_no_puede_enviar(self):
        """CP-PAN-022 CU-26.1 Denegar acceso por perfil (A9). El Profesional no envía mensajes: 403."""
        companero = crear_funcionario('companero-msg', 'funcionario', cargo=self.cargo, delegacion=self.centro).funcionario
        self.assertEqual(self._enviar(self.usuario_autor, companero).status_code, 403)
        self.assertFalse(MensajeDelegado.objects.exists())

    def test_la_coordinacion_escribe_a_cualquier_delegacion(self):
        """CP-PAN-023 CU-26 Perfiles y permisos (A9). El Coordinador escribe a un funcionario de cualquier delegación."""
        coordinador = crear_funcionario('coord-msg', 'coordinador', cargo=self.cargo)
        self.assertEqual(self._enviar(coordinador, self.rural_prof).status_code, 302)
        self.assertEqual(MensajeDelegado.objects.get().destinatario, self.rural_prof)

    def test_el_destinatario_lo_ve_y_lo_marca_como_leido(self):
        """CP-PAN-024 CU-06 Consultar ficha personal (A9). Arriba del panel con autor y fecha; al marcarlo leído pasa a «Mi ficha»."""
        self._enviar(self.usuario_verificador, self.autor)
        mensaje = MensajeDelegado.objects.get()
        self.client.force_login(self.usuario_autor)
        panel = self.client.get(reverse('panel'))
        self.assertContains(panel, 'Mensaje de tu delegado')
        self.assertContains(panel, 'De delegado-base')
        self.assertContains(panel, 'Buen trabajo, sigue así.')
        self.client.force_login(self.usuario_verificador)
        self.assertEqual(self.client.post(reverse('mensaje_leido', args=[mensaje.pk])).status_code, 403)
        self.client.force_login(self.usuario_autor)
        self.client.post(reverse('mensaje_leido', args=[mensaje.pk]))
        mensaje.refresh_from_db()
        self.assertIsNotNone(mensaje.leido_en)
        self.assertNotContains(self.client.get(reverse('panel')), 'Mensaje de tu delegado')
        self.assertContains(self.client.get(reverse('ficha_personal')), 'Buen trabajo, sigue así.')

    def test_el_texto_sale_escapado_y_tiene_largo_maximo(self):
        """CP-PAN-025 Sin CU (seguridad, RNF-017). Un <script> se muestra como texto; más de 500 caracteres se rechaza."""
        self._enviar(self.usuario_verificador, self.autor, '<script>alert("x")</script>')
        self.client.force_login(self.usuario_autor)
        panel = self.client.get(reverse('panel'))
        self.assertNotContains(panel, '<script>alert("x")</script>')
        self.assertContains(panel, '&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;')
        respuesta = self._enviar(self.usuario_verificador, self.autor, 'x' * 501)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(MensajeDelegado.objects.count(), 1)
