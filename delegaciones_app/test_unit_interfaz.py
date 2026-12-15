"""Pruebas de la interfaz (rediseño terracota): limpieza de mensajes sobre permisos, formularios, semáforo,
ingreso y recursos locales. Solo revisan lo que muestran las plantillas; la protección real sigue en las vistas."""
import re
from datetime import date

from django import forms
from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm
from django.template import Context, Template
from django.test import TestCase
from django.urls import reverse

from .models import Actividad, Delegacion, Validacion
from .pruebas_base import CLAVE_PRUEBA, EscenarioBase, crear_funcionario, fijar_hoy
from .templatetags.sgr_interfaz import avance, campo_sgr, campos, campos_restantes, partes_cifra


MENSAJES_DE_PERMISOS = ('Restringido para tu perfil', 'Permisos mínimos', 'Permisos intermedios', 'Acceso total')


class LimpiezaDePanelesTests(TestCase):
    """CU-26 y CU-26.1 Paneles por perfil (RF-002, RNF-011). Cada perfil ve lo que puede hacer, sin listas de lo que no."""

    def setUp(self):
        self.centro = Delegacion.objects.create(nombre='Centro')
        self.usuarios = {
            'administrador': crear_funcionario('admin.ui', 'administrador'),
            'coordinador': crear_funcionario('coord.ui', 'coordinador'),
            'delegado': crear_funcionario('delegado.ui', 'delegado', delegacion=self.centro),
            'funcionario': crear_funcionario('profesional.ui', 'funcionario', delegacion=self.centro),
        }

    def test_ningun_panel_describe_permisos_ni_restricciones(self):
        """CU-26 Panel por perfil (RF-002, RNF-011). Sin descripciones de permisos ni bloques de restricciones."""
        for perfil, usuario in self.usuarios.items():
            self.client.force_login(usuario)
            respuesta = self.client.get(reverse('panel'))
            self.assertEqual(respuesta.status_code, 200, perfil)
            for mensaje in MENSAJES_DE_PERMISOS:
                self.assertNotContains(respuesta, mensaje, msg_prefix=perfil)
            self.assertNotContains(respuesta, 'Roles:', msg_prefix=perfil)

    def test_el_panel_del_profesional_mantiene_registrar_y_administracion(self):
        """CU-01 Registrar actividad (RF-009) y CU-26.1 (RF-002). El acceso principal sigue en el panel y el menú lleva a Administración."""
        self.client.force_login(self.usuarios['funcionario'])
        respuesta = self.client.get(reverse('panel'))
        self.assertContains(respuesta, 'Registrar actividad con evidencia')
        self.assertContains(respuesta, reverse('actividad_nueva'))
        self.assertContains(respuesta, reverse('mantenedores'))

    def test_el_panel_del_coordinador_no_reserva_ni_detalla_acciones(self):
        """CU-26.1 Panel Coordinador (RF-002). Sin la nota de lo reservado ni los rótulos «crear · editar · eliminar»."""
        self.client.force_login(self.usuarios['coordinador'])
        respuesta = self.client.get(reverse('panel'))
        self.assertNotContains(respuesta, 'quedan reservados al perfil Administrador')
        self.assertNotContains(respuesta, ' · editar')
        self.assertContains(respuesta, reverse('mantenedor_lista', args=['catalogo']))

    def test_la_lista_de_solo_lectura_no_anuncia_el_perfil(self):
        """CU-26.1 Restringir acceso por perfil (RF-002). Sin permiso de agregar no hay botón ni insignia de perfil."""
        self.client.force_login(self.usuarios['funcionario'])
        respuesta = self.client.get(reverse('mantenedor_lista', args=['organizaciones']))
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotContains(respuesta, 'Solo lectura para tu perfil')
        self.assertNotContains(respuesta, reverse('mantenedor_nuevo', args=['organizaciones']))


