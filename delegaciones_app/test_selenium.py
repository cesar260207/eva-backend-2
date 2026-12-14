"""PARTE C: pruebas funcionales y de regresión de extremo a extremo con Selenium.

Recorren los flujos críticos en un navegador real, como lo haría una persona, contra el servidor de pruebas de
Django (StaticLiveServerTestCase) y su base de pruebas, nunca la real. Chrome sin interfaz por defecto; Firefox con
SGR_NAVEGADOR=firefox. Si el navegador no está, la clase se salta con un mensaje claro y `manage.py test` sigue
pasando (EC2, GitHub).

Ejecutar solo esta suite: python manage.py test --tag selenium. Resumen con capturas: scripts/ejecutar_selenium.py.
Cada caso guarda capturas en docs/resultados/selenium/<navegador>/ con el código del caso.

Fechas: el escenario usa el mes en curso como período abierto, porque el servidor de pruebas corre en otro hilo y el
formulario propone la fecha y hora reales.
"""
import calendar
import os
import tempfile
from datetime import datetime, time
from unittest import SkipTest

from django.conf import settings
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings, tag
from django.urls import reverse
from django.utils import timezone

from .management.commands.seed_demo import pdf_demo
from .models import Actividad, Auditoria, Cargo, Catalogo, Compromiso, Delegacion, Indicador, ItemMedible, MensajeDelegado, Meta, Periodo
from .paginas_selenium import (
    NavegadorNoDisponible, PaginaActividadNueva, PaginaEvidencia, PaginaIngreso, PaginaPanel, PaginaRevision, PaginaSemaforo, PaginaTubo,
    abrir_navegador, cerrar_navegador,
)
from .pruebas_base import CLAVE_PRUEBA, crear_funcionario
from .tubo import crear_tarea

CARPETA_CAPTURAS = os.path.join(settings.BASE_DIR, 'docs', 'resultados', 'selenium')


