"""PARTE B: rendimiento de las páginas con volumen de datos (cargar_volumen).

Dos comprobaciones por página:
- Consultas N+1: se cuentan las consultas con un volumen y luego con más funcionarios, actividades y tareas. Si la
  cantidad crece con los datos, la página hace una consulta por fila (N+1).
- Tiempo: con el volumen cargado, la página responde bajo un umbral amplio (TIEMPO_MAXIMO). Es una alarma gruesa
  para detectar una regresión grave; la medición fina está en docs/PRUEBAS_DE_CARGA.md (Locust).

Las fechas se fijan con fijar_hoy(todo=True): el «hoy» es el jueves 10 de septiembre de 2026.
"""
import time
from datetime import date
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from delegaciones_app.management.commands import cargar_volumen
from delegaciones_app.models import Actividad, Catalogo, Compromiso, Delegacion, Funcionario, Indicador, ItemMedible, Meta, Periodo
from delegaciones_app.pruebas_base import crear_funcionario, fijar_hoy

HOY = date(2026, 9, 10)
TIEMPO_MAXIMO = 3.0  # segundos por página en el servidor de pruebas, con el volumen de setUp


class BaseVolumen(TestCase):
    def setUp(self):
        import shutil
        import tempfile
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        ajuste = override_settings(MEDIA_ROOT=media)
        ajuste.enable()
        self.addCleanup(ajuste.disable)
        fijar_hoy(self, HOY, todo=True)
        self.periodo = Periodo.objects.create(nombre='Septiembre 2026', fecha_inicio=date(2026, 9, 1), fecha_termino=date(2026, 9, 30), estado='abierto')
        Catalogo.objects.create(codigo='AT-CARGA', nombre='Operativo en terreno', tipo='atencion')
        self.centro = Delegacion.objects.create(nombre='Centro')
        Delegacion.objects.create(nombre='Rural')
        self.coordinador = crear_funcionario('coordinador-carga', 'coordinador')

    def cargar(self, prefijo=None, **opciones):
        valores = {'funcionarios': 2, 'actividades': 6, 'semilla': 7, 'confirmar_servidor': True, 'stdout': StringIO()}
        valores.update(opciones)
        if prefijo is None:
            call_command('cargar_volumen', **valores)
        else:
            with mock.patch.object(cargar_volumen, 'PREFIJO', prefijo):
                call_command('cargar_volumen', **valores)
        return valores['stdout'].getvalue()