class PanelesOrdenadosTests(TestCase):
    """CU-26 Panel por perfil (RF-002, RNF-011). Encabezado con la acción principal y el anillo, cifras en una franja y dos columnas."""

    ACCION_PRINCIPAL = {
        'funcionario': ('Registrar actividad con evidencia', 'actividad_nueva', []),
        'delegado': ('Revisar evidencias pendientes', 'actividades', []),
        'coordinador': ('Delegados y asignaciones', 'delegados', []),
        'administrador': ('Crear usuario', 'mantenedor_nuevo', ['funcionarios']),
    }

    def setUp(self):
        self.centro = Delegacion.objects.create(nombre='Centro')
        self.usuarios = {
            'administrador': crear_funcionario('admin.orden', 'administrador'),
            'coordinador': crear_funcionario('coord.orden', 'coordinador'),
            'delegado': crear_funcionario('delegado.orden', 'delegado', delegacion=self.centro),
            'funcionario': crear_funcionario('profesional.orden', 'funcionario', delegacion=self.centro),
        }

    def _panel(self, perfil):
        self.client.force_login(self.usuarios[perfil])
        respuesta = self.client.get(reverse('panel'))
        self.assertEqual(respuesta.status_code, 200, perfil)
        return respuesta.content.decode('utf-8')

    def test_cada_panel_abre_con_su_accion_principal_y_el_anillo(self):
        """CU-26 Panel por perfil (RF-002, RNF-011). La acción principal va en el encabezado, una sola vez, junto al anillo de cumplimiento."""
        for perfil, (texto, ruta, argumentos) in self.ACCION_PRINCIPAL.items():
            html = self._panel(perfil)
            encabezado = html.split('class="panel-hero"', 1)[1].split('</section>', 1)[0]
            self.assertIn(texto, encabezado, perfil)
            self.assertIn(reverse(ruta, args=argumentos), encabezado, perfil)
            self.assertEqual(html.count(texto), 1, perfil)
            self.assertIn('class="anillo ', encabezado, perfil)
            self.assertEqual(html.count('<h1'), 1, perfil)

    def test_los_paneles_ordenan_en_dos_columnas_sin_metricas_ni_mosaicos_sueltos(self):
        """CU-26 Panel por perfil (RNF-011). Una franja de cifras y dos columnas, en vez de filas de cajas del mismo peso."""
        for perfil in self.usuarios:
            html = self._panel(perfil)
            self.assertEqual(html.count('class="cifras-panel'), 1, perfil)
            self.assertIn('class="panel-cuerpo"', html, perfil)
            self.assertIn('class="panel-aside"', html, perfil)
            self.assertNotIn('class="metric', html, perfil)
            self.assertNotIn('class="mosaico', html, perfil)
            self.assertNotIn('role="list"', html, perfil)

    def test_las_cifras_animadas_dejan_el_valor_final_para_el_lector_de_pantalla(self):
        """CU-26 Panel por perfil (RNF-011, RNF-013). El número que cuenta es decorativo; el lector lee el valor real."""
        for perfil in self.usuarios:
            html = self._panel(perfil)
            for cifra in re.findall(r'<strong class="cifra-panel-valor">(.*?)</strong>', html):
                self.assertIn('class="visually-hidden"', cifra, perfil)
                self.assertIn('aria-hidden="true" data-contar=', cifra, perfil)

    def test_avance_deja_el_porcentaje_entre_0_y_100_con_punto(self):
        """CU-26 Panel por perfil (RNF-011). El anillo y las barras se llenan hasta 100 aunque el cumplimiento llegue a 120 %."""
        from decimal import Decimal
        self.assertEqual(avance(Decimal('0.00')), '0')
        self.assertEqual(avance(Decimal('57.61')), '57.61')
        self.assertEqual(avance('57,5'), '57.5')
        self.assertEqual(avance(Decimal('120.00')), '100')
        self.assertEqual(avance(None), '0')


class TableroYRecorridoTests(EscenarioBase, TestCase):
    """CU-13 Actualización de estados (RF-018) y CU-03 Consultar actividad (RF-009). Tubo como tablero y ficha con recorrido."""

    def setUp(self):
        self.crear_escenario()

    def test_el_tubo_agrupa_las_tareas_en_una_columna_por_estado(self):
        """CU-13 Actualización de estados (RF-018, RNF-011). Cuatro columnas con su cantidad; cada tarea aparece una vez, en la de su estado."""
        self.nuevo_compromiso(folio='TAB-PEND', estado='pendiente')
        self.nuevo_compromiso(folio='TAB-PROC', estado='proceso')
        self.client.force_login(self.usuario_autor)
        html = self.client.get(reverse('agenda')).content.decode('utf-8')
        columnas = re.findall(r'<section class="tablero-columna columna-(\w+)"', html)
        self.assertEqual(columnas, ['ingresado', 'pendiente', 'proceso', 'realizado'])
        bloque = html.split('columna-proceso', 1)[1].split('</section>', 1)[0]
        self.assertIn('TAB-PROC', bloque)
        self.assertNotIn('TAB-PEND', bloque)
        self.assertIn('<span class="tablero-conteo">1</span>', bloque)
        self.assertEqual(html.count('>TAB-PEND</h4>'), 1)

    def test_el_cambio_de_vista_solo_aparece_con_javascript(self):
        """CU-13 (RNF-011, RNF-012). «Tablero» y «Lista» son botones con estado; sin JavaScript quedan ocultos y se ve el tablero."""
        self.nuevo_compromiso()
        self.client.force_login(self.usuario_autor)
        html = self.client.get(reverse('agenda')).content.decode('utf-8')
        selector = re.search(r'<div class="selector-vista"[^>]*>', html).group(0)
        self.assertIn('data-requiere-js hidden', selector)
        self.assertIn('data-vista="tablero" aria-pressed="true"', html)
        self.assertIn('data-vista="lista" aria-pressed="false"', html)
        self.assertIn('<details class="panel panel-info', html)

    def test_la_ficha_muestra_el_recorrido_de_la_actividad(self):
        """CU-03 Consultar actividad y CU-11 Validación (RF-009, RF-013). Registro, evidencia, revisión y estado actual en orden."""
        actividad = self.nueva_actividad(estado='aprobada')
        evidencia = self.nueva_evidencia(actividad, estado_revision='aprobada')
        Validacion.objects.create(evidencia=evidencia, funcionario_verificador=self.verificador, decision='aprobada')
        self.client.force_login(self.usuario_autor)
        html = self.client.get(reverse('actividad_detalle', args=[actividad.codigo_verificador])).content.decode('utf-8')
        recorrido = html.split('data-linea-tiempo>', 1)[1].split('</ol>', 1)[0]
        orden = [recorrido.index(texto) for texto in ('Registrada', f'Evidencia {evidencia.codigo_evidencia} subida', 'hito-aprobada', 'Estado actual: Aprobada')]
        self.assertEqual(orden, sorted(orden))
        self.assertIn(self.verificador.nombre, recorrido)

    def test_sin_evidencia_el_recorrido_dice_que_falta(self):
        """CU-03 Consultar actividad (RF-009). Una actividad pendiente sin evidencia avisa lo que falta."""
        actividad = self.nueva_actividad()
        self.client.force_login(self.usuario_autor)
        respuesta = self.client.get(reverse('actividad_detalle', args=[actividad.codigo_verificador]))
        self.assertContains(respuesta, 'Falta subir la evidencia.')


