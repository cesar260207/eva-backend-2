"""Pruebas de los endpoints de la app móvil (api/movil.py) y de los filtros de actividades y tareas.

    python manage.py test api.test_movil
"""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext

from delegaciones_app.models import Actividad, Compromiso, Evidencia
from delegaciones_app.pruebas_base import crear_funcionario

from .tests import BaseAPI

PNG = b'\x89PNG\r\n\x1a\n' + b'\x00' * 64
PDF = b'%PDF-1.4\n%prueba\n'
FECHA = '2026-09-10T09:30'


class AppMovilBase(BaseAPI):
    def setUp(self):
        super().setUp()
        self.otro_centro = crear_funcionario('otro-centro', 'funcionario', cargo=self.cargo, delegacion=self.centro)
        self.de_rural = crear_funcionario('prof-rural', 'funcionario', cargo=self.cargo, delegacion=self.rural)

    def datos(self, **cambios):
        datos = {'item': self.item.pk, 'catalogo': self.catalogo.pk, 'fecha': FECHA, 'solicitud_problema': 'Luminaria apagada',
                 'accion': 'Se deriva a Alumbrado', 'contacto_nombre': 'Ana Rojas', 'contacto_telefono': '+56 9 1234 5678'}
        datos.update(cambios)
        return datos

    def registrar(self, usuario=None, **cambios):
        return self.como(usuario or self.profesional).post('/api/v1/formulario-actividad/', self.datos(**cambios), format='json')

    def subir(self, actividad, contenido=PNG, nombre='foto.png', usuario=None):
        cliente = self.como(usuario or self.profesional)
        archivo = SimpleUploadedFile(nombre, contenido)
        return cliente.post(f'/api/v1/actividades/{actividad.pk}/evidencias/', {'archivo': archivo, 'comentario': 'Antes y después'},
                            format='multipart')


class FormularioActividadTests(AppMovilBase):

    def test_las_opciones_son_las_del_perfil(self):
        datos = self.como(self.profesional).get('/api/v1/formulario-actividad/').json()
        self.assertEqual([d['nombre'] for d in datos['delegaciones']], ['Centro'])
        self.assertEqual(datos['delegacion_propia'], self.centro.pk)
        self.assertEqual([i['id'] for i in datos['items']], [self.item.pk])
        self.assertIn(self.catalogo.pk, [t['id'] for t in datos['tipos_atencion']])
        self.assertIn('tope_diario', datos)

    def test_sin_token_responde_401(self):
        self.assertEqual(self.cliente.get('/api/v1/formulario-actividad/').status_code, 401)

    def test_registra_en_su_delegacion_aunque_no_la_envie(self):
        respuesta = self.registrar()
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        actividad = Actividad.objects.get(pk=respuesta.json()['datos']['id'])
        self.assertEqual(actividad.delegacion, self.centro)
        self.assertEqual(actividad.funcionario_autor, self.profesional.funcionario)
        self.assertTrue(respuesta.json()['datos']['codigo_verificador'].startswith('EVD-'))

    def test_no_registra_en_otra_delegacion(self):
        respuesta = self.registrar(delegacion=self.rural.pk)
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('delegacion', respuesta.json()['errores'])
        self.assertFalse(Actividad.objects.exists())

    def test_telefono_invalido_se_informa_en_su_campo(self):
        respuesta = self.registrar(contacto_telefono='abc')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('contacto_telefono', respuesta.json()['errores'])

    def test_faltan_obligatorios(self):
        respuesta = self.como(self.profesional).post('/api/v1/formulario-actividad/', {}, format='json')
        self.assertEqual(respuesta.status_code, 400)
        for campo in ('item', 'catalogo', 'fecha', 'solicitud_problema', 'accion'):
            self.assertIn(campo, respuesta.json()['errores'])

    def test_ingresar_al_tubo_crea_la_tarea(self):
        respuesta = self.registrar(ingresar_al_tubo=True, plazo_tubo='2026-09-25')
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        folio = respuesta.json()['datos']['folio_tubo']
        self.assertTrue(folio)
        tarea = Compromiso.objects.get(folio=folio)
        self.assertEqual(tarea.funcionario_responsable, self.profesional.funcionario)