class CargarVolumenTests(BaseVolumen):
    """B1: el comando crea datos variados, respeta las reglas y se borra sin tocar lo existente."""

    def test_crea_funcionarios_metas_actividades_y_tareas(self):
        """CP-CAR-001 Sin CU (carga de datos, RNF-002). Por delegación: 1 Delegado y N Profesionales con metas, actividades y tareas."""
        salida = self.cargar()
        self.assertIn('Carga lista en «Septiembre 2026»', salida)
        self.assertEqual(Funcionario.objects.filter(usuario__username__startswith='carga.').count(), 2 * 3 + 1)  # + carga.coord
        self.assertEqual(Meta.objects.filter(funcionario__usuario__username__startswith='carga.').count(), 2 * 2 * 2)
        actividades = Actividad.objects.filter(funcionario_autor__usuario__username__startswith='carga.')
        self.assertGreater(actividades.count(), 0)
        self.assertGreater(len(set(actividades.values_list('estado', flat=True))), 1, 'los estados deben variar')
        self.assertTrue(Compromiso.objects.filter(item__tipo_calculo='tubo', descripcion__endswith='(carga)').exists())
        self.assertTrue(Indicador.objects.filter(meta__funcionario__usuario__username__startswith='carga.').exists())

    def test_respeta_el_tope_diario_y_la_fecha_del_periodo(self):
        """CP-CAR-002 Sin CU (carga de datos, RN-015). Ningún funcionario supera el máximo de ingresos de un día."""
        self.cargar(funcionarios=1, actividades=40)
        # El día se calcula en Python, en hora de Chile: TruncDate y __date exigen en MySQL las tablas de zonas
        # horarias, y sin ellas devuelven NULL (todas las actividades caían en un solo «día»). El código de la
        # aplicación ya evita esas funciones por el mismo motivo (auditoria.py, informes.py, models.py).
        from collections import Counter
        from datetime import datetime, time as hora, timedelta
        from django.utils import timezone
        por_dia = Counter((autor, timezone.localtime(fecha).date()) for autor, fecha in Actividad.objects.values_list('funcionario_autor', 'fecha'))
        self.assertLessEqual(max(por_dia.values()), 7)
        manana = timezone.make_aware(datetime.combine(HOY + timedelta(days=1), hora.min))
        self.assertFalse(Actividad.objects.filter(fecha__gte=manana).exists())

    def test_las_cuentas_nuevas_no_tienen_clave_conocida_ni_se_imprime(self):
        """CP-CAR-003 Sin CU (seguridad de la carga, RNF-004). Contraseña aleatoria, no impresa; no toca cuentas que ya existían."""
        clave_antes = self.coordinador.password
        with mock.patch.object(cargar_volumen.secrets, 'token_urlsafe', return_value='CLAVE-ALEATORIA-DE-PRUEBA') as azar:
            salida = self.cargar()
        azar.assert_called_with(24)
        usuario = Funcionario.objects.get(usuario__username='carga.pro.centro.1').usuario
        self.assertTrue(usuario.check_password('CLAVE-ALEATORIA-DE-PRUEBA'))
        self.assertNotIn('CLAVE-ALEATORIA-DE-PRUEBA', salida)
        self.coordinador.refresh_from_db()
        self.assertEqual(self.coordinador.password, clave_antes)

    def test_se_niega_con_debug_false_sin_confirmar(self):
        """CP-CAR-004 Sin CU (seguridad de la carga, RNF-004). Con DEBUG=False exige --confirmar-servidor y no crea nada."""
        with self.assertRaisesMessage(CommandError, 'DEBUG es False'):
            call_command('cargar_volumen', stdout=StringIO())
        self.assertFalse(Funcionario.objects.filter(usuario__username__startswith='carga.').exists())

    def test_no_se_repite_y_borrar_deja_la_base_como_estaba(self):
        """CP-CAR-005 Sin CU (carga de datos, RNF-002). Una segunda carga se rechaza; --borrar elimina solo lo marcado."""
        items_antes = ItemMedible.objects.count()
        self.cargar()
        with self.assertRaisesMessage(CommandError, 'Ya hay datos de carga'):
            self.cargar()
        salida = StringIO()
        call_command('cargar_volumen', borrar=True, confirmar_servidor=True, stdout=salida)
        self.assertIn('Datos de carga eliminados', salida.getvalue())
        self.assertFalse(Funcionario.objects.filter(usuario__username__startswith='carga.').exists())
        self.assertEqual(ItemMedible.objects.count(), items_antes)
        self.assertFalse(Actividad.objects.exists())
        self.assertTrue(Funcionario.objects.filter(pk=self.coordinador.funcionario.pk).exists())

    def test_se_puede_cargar_de_nuevo_aunque_una_cuenta_tenga_auditoria(self):
        """CP-CAR-011 Sin CU (carga de datos, RNF-002, RNF-008). Si una cuenta de carga quedó con auditoría, --borrar la desactiva y la renombra; la carga vuelve a funcionar y el evento sigue en la auditoría.

        Regresión de DEF-26: la cuenta quedaba desactivada con el prefijo «carga.» y el comando repetía «Bórralos antes
        con --borrar» aunque ya se hubieran borrado."""
        from django.contrib.auth.models import User
        from delegaciones_app.models import Auditoria
        self.cargar()
        usuario = User.objects.get(username='carga.pro.centro.1')
        evento = Auditoria.registrar_evento(usuario, 'acceso_denegado', 'Prueba', 'carga')
        call_command('cargar_volumen', borrar=True, confirmar_servidor=True, stdout=StringIO())
        retirada = Funcionario.objects.get(pk=usuario.funcionario.pk)
        self.assertFalse(retirada.estado)
        self.assertFalse(retirada.usuario.is_active)
        self.assertFalse(retirada.usuario.username.startswith('carga.'))
        self.assertTrue(retirada.usuario.username.endswith('carga.pro.centro.1'))
        self.assertEqual(Auditoria.objects.get(pk=evento.pk).funcionario_id, retirada.pk)
        salida = self.cargar()
        self.assertIn('Carga lista', salida)
        self.assertTrue(User.objects.filter(username='carga.pro.centro.1', is_active=True).exists())