class IndiceDeMantenedoresTests(TestCase):
    """CU-26.1 Restringir acceso por perfil (RF-002, RNF-011). El índice muestra solo las secciones que cada perfil usa."""

    def test_el_profesional_ve_solo_organizaciones_comunitarias(self):
        """CU-26.1 (RF-002). El Profesional ve solo las tarjetas de consulta territorial (organizaciones y las tablas de la Evaluación 3)."""
        self.client.force_login(crear_funcionario('profesional.indice', 'funcionario'))
        respuesta = self.client.get(reverse('mantenedores'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Abrir sección', count=6)
        for slug in ('territorios', 'vecinos', 'membresias', 'hitos', 'subtipos',):
            self.assertContains(respuesta, reverse('mantenedor_lista', args=[slug]), msg_prefix=slug)
        self.assertContains(respuesta, reverse('mantenedor_lista', args=['organizaciones']))
        self.assertNotContains(respuesta, 'No disponible para tu perfil')
        self.assertNotContains(respuesta, 'Sección 01')
        for slug in ('delegaciones', 'cargos', 'roles', 'funcionarios', 'catalogo', 'periodos', 'parametros', 'items', 'metas', 'ajustes', 'ausencias'):
            self.assertNotContains(respuesta, reverse('mantenedor_lista', args=[slug]), msg_prefix=slug)
            self.assertNotContains(respuesta, reverse('mantenedor_nuevo', args=[slug]), msg_prefix=slug)


class FormularioDeActividadTests(EscenarioBase, TestCase):
    """CU-01 Registrar actividad, CU-01.1 y CU-01.2 Validar datos (RF-009, RNF-011, RNF-012)."""

    def setUp(self):
        self.crear_escenario()
        fijar_hoy(self, date(2026, 9, 11))

    def _datos(self, **cambios):
        datos = {
            'delegacion': self.centro.pk, 'item': self.item.pk, 'catalogo': self.catalogo.pk, 'fecha': '2026-09-10T10:00',
            'solicitud_problema': 'Consulta vecinal', 'accion': 'Orientación', 'contacto_nombre': 'Vecina de prueba',
            'contacto_telefono': '912345678', 'tipo_accion': 'ejecucion',
        }
        datos.update(cambios)
        return datos

    def test_el_telefono_invalido_se_marca_junto_al_campo(self):
        """CU-01.2 Validar datos de la actividad (RF-009, RNF-012). El error queda junto al campo, con is-invalid y aria-invalid."""
        self.client.force_login(self.usuario_autor)
        respuesta = self.client.post(reverse('actividad_nueva'), self._datos(contacto_telefono='abc'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('contacto_telefono', respuesta.context['form'].errors)
        html = respuesta.content.decode('utf-8')
        campo = re.search(r'<input[^>]*name="contacto_telefono"[^>]*>', html).group(0)
        self.assertIn('is-invalid', campo)
        self.assertIn('aria-invalid="true"', campo)
        self.assertIn('id_contacto_telefono_error', campo)
        self.assertContains(respuesta, 'id="id_contacto_telefono_error"')
        self.assertContains(respuesta, 'Revisa los campos marcados.')
        self.assertContains(respuesta, 'Guardar actividad')

    def test_el_formulario_agrupa_los_campos_sin_perder_ninguno(self):
        """CU-01 Registrar actividad (RF-009, RNF-011). Bloques con título y todos los campos del formulario."""
        self.client.force_login(self.usuario_autor)
        respuesta = self.client.get(reverse('actividad_nueva'))
        for bloque in ('Dónde y cuándo', 'Qué se hizo', 'Contacto', 'Vinculación', 'Reglas del registro'):
            self.assertContains(respuesta, bloque)
        for nombre in respuesta.context['form'].fields:
            self.assertContains(respuesta, f'name="{nombre}"', count=1, msg_prefix=nombre)
        self.assertNotContains(respuesta, 'Otros datos')

    def test_el_lugar_va_en_donde_y_cuando_y_es_opcional(self):
        """CU-01 Registrar actividad (RF-009). «Lugar» aparece en el bloque «Dónde y cuándo» y no es obligatorio."""
        self.client.force_login(self.usuario_autor)
        html = self.client.get(reverse('actividad_nueva')).content.decode('utf-8')
        bloque = html.split('Dónde y cuándo', 1)[1].split('</fieldset>', 1)[0]
        self.assertIn('name="lugar"', bloque)
        self.assertIn('Lugar (opcional)', bloque)
        respuesta = self.client.post(reverse('actividad_nueva'), self._datos())
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(Actividad.objects.latest('pk').lugar, '')

    def test_el_lugar_se_guarda_y_se_muestra_en_la_ficha(self):
        """CU-01 Registrar actividad y CU-03 Consultar actividad (RF-009). El lugar queda guardado y visible en la ficha."""
        self.client.force_login(self.usuario_autor)
        self.client.post(reverse('actividad_nueva'), self._datos(lugar='Sede junta vecinal Centro'))
        actividad = Actividad.objects.latest('pk')
        self.assertEqual(actividad.lugar, 'Sede junta vecinal Centro')
        respuesta = self.client.get(reverse('actividad_detalle', args=[actividad.codigo_verificador]))
        self.assertContains(respuesta, 'Lugar: Sede junta vecinal Centro')


class IngresoTests(TestCase):
    """CU-32 Iniciar sesión y CU-39 Credenciales incorrectas (RF-002, RNF-011)."""

    def test_el_ingreso_muestra_el_error_general_de_credenciales(self):
        """CU-39 Credenciales incorrectas (RF-002). El aviso general aparece arriba de los campos."""
        crear_funcionario('ingreso.prueba', 'funcionario')
        respuesta = self.client.post(reverse('login'), {'username': 'ingreso.prueba', 'password': 'otra-clave'})
        self.assertEqual(respuesta.status_code, 200)
        error = respuesta.context['form'].non_field_errors()[0]
        self.assertContains(respuesta, error)
        self.assertContains(respuesta, 'alert alert-danger')

    def test_el_ingreso_conserva_textos_y_nombres_de_campos(self):
        """CU-32 Iniciar sesión (RF-002). Mismos textos, mismos name e id, y botón para mostrar la contraseña."""
        respuesta = self.client.get(reverse('login'))
        for texto in ('Ingresar al SGR', '>Ingresar</button>', '¿Olvidaste tu contraseña?', 'name="username"', 'id="id_username"', 'name="password"', 'id="id_password"', 'data-ver-clave="id_password"'):
            self.assertContains(respuesta, texto)

    def test_el_ingreso_correcto_sigue_llegando_al_panel(self):
        """CU-32 Iniciar sesión (RF-002). Con la nueva pantalla se llega igual al panel."""
        crear_funcionario('ingreso.ok', 'funcionario')
        respuesta = self.client.post(reverse('login'), {'username': 'ingreso.ok', 'password': CLAVE_PRUEBA})
        self.assertRedirects(respuesta, reverse('panel'))


class SemaforoTests(TestCase):
    """CU-16 Semáforo de avance (RF-029, RNF-012). Color propio, ícono y el mismo texto del estado."""

    def _insignia(self, estado, clase):
        return Template("{% include 'includes/_semaforo_insignia.html' %}").render(Context({'estado': estado, 'estado_class': clase}))

    def test_la_insignia_muestra_el_texto_del_estado_con_su_icono(self):
        """CU-16 Semáforo (RNF-012). El texto se lee igual que antes; el color no es la única señal."""
        casos = {'Verde': ('success', 'i-visto'), 'Ámbar': ('warning', 'i-advertencia'), 'Rojo': ('danger', 'i-equis'), 'Sin cálculo': ('secondary', 'i-neutro')}
        for estado, (clase, icono) in casos.items():
            html = self._insignia(estado, clase)
            self.assertIn(estado, html)
            self.assertIn(f'semaforo-{clase}', html)
            self.assertIn(f'#{icono}', html)
            self.assertNotIn('bg-', html)


class RecursosLocalesTests(TestCase):
    """RNF-012 y RNF-013 (Ley 19.628). Las páginas cargan solo recursos propios: ninguna IP de funcionario llega a terceros."""

    EXTERNO = re.compile(r'<(?:link|script)\b[^>]*(?:href|src)="(?:https?:)?//', re.IGNORECASE)

    def test_base_carga_sgr_js_y_ningun_recurso_externo(self):
        """RNF-013 Compatibilidad (RF-002). sgr.js se carga con defer y no hay enlaces ni scripts a otros dominios."""
        usuario = crear_funcionario('recursos.ui', 'funcionario')
        for url in (reverse('inicio'), reverse('login'), reverse('institucional')):
            respuesta = self.client.get(url)
            self.assertRegex(respuesta.content.decode('utf-8'), r'js/sgr\.js(\?v=[\w-]+)?" defer', url)
            self.assertIsNone(self.EXTERNO.search(respuesta.content.decode('utf-8')), url)
        self.client.force_login(usuario)
        for url in (reverse('panel'), reverse('actividades'), reverse('mantenedores')):
            respuesta = self.client.get(url)
            self.assertIsNone(self.EXTERNO.search(respuesta.content.decode('utf-8')), url)
            self.assertNotContains(respuesta, 'onclick=', msg_prefix=url)


class PortadaTests(TestCase):
    """RNF-011 Usabilidad y RNF-012 Accesibilidad. Portada con accesos según la sesión y contenido visible sin JavaScript."""

    def test_sin_sesion_ofrece_ingresar_y_territorio(self):
        """RNF-011 Usabilidad. Sin sesión, la portada lleva a ingresar y al territorio, no a pantallas protegidas."""
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, 'De la necesidad territorial al resultado verificable.')
        self.assertContains(respuesta, f'href="{reverse("login")}"')
        self.assertContains(respuesta, f'href="{reverse("institucional")}"')
        self.assertNotContains(respuesta, reverse('actividad_nueva'))
        self.assertNotContains(respuesta, reverse('mantenedores'))

    def test_con_sesion_ofrece_los_mismos_destinos_del_menu(self):
        """RNF-011 Usabilidad. Con sesión, los accesos siguen las condiciones del menú."""
        centro = Delegacion.objects.create(nombre='Centro')
        self.client.force_login(crear_funcionario('portada.pro', 'funcionario', delegacion=centro))
        respuesta = self.client.get(reverse('inicio'))
        for url in (reverse('actividad_nueva'), reverse('dashboard'), reverse('panel'), reverse('actividades'), reverse('agenda')):
            self.assertContains(respuesta, url)
        self.assertContains(respuesta, reverse('delegacion_detalle', args=['Centro']))
        self.assertNotContains(respuesta, reverse('delegados'))

    def test_las_cifras_y_las_respuestas_se_ven_sin_javascript(self):
        """RNF-012 Accesibilidad. El valor final de cada cifra está en el HTML y las respuestas no nacen plegadas."""
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, 'data-contar=', count=3)
        self.assertContains(respuesta, 'data-plegable', count=6)
        self.assertContains(respuesta, 'aria-expanded="true" aria-controls="respuesta-', count=6)
        self.assertNotContains(respuesta, 'class="collapse" id="respuesta-')
        self.assertContains(respuesta, 'ámbar desde el 60 % de lo esperado')
        self.assertContains(respuesta, '<h1', count=1)

    def test_sin_sesion_muestra_cifras_publicas_con_su_fuente(self):
        """RNF-011 Usabilidad. Sin sesión no se ven cifras de gestión interna; sí las de la comuna con su fuente."""
        respuesta = self.client.get(reverse('inicio'))
        for interna in ('Tareas en el tubo de trabajo', 'Tareas que requieren atención', 'Cumplimiento promedio'):
            self.assertNotContains(respuesta, interna)
        self.assertContains(respuesta, 'Fuente: Censo de Población y Vivienda 2024, INE')
        self.client.force_login(crear_funcionario('portada.cifras', 'funcionario'))
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, 'Tareas en el tubo de trabajo')
        self.assertContains(respuesta, 'data-contar=', count=3)

    def test_las_cifras_publicas_son_las_de_territorio(self):
        """RNF-011 Usabilidad. La portada repite la población y la ruralidad que entrega la vista de Territorio."""
        territorio = self.client.get(reverse('institucional')).context
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, f'<span class="visually-hidden">{territorio["poblacion"]}</span>')
        self.assertContains(respuesta, f'<span class="visually-hidden">{territorio["rural"]}</span>')

    def test_ninguna_tarjeta_enlaza_al_seguimiento_de_una_delegacion_ajena(self):
        """CU-26.1 Denegar acceso por ámbito (RF-029). Las tarjetas llevan a Territorio; el seguimiento, solo si se puede abrir."""
        centro = Delegacion.objects.create(nombre='Centro')
        Delegacion.objects.create(nombre='Rural')
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, f'href="{reverse("institucional")}#delegacion-rural"')
        self.assertNotContains(respuesta, reverse('delegacion_detalle', args=['Centro']))
        self.client.force_login(crear_funcionario('portada.centro', 'funcionario', delegacion=centro))
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, reverse('delegacion_detalle', args=['Centro']))
        self.assertNotContains(respuesta, reverse('delegacion_detalle', args=['Rural']))
        self.client.force_login(crear_funcionario('portada.coord', 'coordinador'))
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, reverse('delegacion_detalle', args=['Rural']))

    def test_sin_sesion_los_accesos_rapidos_no_repiten_el_hero(self):
        """RNF-011 Usabilidad. «Ingresar» y «Territorio» están en el hero y en el menú; los accesos rápidos llevan a otras partes."""
        html = self.client.get(reverse('inicio')).content.decode('utf-8')
        accesos = html.split('aria-label="Accesos rápidos"', 1)[1].split('</nav>', 1)[0]
        self.assertNotIn(reverse('login'), accesos)
        self.assertNotIn(f'href="{reverse("institucional")}"', accesos)
        for ancla in ('#como-funciona', '#delegaciones', '#preguntas'):
            self.assertIn(f'href="{ancla}"', accesos)


