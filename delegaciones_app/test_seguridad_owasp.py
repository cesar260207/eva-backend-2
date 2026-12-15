"""Mejoras de seguridad de la revisión OWASP Top 10:2025 (diciembre de 2026).

- A02 y A05: política de seguridad de contenido (CSP) en todas las respuestas y ningún script en línea en las páginas.
- A08: la web revisa el contenido real de la evidencia, no solo la extensión (igual que la API de la app).
- A09: cada intento fallido de ingreso queda en la auditoría y se avisa a los administradores ante un bloqueo o ante
  accesos denegados repetidos.
- A10: páginas 404 y 500 propias y registro de errores configurado.
"""
import re

from django.conf import settings
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from .middleware import PoliticaSeguridadContenidoMiddleware
from .models import MENSAJE_CONTENIDO_EVIDENCIA, Auditoria, Evidencia
from .pruebas_base import CLAVE_PRUEBA, EscenarioBase, crear_funcionario

CORREO_SOPORTE = [('Soporte SGR', 'soporte@laserena.example')]


class PoliticaSeguridadContenidoTests(EscenarioBase, TestCase):
    """OWASP A02 y A05: el navegador solo ejecuta scripts del propio SGR."""

    SCRIPT_EN_LINEA = re.compile(r'<script(?![^>]*\bsrc=)[^>]*>', re.IGNORECASE)
    MANEJADOR_EN_LINEA = re.compile(r'<[^>]+\son[a-z]+\s*=', re.IGNORECASE)

    def setUp(self):
        self.crear_escenario()

    def test_las_paginas_envian_la_politica(self):
        politica = self.client.get(reverse('login'))['Content-Security-Policy']
        self.assertIn("script-src 'self';", politica)
        self.assertIn("frame-ancestors 'none'", politica)
        self.assertIn("object-src 'none'", politica)
        self.assertNotIn("script-src 'self' 'unsafe-inline'", politica)

    def test_la_api_tambien_la_envia(self):
        respuesta = self.client.get('/api/v1/yo/')
        self.assertEqual(respuesta.status_code, 401)
        self.assertIn('Content-Security-Policy', respuesta)

    def test_swagger_recibe_la_politica_de_la_documentacion(self):
        middleware = PoliticaSeguridadContenidoMiddleware(lambda request: HttpResponse('ok'))
        respuesta = middleware(RequestFactory().get('/api/docs/'))
        self.assertIn("script-src 'self' 'unsafe-inline'", respuesta['Content-Security-Policy'])

    @override_settings(CSP_SOLO_REPORTE=True)
    def test_modo_solo_reporte(self):
        respuesta = self.client.get(reverse('login'))
        self.assertIn('Content-Security-Policy-Report-Only', respuesta)
        self.assertNotIn('Content-Security-Policy', respuesta)

    @override_settings(CSP_ACTIVA=False)
    def test_se_puede_desactivar(self):
        self.assertNotIn('Content-Security-Policy', self.client.get(reverse('login')))

    def test_ninguna_pagina_usa_scripts_ni_manejadores_en_linea(self):
        """Con la política activa un onclick o un <script> sin src dejaría de funcionar: no debe haber ninguno."""
        actividad = self.nueva_actividad()
        publicas = [reverse('inicio'), reverse('login'), reverse('institucional')]
        privadas = [reverse('panel'), reverse('actividades'), reverse('mantenedores'), reverse('informe'),
                    reverse('informe') + '?tipo=actividades&formato=imprimir', reverse('mantenedor_lista', args=['vecinos']),
                    reverse('actividad_detalle', args=[actividad.codigo_verificador])]
        coordinador = crear_funcionario('coordinador-csp', 'coordinador')
        for url in publicas + privadas:
            if url == privadas[0]:
                self.client.force_login(coordinador)
            respuesta = self.client.get(url)
            self.assertEqual(respuesta.status_code, 200, url)
            html = respuesta.content.decode('utf-8')
            self.assertIsNone(self.SCRIPT_EN_LINEA.search(html), url)
            self.assertIsNone(self.MANEJADOR_EN_LINEA.search(html), url)


class ContenidoDeEvidenciaTests(EscenarioBase, TestCase):
    """OWASP A08: un archivo con otro contenido no entra aunque tenga extensión .jpg, .png o .pdf."""

    def setUp(self):
        self.crear_escenario()
        self.actividad = self.nueva_actividad()

    def _evidencia(self, archivo):
        return Evidencia(actividad=self.actividad, funcionario_autor=self.autor, archivo_vinculo=archivo)

    def test_el_modelo_rechaza_un_archivo_disfrazado(self):
        for nombre, contenido in (('foto.jpg', b'MZ\x90\x00 ejecutable'), ('foto.png', b'<html><script>'), ('acta.pdf', b'\xff\xd8\xff jpg')):
            with self.assertRaises(ValidationError) as error:
                self._evidencia(SimpleUploadedFile(nombre, contenido)).full_clean(exclude=['codigo_evidencia'])
            self.assertIn(MENSAJE_CONTENIDO_EVIDENCIA, str(error.exception), nombre)

    def test_el_modelo_acepta_archivos_reales(self):
        for nombre, contenido in (('foto.jpg', b'\xff\xd8\xff\xe0 jpg'), ('FOTO.PNG', b'\x89PNG\r\n\x1a\n png'), ('acta.pdf', b'%PDF-1.7')):
            self._evidencia(SimpleUploadedFile(nombre, contenido)).full_clean(exclude=['codigo_evidencia'])

    def test_la_web_rechaza_el_archivo_disfrazado(self):
        self.client.force_login(self.usuario_autor)
        respuesta = self.client.post(reverse('evidencia_subir', args=[self.actividad.codigo_verificador]),
                                     {'archivo_vinculo': SimpleUploadedFile('foto.jpg', b'MZ\x90\x00 ejecutable'), 'comentario': 'Foto'})
        self.assertContains(respuesta, MENSAJE_CONTENIDO_EVIDENCIA)
        self.assertFalse(Evidencia.objects.filter(actividad=self.actividad).exists())

    def test_una_evidencia_guardada_no_se_vuelve_a_leer(self):
        evidencia = self.autor.subir_evidencia(self.actividad, SimpleUploadedFile('foto.jpg', b'\xff\xd8\xff\xe0 jpg'), 'Foto')
        evidencia.refresh_from_db()
        evidencia.full_clean(exclude=['codigo_evidencia'])