class ConsultasYTiempoTests(BaseVolumen):
    """B2: sin consultas N+1 y con tiempos razonables en los paneles y gráficos con volumen."""

    PAGINAS = [
        ('panel del Profesional', 'carga.pro.centro.1', 'panel'),
        ('Mi ficha', 'carga.pro.centro.1', 'ficha_personal'),
        ('panel del Delegado', 'carga.del.centro', 'panel'),
        ('semáforo del Delegado', 'carga.del.centro', 'semaforo'),
        ('dashboard del Coordinador', 'coordinador-carga', 'dashboard'),
        ('semáforo del Coordinador', 'coordinador-carga', 'semaforo'),
        ('tablero del Coordinador', 'coordinador-carga', 'tablero_analitico'),
    ]

    def entrar(self, username):
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.get(username=username))

    def consultas(self, username, ruta):
        self.entrar(username)
        with CaptureQueriesContext(connection) as capturadas:
            respuesta = self.client.get(reverse(ruta))
        self.assertEqual(respuesta.status_code, 200, f'{ruta} con {username}')
        return len(capturadas)

    def test_las_consultas_no_crecen_con_los_datos(self):
        """CP-CAR-006 Sin CU (consultas N+1, RNF-002). Más funcionarios, actividades y tareas no suman consultas por fila."""
        self.cargar()
        antes = {nombre: self.consultas(usuario, ruta) for nombre, usuario, ruta in self.PAGINAS}
        # Segundo lote en las mismas delegaciones: el triple de funcionarios y el doble de actividades por funcionario.
        self.cargar(prefijo='carga.b.', funcionarios=4, actividades=12, semilla=8)
        despues = {nombre: self.consultas(usuario, ruta) for nombre, usuario, ruta in self.PAGINAS}
        self.maxDiff = None
        self.assertEqual(despues, antes)

    def test_las_paginas_responden_bajo_el_umbral_con_volumen(self):
        """CP-CAR-007 Sin CU (tiempo de respuesta, RNF-002). Cada página responde en menos de TIEMPO_MAXIMO con volumen."""
        self.cargar(funcionarios=5, actividades=30)
        for nombre, usuario, ruta in self.PAGINAS:
            self.entrar(usuario)
            inicio = time.perf_counter()
            respuesta = self.client.get(reverse(ruta))
            segundos = time.perf_counter() - inicio
            self.assertEqual(respuesta.status_code, 200)
            self.assertLess(segundos, TIEMPO_MAXIMO, f'{nombre}: {segundos:.2f} s')


class ListadoPaginadoTests(BaseVolumen):
    """DEF-16: el listado de actividades se pagina y los enlaces de página conservan los filtros."""

    def setUp(self):
        super().setUp()
        self.cargar(funcionarios=3, actividades=25)
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.get(username='coordinador-carga'))

    def test_el_listado_se_pagina_y_conserva_los_filtros(self):
        """CP-CAR-008 Sin CU (listado de actividades, RNF-002). 50 por página; «Siguiente» lleva los filtros y no repite filas."""
        from delegaciones_app.views import ACTIVIDADES_POR_PAGINA
        aprobadas = Actividad.objects.filter(estado='aprobada', delegacion=self.centro)
        self.assertGreater(aprobadas.count(), ACTIVIDADES_POR_PAGINA, 'el volumen debe superar una página')
        filtros = {'estado': 'aprobada', 'delegacion': self.centro.pk}
        primera = self.client.get(reverse('actividades'), filtros)
        pagina = primera.context['pagina']
        self.assertEqual(len(pagina.object_list), ACTIVIDADES_POR_PAGINA)
        self.assertEqual(pagina.paginator.count, aprobadas.count())
        self.assertContains(primera, f'href="?estado=aprobada&amp;delegacion={self.centro.pk}&amp;pagina=2"')
        self.assertContains(primera, f'({aprobadas.count()} actividades)')
        segunda = self.client.get(reverse('actividades'), {**filtros, 'pagina': 2})
        filas_1 = {actividad.pk for actividad in pagina}
        filas_2 = {actividad.pk for actividad in segunda.context['pagina']}
        self.assertTrue(filas_2)
        self.assertFalse(filas_1 & filas_2, 'una actividad no puede aparecer en dos páginas')
        self.assertTrue(all(actividad.estado == 'aprobada' and actividad.delegacion_id == self.centro.pk for actividad in segunda.context['pagina']))
        self.assertContains(segunda, f'href="?estado=aprobada&amp;delegacion={self.centro.pk}&amp;pagina=1"')

    def test_una_pagina_fuera_de_rango_muestra_la_ultima(self):
        """CP-CAR-009 Sin CU (listado de actividades, RNF-002). Una página inexistente o no numérica no da error."""
        ultima = self.client.get(reverse('actividades'), {'pagina': 9999}).context['pagina']
        self.assertEqual(ultima.number, ultima.paginator.num_pages)
        self.assertEqual(self.client.get(reverse('actividades'), {'pagina': 'x'}).context['pagina'].number, 1)

    def test_la_pagina_no_crece_con_el_volumen(self):
        """CP-CAR-010 Sin CU (listado de actividades, RNF-002). Con más actividades, la página trae las mismas 50 filas."""
        def tamano():
            return len(self.client.get(reverse('actividades')).content)
        antes = tamano()
        self.cargar(prefijo='carga.b.', funcionarios=3, actividades=25, semilla=8)
        self.assertLess(abs(tamano() - antes), antes * 0.1, 'el tamaño de la página no debe crecer con el volumen')