class EvidenciasTests(AppMovilBase):

    def setUp(self):
        super().setUp()
        self.actividad = self.nueva_actividad()

    def test_el_autor_sube_y_ve_su_evidencia(self):
        respuesta = self.subir(self.actividad)
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        codigo = respuesta.json()['datos']['codigo']
        lista = self.como(self.profesional).get(f'/api/v1/actividades/{self.actividad.pk}/evidencias/').json()
        self.assertTrue(lista['puede_subir'])
        self.assertEqual(lista['resultados'][0]['codigo'], codigo)
        self.assertEqual(lista['resultados'][0]['comentario'], 'Antes y después')
        archivo = self.como(self.profesional).get(f'/api/v1/evidencias/{codigo}/archivo/')
        self.assertEqual(archivo.status_code, 200)
        self.assertEqual(b''.join(archivo.streaming_content), PNG)

    def test_acepta_pdf(self):
        self.assertEqual(self.subir(self.actividad, PDF, 'acta.pdf').status_code, 201)

    def test_otro_funcionario_de_la_delegacion_no_sube(self):
        respuesta = self.subir(self.actividad, usuario=self.otro_centro)
        self.assertEqual(respuesta.status_code, 403)
        self.assertFalse(Evidencia.objects.exists())

    def test_otra_delegacion_no_ve_la_actividad_ni_el_archivo(self):
        codigo = self.subir(self.actividad).json()['datos']['codigo']
        cliente = self.como(self.de_rural)
        self.assertEqual(cliente.get(f'/api/v1/actividades/{self.actividad.pk}/evidencias/').status_code, 404)
        self.assertEqual(cliente.get(f'/api/v1/evidencias/{codigo}/archivo/').status_code, 404)
        self.assertEqual(self.subir(self.actividad, usuario=self.de_rural).status_code, 404)

    def test_sin_token_no_se_entrega_el_archivo(self):
        codigo = self.subir(self.actividad).json()['datos']['codigo']
        self.cliente.credentials()
        self.assertEqual(self.cliente.get(f'/api/v1/evidencias/{codigo}/archivo/').status_code, 401)

    def test_extension_no_permitida(self):
        respuesta = self.subir(self.actividad, b'hola', 'nota.txt')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('archivo', respuesta.json()['errores'])

    def test_contenido_que_no_corresponde_a_la_extension(self):
        respuesta = self.subir(self.actividad, b'MZ\x90\x00 ejecutable', 'foto.png')
        self.assertEqual(respuesta.status_code, 400)
        self.assertFalse(Evidencia.objects.exists())

    @override_settings(EVIDENCIA_TAMANO_MAXIMO_MB=1)
    def test_archivo_demasiado_pesado(self):
        respuesta = self.subir(self.actividad, PNG + b'\x00' * (1024 * 1024 + 1))
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('archivo', respuesta.json()['errores'])

    def test_actividad_aprobada_no_admite_evidencias(self):
        Actividad.objects.filter(pk=self.actividad.pk).update(estado='aprobada')
        self.assertEqual(self.subir(self.actividad).status_code, 400)
        lista = self.como(self.profesional).get(f'/api/v1/actividades/{self.actividad.pk}/evidencias/').json()
        self.assertFalse(lista['puede_subir'])
        self.assertTrue(lista['motivo'])


class FiltrosTests(AppMovilBase):

    def test_mias_y_contador_de_evidencias(self):
        propia = self.nueva_actividad()
        self.nueva_actividad(funcionario_autor=self.otro_centro.funcionario)
        self.subir(propia)
        datos = self.como(self.profesional).get('/api/v1/actividades/?mias=1').json()
        self.assertEqual([a['id'] for a in datos['results']], [propia.pk])
        self.assertEqual(datos['results'][0]['evidencias'], 1)
        self.assertTrue(datos['results'][0]['puede_subir_evidencia'])
        todas = self.como(self.profesional).get('/api/v1/actividades/').json()
        self.assertEqual(todas['count'], 2)
        ajena = next(a for a in todas['results'] if a['id'] != propia.pk)
        self.assertFalse(ajena['puede_subir_evidencia'])

    def test_el_filtro_de_delegacion_no_amplia_el_alcance(self):
        self.nueva_actividad(delegacion=self.rural, funcionario_autor=self.de_rural.funcionario)
        datos = self.como(self.profesional).get(f'/api/v1/actividades/?delegacion={self.rural.pk}').json()
        self.assertEqual(datos['count'], 0)
        datos = self.como(self.coordinador).get(f'/api/v1/actividades/?delegacion={self.rural.pk}').json()
        self.assertEqual(datos['count'], 1)

    def test_filtro_por_estado_y_fechas(self):
        self.nueva_actividad()
        cliente = self.como(self.profesional)
        self.assertEqual(cliente.get('/api/v1/actividades/?estado=aprobada').json()['count'], 0)
        self.assertEqual(cliente.get('/api/v1/actividades/?desde=2026-09-10&hasta=2026-09-10').json()['count'], 1)
        self.assertEqual(cliente.get('/api/v1/actividades/?desde=2026-09-11').json()['count'], 0)

    def test_tareas_mias(self):
        propia = self.nuevo_compromiso(folio='M-1')
        self.nuevo_compromiso(folio='M-2', funcionario_responsable=self.otro_centro.funcionario)
        datos = self.como(self.profesional).get('/api/v1/tareas/?mias=1').json()
        self.assertEqual([t['id'] for t in datos['results']], [propia.pk])
        self.assertEqual(self.como(self.profesional).get('/api/v1/tareas/?mias=1&estado=realizado').json()['count'], 0)

    def test_el_listado_no_hace_una_consulta_por_actividad(self):
        cliente = self.como(self.profesional)
        for _ in range(3):
            self.nueva_actividad()
        with CaptureQueriesContext(connection) as pocas:
            cliente.get('/api/v1/actividades/')
        for _ in range(12):
            self.nueva_actividad()
        with CaptureQueriesContext(connection) as muchas:
            cliente.get('/api/v1/actividades/')
        self.assertEqual(len(pocas.captured_queries), len(muchas.captured_queries))