@override_settings(LOGIN_MAX_INTENTOS=3, LOGIN_BLOQUEO_MINUTOS=15, ADMINS=CORREO_SOPORTE,
                   ALERTA_DENEGADOS_UMBRAL=3, ALERTA_DENEGADOS_MINUTOS=10)
class AlertasDeSeguridadTests(TestCase):
    """OWASP A09: los intentos fallidos quedan registrados y los administradores reciben un aviso."""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.usuario = crear_funcionario('alerta-a09', 'funcionario')

    def _ingresar_mal(self, veces, ip='203.0.113.7'):
        for _ in range(veces):
            self.client.post(reverse('login'), {'username': 'alerta-a09', 'password': 'incorrecta'}, REMOTE_ADDR=ip)

    def test_cada_intento_fallido_queda_en_la_auditoria(self):
        with self.assertLogs('sgr.seguridad', 'INFO'):
            self._ingresar_mal(2)
        fallidos = Auditoria.objects.filter(evento='ingreso_fallido', identificador_registro='alerta-a09')
        self.assertEqual(fallidos.count(), 2)
        self.assertIn('203.0.113.7', fallidos.first().valor_nuevo)
        self.assertNotIn('incorrecta', ' '.join(fallidos.values_list('valor_nuevo', flat=True)))   # nunca la contraseña
        self.assertEqual(len(mail.outbox), 0)

    def test_el_bloqueo_avisa_a_los_administradores(self):
        with self.assertLogs('sgr.seguridad', 'WARNING') as registro:
            self._ingresar_mal(3)
        self.assertTrue(any('Cuenta bloqueada' in linea for linea in registro.output))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('Cuenta bloqueada', mail.outbox[0].subject)
        self.assertEqual(mail.outbox[0].to, ['soporte@laserena.example'])
        self.assertIn('203.0.113.7', mail.outbox[0].body)
        self.assertEqual(Auditoria.objects.filter(evento='bloqueo_ingreso').count(), 1)

    @override_settings(ADMINS=[])
    def test_sin_correos_configurados_el_aviso_queda_en_el_registro(self):
        with self.assertLogs('sgr.seguridad', 'WARNING'):
            self._ingresar_mal(3)
        self.assertEqual(len(mail.outbox), 0)

    def test_el_ingreso_por_la_api_tambien_se_registra_y_avisa(self):
        for _ in range(3):
            self.client.post('/api/token/', {'username': 'alerta-a09', 'password': 'incorrecta'}, content_type='application/json')
        self.assertEqual(Auditoria.objects.filter(evento='ingreso_fallido', entidad='API').count(), 3)
        self.assertEqual(len(mail.outbox), 1)

    def test_un_ingreso_correcto_no_genera_alertas(self):
        respuesta = self.client.post(reverse('login'), {'username': 'alerta-a09', 'password': CLAVE_PRUEBA})
        self.assertEqual(respuesta.status_code, 302)
        self.assertFalse(Auditoria.objects.filter(evento='ingreso_fallido').exists())
        self.assertEqual(len(mail.outbox), 0)

    def test_accesos_denegados_repetidos_avisan_una_vez_por_ventana(self):
        self.client.force_login(self.usuario)
        with self.assertLogs('sgr.seguridad', 'WARNING') as registro:
            for _ in range(5):
                self.assertEqual(self.client.get(reverse('delegados')).status_code, 403)
        self.assertEqual(Auditoria.objects.filter(evento='acceso_denegado').count(), 5)
        self.assertEqual(sum('Accesos denegados repetidos' in linea for linea in registro.output), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('alerta-a09', mail.outbox[0].body)


class ErroresDelServidorTests(TestCase):
    """OWASP A10: páginas de error propias y registro de errores configurado."""

    def test_pagina_404_propia(self):
        respuesta = self.client.get('/esta-ruta-no-existe/')
        self.assertEqual(respuesta.status_code, 404)
        self.assertContains(respuesta, 'Página no encontrada', status_code=404)
        self.assertContains(respuesta, 'Volver al inicio', status_code=404)

    def test_pagina_500_propia_sin_contexto(self):
        html = render_to_string('500.html')          # Django la muestra sin usuario ni menú
        self.assertIn('Ocurrió un problema en el servidor', html)
        self.assertIn('/static/css/sgr.css', html)

    def test_registro_de_errores_configurado(self):
        self.assertIn('django.request', settings.LOGGING['loggers'])
        self.assertIn('correo_admins', settings.LOGGING['loggers']['django.request']['handlers'])
        self.assertIn('sgr.seguridad', settings.LOGGING['loggers'])