class EncabezadoPieYAccesibilidadTests(TestCase):
    """RNF-011 Usabilidad y RNF-012 Accesibilidad. Menú con la sección activa, pie en bloques y barra de accesibilidad."""

    def test_el_pie_respeta_la_sesion_y_no_inventa_enlaces(self):
        """RNF-011 Usabilidad. Sin sesión: inicio, territorio, ingreso y recuperación; con sesión: las secciones del menú."""
        respuesta = self.client.get(reverse('institucional'))
        pie = respuesta.content.decode('utf-8').split('<footer', 1)[1]
        for url in (reverse('inicio'), reverse('institucional'), reverse('login'), reverse('password_reset')):
            self.assertIn(f'href="{url}"', pie)
        self.assertIn('Prototipo académico INACAP 2026', pie)
        self.assertNotIn('href="#"', pie)
        self.assertNotIn('http', pie)
        self.client.force_login(crear_funcionario('pie.ui', 'funcionario'))
        pie = self.client.get(reverse('institucional')).content.decode('utf-8').split('<footer', 1)[1]
        for url in (reverse('panel'), reverse('actividades'), reverse('agenda'), reverse('dashboard')):
            self.assertIn(f'href="{url}"', pie)
        self.assertNotIn(reverse('password_reset'), pie)
        self.assertNotIn(reverse('delegados'), pie)

    def test_en_el_pie_cada_destino_aparece_una_sola_vez(self):
        """RNF-011 Usabilidad. Con o sin sesión, el pie no repite enlaces (antes «Territorio» salía dos veces)."""
        destinos = re.compile(r'href="([^"]+)"')
        for usuario in (None, crear_funcionario('pie.unico', 'funcionario')):
            if usuario:
                self.client.force_login(usuario)
            pie = self.client.get(reverse('inicio')).content.decode('utf-8').split('<footer', 1)[1]
            enlaces = destinos.findall(pie)
            self.assertTrue(enlaces)
            self.assertEqual(len(enlaces), len(set(enlaces)), enlaces)
            self.assertEqual(enlaces.count(reverse('institucional')), 1)

    def test_tema_js_se_carga_en_el_head_antes_del_css_y_sin_defer(self):
        """RNF-013 Compatibilidad. El tema se aplica antes de dibujar la página (sin parpadeo) y el navegador sabe que hay dos esquemas."""
        html = self.client.get(reverse('inicio')).content.decode('utf-8')
        cabeza = html.split('</head>', 1)[0]
        etiqueta = re.search(r'<script src="[^"]*js/tema\.js[^"]*"[^>]*>', cabeza)
        self.assertIsNotNone(etiqueta)
        self.assertNotIn('defer', etiqueta.group(0))
        self.assertNotIn('async', etiqueta.group(0))
        self.assertLess(cabeza.index('js/tema.js'), cabeza.index('css/sgr.css'))
        self.assertLess(cabeza.index('js/tema.js'), cabeza.index('bootstrap.min.css'))
        self.assertIn('<meta name="color-scheme" content="light dark">', cabeza)

    def test_el_selector_de_tema_tiene_tres_opciones_con_nombre(self):
        """RNF-012 Accesibilidad. Claro, Oscuro y Automático en el panel de accesibilidad, con aria-pressed y nombre accesible.
        El tema se elige solo ahí: la barra superior no repite un botón de tema junto al de Accesibilidad."""
        respuesta = self.client.get(reverse('inicio'))
        self.assertNotContains(respuesta, 'data-tema-boton')
        self.assertContains(respuesta, 'role="group" aria-labelledby="titulo-tema"')
        for tema, texto in (('claro', 'Claro'), ('oscuro', 'Oscuro'), ('auto', 'Automático')):
            self.assertContains(respuesta, f'data-tema="{tema}" aria-pressed="false"', count=1)
            self.assertContains(respuesta, f'{texto}</button>', count=1)

    def test_el_alto_contraste_respeta_el_tema_oscuro(self):
        """RNF-012 Accesibilidad. El alto contraste ya no fuerza el tema claro: con el tema oscuro hay alto contraste oscuro."""
        tema_js = (settings.BASE_DIR / 'static' / 'js' / 'tema.js').read_text(encoding='utf-8')
        self.assertNotIn("classList.contains('a11y-contrast')", tema_js)
        css = (settings.BASE_DIR / 'static' / 'css' / 'sgr.css').read_text(encoding='utf-8')
        self.assertIn('html.a11y-contrast[data-bs-theme="dark"] {', css)
        self.assertIn('--paper: #000000;', css)

    def test_el_tema_no_cambia_la_etiqueta_html_ni_usa_scripts_en_linea(self):
        """RNF-013 Compatibilidad. data-bs-theme lo pone JavaScript: el servidor no escribe atributos nuevos en <html>."""
        self.client.force_login(crear_funcionario('tema.ui', 'funcionario'))
        for url in (reverse('inicio'), reverse('institucional'), reverse('panel')):
            html = self.client.get(url).content.decode('utf-8')
            self.assertIn('<html lang="es" class="a11y-font-0">', html, url)
            self.assertNotIn('data-bs-theme', html.split('<head>', 1)[0], url)
            for script in re.findall(r'<script\b[^>]*>', html):
                self.assertIn(' src="', script, url)

    def test_la_barra_de_accesibilidad_usa_las_clases_del_kit(self):
        """RNF-012 Accesibilidad. Botones de la barra y clase inicial a11y-font-0 en la etiqueta html."""
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, '<html lang="es" class="a11y-font-0">')
        for accion, texto in (('mas', 'Aumentar texto'), ('menos', 'Achicar texto'), ('contraste', 'Alto contraste'), ('subrayar', 'Links subrayados'), ('reiniciar', 'Reiniciar')):
            self.assertContains(respuesta, f'data-a11y="{accion}"')
            self.assertContains(respuesta, texto)
        self.assertContains(respuesta, 'data-a11y="contraste" aria-pressed="false"')
        self.assertContains(respuesta, 'Ir al contenido principal')

    def test_el_menu_marca_la_seccion_activa_sin_cambiar_sus_enlaces(self):
        """RNF-011 Usabilidad. La sección actual lleva aria-current y el enlace del menú conserva su forma."""
        self.client.force_login(crear_funcionario('menu.ui', 'funcionario'))
        respuesta = self.client.get(reverse('agenda'))
        self.assertContains(respuesta, f'aria-current="page" href="{reverse("agenda")}">Tubo</a>')
        respuesta = self.client.get(reverse('actividades'))
        self.assertContains(respuesta, f'aria-current="page" href="{reverse("actividades")}">Actividades</a>')
        self.assertContains(respuesta, f'href="{reverse("agenda")}">Tubo</a>')

    def test_las_pantallas_principales_tienen_un_solo_h1(self):
        """RNF-012 Accesibilidad. Un solo título principal por pantalla."""
        centro = Delegacion.objects.create(nombre='Centro')
        self.client.force_login(crear_funcionario('h1.ui', 'delegado', delegacion=centro))
        for url in (reverse('panel'), reverse('actividades'), reverse('agenda'), reverse('semaforo'), reverse('dashboard'), reverse('alertas'), reverse('ficha_personal'), reverse('actividad_nueva')):
            self.assertContains(self.client.get(url), '<h1', count=1, msg_prefix=url)