@tag('selenium')
class FlujosCriticosSeleniumTests(StaticLiveServerTestCase):
    # La base se vacía entre casos (TransactionTestCase): se restauran los roles y perfiles que crean las migraciones.
    serialized_rollback = True

    @classmethod
    def _fixture_setup(cls):
        """Si antes corrió otro TransactionTestCase sin serialized_rollback (las migraciones de test_integracion), su
        flush recreó los tipos de contenido con otros id y la restauración choca con UNIQUE(app_label, model). Se
        borran antes de restaurar: la base recién vaciada no tiene otros datos que dependan de ellos."""
        from django.contrib.contenttypes.models import ContentType
        ContentType.objects.all().delete()
        ContentType.objects.clear_cache()
        super()._fixture_setup()
        ContentType.objects.clear_cache()

    @classmethod
    def setUpClass(cls):
        try:
            cls.navegador = abrir_navegador()
        except NavegadorNoDisponible as motivo:
            raise SkipTest(f"Pruebas Selenium no ejecutadas: {str(motivo).rstrip('.')}. Instala el navegador o elige otro con SGR_NAVEGADOR.")
        cls.navegador.implicitly_wait(0)  # solo esperas explícitas
        try:
            super().setUpClass()
        except Exception:
            cerrar_navegador(cls.navegador)  # sin servidor de pruebas, el navegador no debe quedar abierto
            raise
        cls.carpeta = os.path.join(CARPETA_CAPTURAS, cls.navegador.sgr_nombre)
        # Versión real del navegador usado, para el resumen (scripts/ejecutar_selenium.py).
        os.makedirs(cls.carpeta, exist_ok=True)
        capacidades = cls.navegador.capabilities
        with open(os.path.join(cls.carpeta, 'navegador.txt'), 'w', encoding='utf-8') as destino:
            destino.write(f"{capacidades.get('browserName', cls.navegador.sgr_nombre)} {capacidades.get('browserVersion', '')}\n")

    @classmethod
    def tearDownClass(cls):
        cerrar_navegador(cls.navegador)
        super().tearDownClass()

    def setUp(self):
        media = tempfile.mkdtemp()
        ajuste = override_settings(MEDIA_ROOT=media)
        ajuste.enable()
        self.addCleanup(ajuste.disable)
        self.navegador.delete_all_cookies()
        hoy = timezone.localdate()
        self.hoy = hoy
        ultimo = calendar.monthrange(hoy.year, hoy.month)[1]
        self.periodo = Periodo.objects.create(nombre=f'Mes {hoy:%m-%Y}', fecha_inicio=hoy.replace(day=1), fecha_termino=hoy.replace(day=ultimo), estado='abierto')
        self.cargo = Cargo.objects.create(nombre='Profesional territorial')
        self.centro = Delegacion.objects.create(nombre='Centro')
        self.item = ItemMedible.objects.create(cargo=self.cargo, periodo=self.periodo, nombre='Atención territorial', ponderacion=70)
        self.item_tubo = ItemMedible.objects.create(cargo=self.cargo, periodo=self.periodo, nombre='Soluciones de ingresos al tubo',
                                                    ponderacion=30, tipo_calculo='tubo')
        self.catalogo = Catalogo.objects.create(codigo='AT-E2E', nombre='Operativo en terreno', tipo='atencion')
        self.usuario_profesional = crear_funcionario('profesional.e2e', 'funcionario', cargo=self.cargo, delegacion=self.centro)
        self.usuario_delegado = crear_funcionario('delegado.e2e', 'delegado', cargo=self.cargo, delegacion=self.centro)
        self.profesional = self.usuario_profesional.funcionario
        self.delegado = self.usuario_delegado.funcionario
        self.meta = Meta.objects.create(item=self.item, funcionario=self.profesional, valor_objetivo=20, unidad='atenciones')
        self.meta_tubo = Meta.objects.create(item=self.item_tubo, funcionario=self.profesional, valor_objetivo=5, unidad='tareas')
        Indicador.recalcular(Meta.objects.all())
        self.archivo = os.path.join(media, 'evidencia-e2e.pdf')
        with open(self.archivo, 'wb') as destino:
            destino.write(pdf_demo('Evidencia de la prueba Selenium'))

    # --- ayudas -------------------------------------------------------------------------------------------------

    def ingresar(self, usuario):
        PaginaIngreso(self.navegador, self.live_server_url).ingresar(usuario.username, CLAVE_PRUEBA)

    def captura(self, pagina, codigo, paso):
        pagina.captura(self.carpeta, f'{codigo}_{paso}')

    def actividad_pendiente(self, **cambios):
        """Una actividad registrada hoy por el Profesional, con su evidencia pendiente de revisión."""
        datos = {
            'delegacion': self.centro, 'item': self.item, 'catalogo': self.catalogo,
            'fecha': timezone.make_aware(datetime.combine(self.hoy, time(9, 0))), 'solicitud_problema': 'Luminaria apagada',
            'accion': 'Se deriva a alumbrado', 'contacto_nombre': 'Ana Rojas', 'contacto_telefono': '912345678', 'tipo_accion': 'ejecucion',
        }
        datos.update(cambios)
        actividad = self.profesional.registrar_actividad(datos)
        self.profesional.subir_evidencia(actividad, _guardar(self.archivo), 'Foto')
        return actividad

    def ultimo_indicador(self, meta):
        return Indicador.objects.filter(meta=meta).order_by('-fecha_calculo', '-pk').first()

    # --- casos --------------------------------------------------------------------------------------------------

    def test_inicio_de_sesion_correcto(self):
        """CP-SEL-001 HU-26 Login con usuario y contraseña válidos (RF-002, RNF-004). Con usuario y clave válidos entra a su panel."""
        pagina = PaginaIngreso(self.navegador, self.live_server_url).ingresar('profesional.e2e', CLAVE_PRUEBA)
        self.assertFalse(pagina.ruta_actual().startswith('/login/'))
        panel = PaginaPanel(self.navegador, self.live_server_url).abrir()
        self.assertIn('Mis metas de este período', panel.texto('main'))
        self.captura(panel, 'CP-SEL-001', 'panel')

    def test_inicio_de_sesion_incorrecto_muestra_el_error(self):
        """CP-SEL-002 HU-26 Login con contraseña incorrecta (RF-002, RNF-004). Con una clave errónea no entra y ve el mensaje de error."""
        pagina = PaginaIngreso(self.navegador, self.live_server_url).ingresar('profesional.e2e', 'clave-equivocada')
        self.assertTrue(pagina.ruta_actual().startswith('/login/'))
        self.assertIn('nombre de usuario y clave correctos', pagina.error())
        self.captura(pagina, 'CP-SEL-002', 'error')

    def test_el_profesional_no_ve_ni_entra_a_administracion(self):
        """CP-SEL-003 CU-26.1 Denegar acceso por perfil (RF-002, RNF-005). Sin opciones de administración; por URL se le niega.

        El Profesional solo consulta catálogos (organizaciones, vecinos, territorios, hitos y subtipos): no ve funcionarios,
        roles, períodos, metas, perfiles ni auditoría. Al entrar por URL recibe la página de acceso denegado (403, DEF-17
        corregido): el aviso de permiso, la barra de navegación y el enlace a «Mi panel», sin datos de la auditoría; el
        intento queda registrado."""
        self.ingresar(self.usuario_profesional)
        indice = PaginaPanel(self.navegador, self.live_server_url).abrir('/administracion/')
        for ruta in ('/administracion/funcionarios/', '/administracion/roles/', '/administracion/periodos/', '/administracion/metas/',
                     '/administracion/perfiles/', '/administracion/auditoria/'):
            self.assertFalse(indice.hay_enlace_a(ruta), f'el Profesional no debe ver {ruta}')
        self.assertTrue(indice.hay_enlace_a('/administracion/organizaciones/'), 'sí consulta las organizaciones')
        self.captura(indice, 'CP-SEL-003', '1_solo_consulta')
        indice.abrir('/administracion/auditoria/')
        contenido = indice.texto('main')
        self.assertIn('Acceso denegado', contenido)
        self.assertIn('No tienes permiso', contenido)
        self.assertNotIn('Auditoría de cambios', contenido, 'no debe mostrar la auditoría')
        self.assertTrue(indice.elementos(f'main a[href="{reverse("panel")}"]'), 'ofrece volver a «Mi panel»')
        self.assertTrue(indice.hay_enlace_a(reverse('actividades')), 'conserva la barra de navegación')
        self.assertTrue(Auditoria.objects.filter(evento='acceso_denegado', identificador_registro='/administracion/auditoria/').exists())
        self.captura(indice, 'CP-SEL-003', '2_acceso_denegado')

    def test_el_profesional_registra_con_evidencia_e_ingresa_al_tubo(self):
        """CP-SEL-004 CU-01 Registrar actividad con evidencia e ingresarla al Tubo (RF-009, RF-012, RF-059). El Profesional marca «Ingresar al Tubo»."""
        self.ingresar(self.usuario_profesional)
        formulario = PaginaActividadNueva(self.navegador, self.live_server_url).abrir()
        self.assertTrue(formulario.tiene_casilla_tubo())
        formulario.completar(delegacion=self.centro.pk, item=self.item.pk, catalogo=self.catalogo.pk, solicitud='Microbasural en pasaje',
                             accion='Visita y derivación', contacto='Luis Pérez', telefono='987654321', ingresar_al_tubo=True)
        self.captura(formulario, 'CP-SEL-004', '1_formulario')
        formulario.guardar()
        self.assertIn('/evidencia/', formulario.ruta_actual(), formulario.errores())
        PaginaEvidencia(self.navegador, self.live_server_url).subir(self.archivo)
        actividad = Actividad.objects.get(solicitud_problema='Microbasural en pasaje')
        self.assertEqual(actividad.evidencias.count(), 1)
        self.assertIsNotNone(actividad.compromiso)
        self.assertEqual(actividad.compromiso.item, self.item_tubo)
        self.assertEqual(actividad.compromiso.funcionario_responsable, self.profesional)
        self.captura(formulario, 'CP-SEL-004', '2_detalle')

    def test_el_delegado_aprueba_y_sube_el_porcentaje(self):
        """CP-SEL-005 CU-11 Validación de actividades (RN-003, RN-009). Al aprobar sube el porcentaje de la delegación en pantalla."""
        actividad = self.actividad_pendiente()
        self.ingresar(self.usuario_delegado)
        panel = PaginaPanel(self.navegador, self.live_server_url).abrir()
        antes = panel.porcentaje_delegacion()
        self.captura(panel, 'CP-SEL-005', '1_antes')
        revision = PaginaRevision(self.navegador, self.live_server_url).abrir_actividad(actividad.codigo_verificador)
        revision.aprobar()
        self.assertTrue(any(f'Actividad {actividad.codigo_verificador} aprobada. Suma 1' in mensaje for mensaje in revision.mensajes()), revision.mensajes())
        self.captura(revision, 'CP-SEL-005', '2_mensaje')
        despues = panel.abrir().porcentaje_delegacion()
        self.assertGreater(despues, antes)
        self.captura(panel, 'CP-SEL-005', '3_despues')

    def test_el_delegado_confirma_la_tarea_y_sube_el_item_del_tubo(self):
        """CP-SEL-006 CU-13.2 Reflejar cierre de compromiso (RF-050, RF-059). Confirmar «Realizada» sube el ítem del Tubo."""
        tarea = crear_tarea(funcionario=self.profesional, delegacion=self.centro, solicitante='Marta Díaz', telefono='955554444',
                            descripcion='Retiro de escombros', fecha_base=self.hoy)
        self.assertEqual(tarea.item, self.item_tubo)
        tarea.estado = 'proceso'
        tarea.save()
        Indicador.recalcular(Meta.objects.all())
        antes_item = self.ultimo_indicador(self.meta_tubo).cumplimiento
        self.ingresar(self.usuario_delegado)
        panel = PaginaPanel(self.navegador, self.live_server_url).abrir()
        antes = panel.porcentaje_delegacion()
        tubo = PaginaTubo(self.navegador, self.live_server_url).abrir_tarea(tarea.pk)
        self.captura(tubo, 'CP-SEL-006', '1_tarea')
        tubo.confirmar_realizada('Confirmado con la vecina')
        self.assertEqual(Compromiso.objects.get(pk=tarea.pk).estado, 'realizado')
        self.assertGreater(self.ultimo_indicador(self.meta_tubo).cumplimiento, antes_item)
        despues = panel.abrir().porcentaje_delegacion()
        self.assertGreater(despues, antes)
        self.captura(panel, 'CP-SEL-006', '2_panel')

    def test_el_panel_del_profesional_muestra_metas_dias_y_torta(self):
        """CP-SEL-007 CU-06 Consultar ficha personal (PARTE A, RF-008). Metas, días restantes, torta y «Te faltan…»."""
        self.ingresar(self.usuario_profesional)
        panel = PaginaPanel(self.navegador, self.live_server_url).abrir()
        metas = panel.mis_metas()
        self.assertIn('Atención territorial', metas)
        self.assertIn('Te faltan 20 para cumplir tu meta', metas)
        self.assertRegex(panel.dias_restantes(), r'Quedan \d+ días? del período|termina hoy')
        self.assertTrue(panel.tiene_torta())
        self.captura(panel, 'CP-SEL-007', 'panel')

    def test_el_delegado_envia_un_mensaje_y_el_profesional_lo_lee(self):
        """CP-SEL-008 CU-06 Consultar ficha personal (A9). El Delegado envía un mensaje desde el semáforo; el Profesional lo ve y lo marca leído."""
        self.ingresar(self.usuario_delegado)
        semaforo = PaginaSemaforo(self.navegador, self.live_server_url).abrir()
        semaforo.enviar_mensaje_a(self.profesional.pk, 'Recuerda subir la evidencia del operativo del martes.')
        self.assertTrue(any('Mensaje enviado a' in mensaje for mensaje in semaforo.mensajes()), semaforo.mensajes())
        self.captura(semaforo, 'CP-SEL-008', '1_enviado')
        PaginaIngreso(self.navegador, self.live_server_url).salir()
        self.ingresar(self.usuario_profesional)
        panel = PaginaPanel(self.navegador, self.live_server_url).abrir()
        self.assertTrue(any('Recuerda subir la evidencia' in texto for texto in panel.mensajes_del_delegado()))
        self.captura(panel, 'CP-SEL-008', '2_recibido')
        panel.marcar_primer_mensaje_leido()
        self.assertEqual(panel.mensajes_del_delegado(), [])
        self.assertIsNotNone(MensajeDelegado.objects.get().leido_en)
        self.captura(panel, 'CP-SEL-008', '3_leido')

    def test_al_superar_el_tope_diario_avisa_y_rechaza(self):
        """CP-SEL-009 CU-47 Rechazar por tope diario (RN-015, A7). Con el tope alcanzado aparece el aviso y el ingreso se rechaza."""
        for numero in range(7):
            Actividad.objects.create(
                funcionario_autor=self.profesional, delegacion=self.centro, item=self.item, catalogo=self.catalogo,
                fecha=timezone.make_aware(datetime.combine(self.hoy, time(8, numero))), solicitud_problema=f'Ingreso {numero}', accion='Acción',
                codigo_verificador=f'E2E-TOPE-{numero}',
            )
        self.ingresar(self.usuario_profesional)
        formulario = PaginaActividadNueva(self.navegador, self.live_server_url).abrir()
        self.assertIn('Alcanzaste el máximo de 7 ingresos de hoy', formulario.aviso_tope())
        formulario.completar(delegacion=self.centro.pk, item=self.item.pk, catalogo=self.catalogo.pk, solicitud='Octavo ingreso',
                             accion='Acción', contacto='Ana', telefono='912345678')
        formulario.guardar()
        self.assertIn('El máximo de ingresos para el día es 7', formulario.errores())
        self.assertFalse(Actividad.objects.filter(solicitud_problema='Octavo ingreso').exists())
        self.captura(formulario, 'CP-SEL-009', 'rechazo')


def _guardar(ruta):
    """Copia el PDF de prueba al almacenamiento de archivos y devuelve su nombre, como lo deja una subida real."""
    from django.core.files.base import ContentFile
    from django.core.files.storage import default_storage
    with open(ruta, 'rb') as origen:
        return default_storage.save('evidencias/e2e/evidencia.pdf', ContentFile(origen.read()))