class FiltrosDeInterfazTests(TestCase):
    """RNF-011 y RNF-012. Los filtros de presentación solo agregan clases y ordenan campos."""

    class Formulario(forms.Form):
        nombre = forms.CharField(label='Nombre')
        telefono = forms.CharField(label='Teléfono', help_text='Solo dígitos')
        activo = forms.BooleanField(label='Activo', required=False)
        oculto = forms.CharField(widget=forms.HiddenInput, required=False)

    def test_campo_sgr_agrega_la_clase_de_bootstrap_y_is_invalid(self):
        """RNF-012 Accesibilidad. Con error, el campo lleva is-invalid y aria-invalid; sin error, solo su clase."""
        form = self.Formulario(data={'nombre': '', 'telefono': '123'})
        self.assertFalse(form.is_valid())
        html = campo_sgr(form['nombre'], 'form-control-lg')
        self.assertIn('class="form-control form-control-lg is-invalid"', html)
        self.assertIn('aria-invalid="true"', html)
        self.assertNotIn('is-invalid', campo_sgr(form['telefono']))
        self.assertIn('form-check-input', campo_sgr(form['activo']))
        self.assertNotIn('class=', campo_sgr(form['oculto']))

    def test_campo_sgr_respeta_la_clase_que_ya_trae_el_widget(self):
        """RNF-011 Usabilidad. Un formulario con FormularioBootstrap no repite la clase."""
        form = AuthenticationForm()
        form.fields['username'].widget.attrs['class'] = 'form-control'
        self.assertEqual(campo_sgr(form['username']).count('form-control'), 1)

    def test_campos_y_campos_restantes_no_pierden_ninguno(self):
        """RNF-011 Usabilidad. Agrupar a mano no deja campos fuera ni repite los ocultos."""
        form = self.Formulario()
        self.assertEqual([c.name for c in campos(form, 'telefono nombre inexistente oculto')], ['telefono', 'nombre'])
        self.assertEqual([c.name for c in campos_restantes(form, 'telefono')], ['nombre', 'activo'])

    def test_partes_cifra_separa_el_numero_para_el_conteo(self):
        """RNF-012 Accesibilidad. El conteo parte del número sin formato y termina en el texto original."""
        self.assertEqual(partes_cifra('250.141'), {'plano': '250141', 'decimales': 0, 'texto': '250.141', 'sufijo': ''})
        self.assertEqual(partes_cifra('88,0 %'), {'plano': '88.0', 'decimales': 1, 'texto': '88,0', 'sufijo': '%'})


DELEGACIONES_TERRITORIO = ('Avenida del Mar', 'Centro', 'La Antena', 'Las Compañías', 'La Pampa', 'Rural')


class TerritorioTests(TestCase):
    """RNF-011 y RNF-012. Territorio con cifras del censo y su fuente, esquema accesible y enlaces según el perfil."""

    def test_muestra_el_censo_2024_con_su_fuente(self):
        """RNF-011 Usabilidad. 88,0 % urbana y 12,0 % rural (Censo 2024, INE), con la fuente a la vista."""
        respuesta = self.client.get(reverse('institucional'))
        for texto in ('250.141', '88,0 %', '12,0 %', 'Fuente: Censo de Población y Vivienda 2024, INE'):
            self.assertContains(respuesta, texto)
        self.assertNotContains(respuesta, '89,14')
        self.assertNotContains(respuesta, '10,86')
        self.assertContains(respuesta, 'data-contar=', count=4)

    def test_no_muestra_mensajes_de_permisos_ni_insignias_de_relleno(self):
        """RNF-011 Usabilidad. Sin «Principio de acceso» ni las insignias «Territorio» e «Información institucional de referencia»."""
        respuesta = self.client.get(reverse('institucional'))
        self.assertNotContains(respuesta, 'Principio de acceso')
        self.assertNotContains(respuesta, 'Información institucional de referencia')
        self.assertNotContains(respuesta, 'badge-soft">Territorio')

    def test_sin_sesion_ninguna_tarjeta_enlaza_al_seguimiento(self):
        """RNF-011 Usabilidad. Sin sesión no hay enlaces a pantallas privadas."""
        respuesta = self.client.get(reverse('institucional'))
        for nombre in DELEGACIONES_TERRITORIO:
            self.assertNotContains(respuesta, reverse('delegacion_detalle', args=[nombre]), msg_prefix=nombre)
        self.assertContains(respuesta, '¿Trabajas en una delegación?')

    def test_cada_perfil_ve_solo_el_seguimiento_que_puede_abrir(self):
        """CU-26.1 Denegar acceso por ámbito (RF-029). El Profesional de Centro ve solo Centro; el Coordinador, las seis."""
        centro = Delegacion.objects.create(nombre='Centro')
        self.client.force_login(crear_funcionario('territorio.pro', 'funcionario', delegacion=centro))
        respuesta = self.client.get(reverse('institucional'))
        self.assertContains(respuesta, reverse('delegacion_detalle', args=['Centro']))
        for nombre in DELEGACIONES_TERRITORIO[2:] + DELEGACIONES_TERRITORIO[:1]:
            self.assertNotContains(respuesta, reverse('delegacion_detalle', args=[nombre]), msg_prefix=nombre)
        self.client.force_login(crear_funcionario('territorio.coord', 'coordinador'))
        respuesta = self.client.get(reverse('institucional'))
        for nombre in DELEGACIONES_TERRITORIO:
            self.assertContains(respuesta, reverse('delegacion_detalle', args=[nombre]), count=1, msg_prefix=nombre)

    def test_cada_tarjeta_tiene_su_id_y_el_esquema_es_accesible(self):
        """RNF-012 Accesibilidad. Un id estable por tarjeta, esquema con nombre accesible y un solo h1."""
        respuesta = self.client.get(reverse('institucional'))
        for slug in ('avenida-del-mar', 'centro', 'la-antena', 'las-companias', 'la-pampa', 'rural'):
            self.assertContains(respuesta, f'id="delegacion-{slug}"')
            self.assertContains(respuesta, f'href="#delegacion-{slug}"', count=2)
        self.assertContains(respuesta, 'role="img"')
        self.assertContains(respuesta, 'con sus delegaciones: Avenida del Mar, Centro, La Antena, Las Compañías, La Pampa, Rural.')
        self.assertContains(respuesta, 'Esquema referencial, no a escala')
        self.assertContains(respuesta, '<h1', count=1)
