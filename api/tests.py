"""Pruebas de la API RESTful (Evaluación Sumativa 4).

Cada clase agrupa las pruebas de una parte: autenticación JWT y respuestas JSON (común), y los mantenedores y la
transacción de cada integrante. Se ejecutan con:  python manage.py test api
"""
import importlib
from datetime import date, timedelta

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import clear_url_caches
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from delegaciones_app.models import (
    Actividad, Auditoria, Ausencia, Catalogo, Compromiso, Delegacion, Funcionario, Hito, ItemMedible, Meta, Organizacion, Periodo,
    ResponsableHito, Rol, Territorio, Vecino,
)
from delegaciones_app.pruebas_base import CLAVE_PRUEBA, EscenarioBase, crear_funcionario, fijar_hoy
from delegaciones_app.rut import digito_verificador

HOY = date(2026, 9, 10)


def rut(cuerpo):
    return f'{cuerpo}-{digito_verificador(cuerpo)}'


class BaseAPI(EscenarioBase, TestCase):
    """Escenario: período abierto de septiembre, delegaciones Centro y Rural, y un usuario de cada perfil."""

    def setUp(self):
        cache.clear()                     # límites de peticiones y bloqueo por intentos parten en cero
        self.crear_escenario()
        fijar_hoy(self, HOY)
        self.admin = crear_funcionario('admin-api', 'administrador', cargo=self.cargo)
        self.coordinador = crear_funcionario('coord-api', 'coordinador', cargo=self.cargo)
        self.delegado = self.usuario_verificador            # delegado de Centro
        self.profesional = self.usuario_autor               # profesional de Centro
        self.cliente = APIClient()

    def token(self, usuario):
        respuesta = self.cliente.post('/api/token/', {'username': usuario.username, 'password': CLAVE_PRUEBA}, format='json')
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        return respuesta.json()

    def como(self, usuario):
        self.cliente.credentials(HTTP_AUTHORIZATION='Bearer ' + self.token(usuario)['access'])
        return self.cliente


# ===================================================================================== Común: JWT y JSON
class AutenticacionJWTTests(BaseAPI):

    def test_obtener_tokens_access_y_refresh(self):
        datos = self.token(self.admin)
        self.assertIn('access', datos)
        self.assertIn('refresh', datos)

    def test_credenciales_incorrectas_responden_401_en_json(self):
        respuesta = self.cliente.post('/api/token/', {'username': 'admin-api', 'password': 'mala'}, format='json')
        self.assertEqual(respuesta.status_code, 401)
        self.assertEqual(respuesta['Content-Type'], 'application/json')
        self.assertEqual(respuesta.json()['detalle'], 'Usuario o contraseña incorrectos.')

    def test_sin_token_el_endpoint_protegido_responde_401(self):
        respuesta = self.cliente.get('/api/v1/actividades/')
        self.assertEqual(respuesta.status_code, 401)
        self.assertIn('Bearer', respuesta.json()['detalle'])

    def test_token_invalido_responde_401(self):
        self.cliente.credentials(HTTP_AUTHORIZATION='Bearer abc.def.ghi')
        respuesta = self.cliente.get('/api/v1/actividades/')
        self.assertEqual(respuesta.status_code, 401)
        self.assertEqual(respuesta.json()['codigo'], 'token_not_valid')

    def test_refresh_entrega_un_access_nuevo_y_el_refresh_usado_queda_revocado(self):
        refresh = self.token(self.admin)['refresh']
        respuesta = self.cliente.post('/api/token/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('access', respuesta.json())
        # Rotación: el refresh anterior ya no sirve.
        self.assertEqual(self.cliente.post('/api/token/refresh/', {'refresh': refresh}, format='json').status_code, 401)

    def test_logout_revoca_el_refresh(self):
        refresh = self.token(self.admin)['refresh']
        self.assertEqual(self.cliente.post('/api/token/logout/', {'refresh': refresh}, format='json').status_code, 200)
        self.assertEqual(self.cliente.post('/api/token/refresh/', {'refresh': refresh}, format='json').status_code, 401)

    @override_settings(LOGIN_MAX_INTENTOS=5)
    def test_bloqueo_tras_cinco_intentos_fallidos(self):
        for _ in range(5):
            self.cliente.post('/api/token/', {'username': 'admin-api', 'password': 'mala'}, format='json')
        respuesta = self.cliente.post('/api/token/', {'username': 'admin-api', 'password': CLAVE_PRUEBA}, format='json')
        self.assertEqual(respuesta.status_code, 401)
        self.assertIn('bloqueado', respuesta.json()['detalle'])

    def test_contrasena_temporal_no_recibe_token(self):
        Funcionario.objects.filter(usuario=self.profesional).update(debe_cambiar_contrasena=True)
        respuesta = self.cliente.post('/api/token/', {'username': self.profesional.username, 'password': CLAVE_PRUEBA}, format='json')
        self.assertEqual(respuesta.status_code, 403)

    def test_registro_inexistente_responde_404_en_json(self):
        respuesta = self.como(self.admin).get('/api/v1/catalogo/999999/')
        self.assertEqual(respuesta.status_code, 404)
        self.assertIn('detalle', respuesta.json())

    def _documentacion_activa(self):
        """Swagger solo existe con API_DOCS=True (por defecto, solo en desarrollo): se activa y se recargan las rutas."""
        import api.urls
        import gestion_laserena.urls

        def recargar():
            importlib.reload(api.urls)
            importlib.reload(gestion_laserena.urls)
            clear_url_caches()
        ajuste = override_settings(API_DOCS=True)
        ajuste.enable()
        self.addCleanup(recargar)
        self.addCleanup(ajuste.disable)
        recargar()

    def test_swagger_apagado_por_defecto_en_produccion(self):
        """OWASP A02: con DEBUG=False y sin API_DOCS en el .env, /api/docs/ y /api/schema/ no existen (404)."""
        from django.conf import settings
        self.assertFalse(settings.DEBUG)
        self.assertFalse(settings.API_DOCS)
        self.cliente.force_login(self.admin)
        for ruta in ('/api/docs/', '/api/redoc/', '/api/schema/'):
            self.assertEqual(self.cliente.get(ruta).status_code, 404, ruta)

    def test_swagger_y_esquema_disponibles_con_sesion(self):
        self._documentacion_activa()
        self.cliente.force_login(self.profesional)              # sesión de la web
        self.assertEqual(self.cliente.get('/api/docs/').status_code, 200)
        esquema = self.cliente.get('/api/schema/')
        self.assertEqual(esquema.status_code, 200)
        self.assertIn(b'bearer', esquema.content.lower())

    def test_swagger_y_esquema_ocultos_sin_sesion(self):
        self._documentacion_activa()
        docs = self.cliente.get('/api/docs/')
        self.assertEqual(docs.status_code, 302)                 # lleva a iniciar sesión en la web
        self.assertIn('/api/docs/', docs['Location'])
        self.assertEqual(self.cliente.get('/api/redoc/').status_code, 302)
        esquema = self.cliente.get('/api/schema/')
        self.assertIn(esquema.status_code, (401, 403))
        self.assertNotIn(b'/api/v1/', esquema.content)

    def test_esquema_con_token_jwt(self):
        self._documentacion_activa()
        self.assertEqual(self.como(self.profesional).get('/api/schema/').status_code, 200)


# ===================================================================================== Integrante 1
class Integrante1ActividadesTests(BaseAPI):

    def datos_actividad(self, **cambios):
        datos = {'item': self.item.pk, 'catalogo': self.catalogo.pk, 'fecha': '2026-09-10T10:00:00-03:00',
                 'solicitud_problema': 'Luminaria apagada', 'accion': 'Se deriva a Alumbrado', 'contacto_nombre': 'María Pérez',
                 'contacto_telefono': '+56 9 1234 5678'}
        datos.update(cambios)
        return datos

    def test_crud_catalogo(self):
        api = self.como(self.admin)
        creado = api.post('/api/v1/catalogo/', {'codigo': 'AT-API', 'nombre': 'Orientación', 'tipo': 'atencion'}, format='json')
        self.assertEqual(creado.status_code, 201, creado.content)
        pk = creado.json()['datos']['id']
        self.assertEqual(api.get(f'/api/v1/catalogo/{pk}/').json()['codigo'], 'AT-API')
        self.assertEqual(api.put(f'/api/v1/catalogo/{pk}/', {'codigo': 'AT-API', 'nombre': 'Orientación social', 'tipo': 'atencion'}, format='json').status_code, 200)
        self.assertEqual(api.delete(f'/api/v1/catalogo/{pk}/').status_code, 200)
        self.assertFalse(Catalogo.objects.filter(pk=pk).exists())

    def test_catalogo_codigo_duplicado_responde_400(self):
        respuesta = self.como(self.admin).post('/api/v1/catalogo/', {'codigo': 'AT-BASE', 'nombre': 'Otro', 'tipo': 'atencion'}, format='json')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('codigo', respuesta.json()['errores'])

    def test_catalogo_en_uso_se_desactiva_al_eliminar(self):
        self.nueva_actividad()
        respuesta = self.como(self.admin).delete(f'/api/v1/catalogo/{self.catalogo.pk}/')
        self.assertEqual(respuesta.status_code, 200)
        self.catalogo.refresh_from_db()
        self.assertFalse(self.catalogo.activo)

    def test_profesional_no_crea_catalogo_403(self):
        respuesta = self.como(self.profesional).post('/api/v1/catalogo/', {'codigo': 'X', 'nombre': 'X', 'tipo': 'atencion'}, format='json')
        self.assertEqual(respuesta.status_code, 403)

    def test_crud_items_y_regla_de_ponderacion(self):
        api = self.como(self.admin)
        otro_periodo = Periodo.objects.create(nombre='Octubre 2026', fecha_inicio=date(2026, 10, 1), fecha_termino=date(2026, 10, 31), estado='abierto')
        creado = api.post('/api/v1/items/', {'nombre': 'Reuniones', 'cargo': self.cargo.pk, 'periodo': otro_periodo.pk, 'ponderacion': '60.00'}, format='json')
        self.assertEqual(creado.status_code, 201, creado.content)
        pk = creado.json()['datos']['id']
        exceso = api.post('/api/v1/items/', {'nombre': 'Otro', 'cargo': self.cargo.pk, 'periodo': otro_periodo.pk, 'ponderacion': '50.00'}, format='json')
        self.assertEqual(exceso.status_code, 400)
        self.assertEqual(api.patch(f'/api/v1/items/{pk}/', {'ponderacion': '40.00'}, format='json').status_code, 200)
        self.assertEqual(api.delete(f'/api/v1/items/{pk}/').status_code, 200)

    def test_ponderacion_oculta_para_perfiles_no_administradores(self):
        self.assertIn('ponderacion', self.como(self.admin).get(f'/api/v1/items/{self.item.pk}/').json())
        self.assertNotIn('ponderacion', self.como(self.coordinador).get(f'/api/v1/items/{self.item.pk}/').json())

    def test_registrar_actividad_es_una_transaccion_con_codigo_y_auditoria(self):
        respuesta = self.como(self.profesional).post('/api/v1/actividades/', self.datos_actividad(), format='json')
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        datos = respuesta.json()['datos']
        self.assertTrue(datos['codigo_verificador'].startswith('EVD-'))
        self.assertEqual(datos['autor'], self.autor.nombre)
        actividad = Actividad.objects.get(pk=datos['id'])
        self.assertEqual(actividad.delegacion, self.centro)
        self.assertTrue(Auditoria.objects.filter(evento='crear', entidad='Actividad', identificador_registro=str(actividad.pk)).exists())

    def test_contacto_del_vecino_oculto_para_el_profesional(self):
        respuesta = self.como(self.profesional).post('/api/v1/actividades/', self.datos_actividad(), format='json')
        self.assertNotIn('contacto_telefono', respuesta.json()['datos'])
        self.assertEqual(Actividad.objects.get().contacto_telefono, '+56 9 1234 5678')
        self.assertIn('contacto_telefono', self.como(self.admin).get(f'/api/v1/actividades/{Actividad.objects.get().pk}/').json())

    def test_telefono_invalido_responde_400_y_no_guarda_nada(self):
        respuesta = self.como(self.profesional).post('/api/v1/actividades/', self.datos_actividad(contacto_telefono='abc'), format='json')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('contacto_telefono', respuesta.json()['errores'])
        self.assertFalse(Actividad.objects.exists())

    def test_fecha_fuera_del_periodo_responde_400(self):
        respuesta = self.como(self.profesional).post('/api/v1/actividades/', self.datos_actividad(fecha='2026-12-01T10:00:00-03:00'), format='json')
        self.assertEqual(respuesta.status_code, 400)

    def test_modificar_y_eliminar_actividad(self):
        actividad = self.nueva_actividad()
        respuesta = self.como(self.profesional).patch(f'/api/v1/actividades/{actividad.pk}/', {'accion': 'Acción corregida'}, format='json')
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        # El Profesional no elimina (operación crítica); el Coordinador sí.
        self.assertEqual(self.como(self.profesional).delete(f'/api/v1/actividades/{actividad.pk}/').status_code, 403)
        self.assertEqual(self.como(self.coordinador).delete(f'/api/v1/actividades/{actividad.pk}/').status_code, 200)

    def test_actividad_aprobada_no_se_modifica(self):
        actividad = self.nueva_actividad(estado='aprobada')
        respuesta = self.como(self.coordinador).patch(f'/api/v1/actividades/{actividad.pk}/', {'accion': 'X'}, format='json')
        self.assertEqual(respuesta.status_code, 400)

    def test_profesional_de_otra_delegacion_no_ve_la_actividad(self):
        actividad = self.nueva_actividad()
        ajeno = crear_funcionario('rural-api', 'funcionario', cargo=self.cargo, delegacion=self.rural)
        self.assertEqual(self.como(ajeno).get(f'/api/v1/actividades/{actividad.pk}/').status_code, 404)


# ===================================================================================== Integrante 2
class Integrante2TuboTests(BaseAPI):

    def setUp(self):
        super().setUp()
        self.territorio = Territorio.objects.create(nombre='Villa Centro', delegacion=self.centro)
        self.vecino = Vecino.objects.create(rut=rut(11111111), nombres='Ana', apellidos='Rojas', telefono='912345678', territorio=self.territorio)

    def test_crud_vecinos_con_rut_validado(self):
        api = self.como(self.admin)
        malo = api.post('/api/v1/vecinos/', {'rut': '11.111.111-0', 'nombres': 'X', 'apellidos': 'Y', 'territorio': self.territorio.pk}, format='json')
        self.assertEqual(malo.status_code, 400)
        creado = api.post('/api/v1/vecinos/', {'rut': rut(12345678), 'nombres': 'Luis', 'apellidos': 'Soto', 'territorio': self.territorio.pk}, format='json')
        self.assertEqual(creado.status_code, 201, creado.content)
        pk = creado.json()['datos']['id']
        self.assertEqual(api.patch(f'/api/v1/vecinos/{pk}/', {'telefono': '+56 9 8765 4321'}, format='json').status_code, 200)
        self.assertEqual(api.delete(f'/api/v1/vecinos/{pk}/').status_code, 200)

    def test_datos_personales_del_vecino_solo_para_el_administrador(self):
        completo = self.como(self.admin).get(f'/api/v1/vecinos/{self.vecino.pk}/').json()
        publico = self.como(self.profesional).get(f'/api/v1/vecinos/{self.vecino.pk}/').json()
        for campo in ('rut', 'telefono', 'email', 'direccion'):
            self.assertIn(campo, completo)
            self.assertNotIn(campo, publico)

    def test_profesional_no_registra_vecinos_de_otra_delegacion(self):
        rural = Territorio.objects.create(nombre='Sector Rural', delegacion=self.rural)
        respuesta = self.como(self.profesional).post('/api/v1/vecinos/', {'rut': rut(13131313), 'nombres': 'A', 'apellidos': 'B', 'territorio': rural.pk}, format='json')
        self.assertEqual(respuesta.status_code, 403)

    def test_crud_organizaciones(self):
        api = self.como(self.admin)
        creado = api.post('/api/v1/organizaciones/', {'nombre': 'JJVV Centro', 'tipo': 'junta_vecinos', 'domicilio': 'Calle 1', 'territorio': 'Centro', 'delegacion': self.centro.pk}, format='json')
        self.assertEqual(creado.status_code, 201, creado.content)
        pk = creado.json()['datos']['id']
        self.assertNotIn('domicilio', self.como(self.profesional).get(f'/api/v1/organizaciones/{pk}/').json())
        self.assertEqual(self.como(self.admin).put(f'/api/v1/organizaciones/{pk}/', {'nombre': 'JJVV Centro Norte', 'territorio': 'Centro', 'delegacion': self.centro.pk}, format='json').status_code, 200)
        self.assertEqual(self.como(self.admin).delete(f'/api/v1/organizaciones/{pk}/').status_code, 200)

    def test_delegado_solo_marca_la_organizacion_como_verificada(self):
        org = Organizacion.objects.create(nombre='Club Adulto Mayor', delegacion=self.centro)
        api = self.como(self.delegado)
        self.assertEqual(api.patch(f'/api/v1/organizaciones/{org.pk}/', {'nombre': 'Otro'}, format='json').status_code, 403)
        self.assertEqual(api.patch(f'/api/v1/organizaciones/{org.pk}/', {'verificada': True}, format='json').status_code, 200)

    def test_crear_tarea_es_una_transaccion_con_folio_historial_y_auditoria(self):
        datos = {'vecino': self.vecino.pk, 'origen': 'externo', 'territorio': 'Villa Centro', 'descripcion': 'Reparar luminaria',
                 'fecha_comprometida': str(timezone.localdate() + timedelta(days=10))}
        respuesta = self.como(self.profesional).post('/api/v1/tareas/', datos, format='json')
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        tarea = Compromiso.objects.get(pk=respuesta.json()['datos']['id'])
        self.assertTrue(tarea.folio.startswith('AGR-'))
        self.assertEqual(tarea.funcionario_responsable, self.autor)
        self.assertEqual(tarea.solicitante, 'Ana Rojas')               # se completa con el vecino
        self.assertEqual(tarea.historial.count(), 1)
        self.assertNotIn('solicitante_rut', respuesta.json()['datos'])
        self.assertTrue(Auditoria.objects.filter(entidad='Compromiso', evento='crear').exists())

    def test_cambio_de_estado_agrega_historial_y_valida_la_transicion(self):
        tarea = self.nuevo_compromiso()
        api = self.como(self.profesional)
        self.assertEqual(api.patch(f'/api/v1/tareas/{tarea.pk}/', {'estado': 'proceso', 'observacion_estado': 'Cuadrilla asignada'}, format='json').status_code, 200)
        self.assertEqual(tarea.historial.get().observacion, 'Cuadrilla asignada')
        self.assertEqual(api.patch(f'/api/v1/tareas/{tarea.pk}/', {'estado': 'ingresado'}, format='json').status_code, 400)

    def test_solo_coordinacion_elimina_tareas(self):
        tarea = self.nuevo_compromiso()
        self.assertEqual(self.como(self.profesional).delete(f'/api/v1/tareas/{tarea.pk}/').status_code, 403)
        self.assertEqual(self.como(self.coordinador).delete(f'/api/v1/tareas/{tarea.pk}/').status_code, 200)

    def test_tarea_vencida_no_se_elimina(self):
        tarea = self.nuevo_compromiso(dias=-5)
        self.assertEqual(self.como(self.coordinador).delete(f'/api/v1/tareas/{tarea.pk}/').status_code, 400)


class ReglasDeTareasComoEnLaWebTests(BaseAPI):
    """La API aplica a las tareas del Tubo las mismas reglas que la web (PR #27), para que la app Android no las salte."""

    def setUp(self):
        super().setUp()
        self.territorio = Territorio.objects.create(nombre='Villa Centro', delegacion=self.centro)
        self.vecino = Vecino.objects.create(rut=rut(11111111), nombres='Ana', apellidos='Rojas', telefono='912345678', territorio=self.territorio)

    def _datos(self, dias=10):
        return {'vecino': self.vecino.pk, 'origen': 'externo', 'territorio': 'Villa Centro', 'descripcion': 'Reparar luminaria',
                'fecha_comprometida': str(timezone.localdate() + timedelta(days=dias))}

    def test_profesional_no_confirma_la_tarea_como_realizada(self):
        tarea = self.nuevo_compromiso(estado='proceso')
        respuesta = self.como(self.profesional).patch(f'/api/v1/tareas/{tarea.pk}/', {'estado': 'realizado'}, format='json')
        self.assertEqual(respuesta.status_code, 403, respuesta.content)
        tarea.refresh_from_db()
        self.assertEqual(tarea.estado, 'proceso')

    def test_delegado_confirma_la_tarea_de_otro_responsable(self):
        tarea = self.nuevo_compromiso(estado='proceso')
        respuesta = self.como(self.delegado).post(f'/api/v1/tareas/{tarea.pk}/confirmar/', {'observacion': 'Revisado en terreno'}, format='json')
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        tarea.refresh_from_db()
        self.assertEqual(tarea.estado, 'realizado')
        self.assertEqual(tarea.historial.get().observacion, 'Revisado en terreno')
        self.assertTrue(Auditoria.objects.filter(entidad='Compromiso', evento='cambio_estado').exists())
        self.assertEqual(self.como(self.delegado).post(f'/api/v1/tareas/{tarea.pk}/confirmar/', {}, format='json').status_code, 400)

    def test_profesional_no_usa_la_accion_confirmar(self):
        tarea = self.nuevo_compromiso(estado='proceso')
        self.assertEqual(self.como(self.profesional).post(f'/api/v1/tareas/{tarea.pk}/confirmar/', {}, format='json').status_code, 403)

    def test_delegado_de_otra_delegacion_no_ve_la_tarea(self):
        tarea = self.nuevo_compromiso(estado='proceso', delegacion=self.rural)
        self.assertEqual(self.como(self.delegado).post(f'/api/v1/tareas/{tarea.pk}/confirmar/', {}, format='json').status_code, 404)

    def test_plazo_anterior_a_hoy_responde_400(self):
        respuesta = self.como(self.profesional).post('/api/v1/tareas/', self._datos(dias=-1), format='json')
        self.assertEqual(respuesta.status_code, 400, respuesta.content)
        self.assertIn('fecha_comprometida', respuesta.content.decode())
        self.assertFalse(Compromiso.objects.exists())

    def test_profesional_no_cambia_el_plazo(self):
        tarea = self.nuevo_compromiso()
        nuevo = str(tarea.fecha_comprometida + timedelta(days=5))
        api = self.como(self.profesional)
        self.assertEqual(api.patch(f'/api/v1/tareas/{tarea.pk}/', {'fecha_comprometida': nuevo}, format='json').status_code, 403)
        self.assertEqual(api.post(f'/api/v1/tareas/{tarea.pk}/plazo/', {'fecha_comprometida': nuevo, 'motivo': 'x'}, format='json').status_code, 403)

    def test_delegado_cambia_el_plazo_solo_con_motivo_y_queda_en_el_historial(self):
        tarea = self.nuevo_compromiso()
        antes = tarea.fecha_comprometida
        nuevo = antes + timedelta(days=5)
        api = self.como(self.delegado)
        sin_motivo = api.post(f'/api/v1/tareas/{tarea.pk}/plazo/', {'fecha_comprometida': str(nuevo)}, format='json')
        self.assertEqual(sin_motivo.status_code, 400, sin_motivo.content)
        self.assertIn('motivo', sin_motivo.content.decode())
        pasado = api.post(f'/api/v1/tareas/{tarea.pk}/plazo/', {'fecha_comprometida': '2020-01-01', 'motivo': 'x'}, format='json')
        self.assertEqual(pasado.status_code, 400, pasado.content)
        con_motivo = api.post(f'/api/v1/tareas/{tarea.pk}/plazo/', {'fecha_comprometida': str(nuevo), 'motivo': 'Falta material'}, format='json')
        self.assertEqual(con_motivo.status_code, 200, con_motivo.content)
        tarea.refresh_from_db()
        self.assertEqual(tarea.fecha_comprometida, nuevo)
        self.assertEqual(tarea.historial.get().observacion, f'Plazo cambiado del {antes:%d-%m-%Y} al {nuevo:%d-%m-%Y}: Falta material')
        self.assertTrue(Auditoria.objects.filter(entidad='Compromiso', evento='cambiar_plazo').exists())

    def test_coordinacion_cambia_el_plazo_sin_motivo(self):
        tarea = self.nuevo_compromiso()
        nuevo = str(tarea.fecha_comprometida + timedelta(days=5))
        self.assertEqual(self.como(self.coordinador).patch(f'/api/v1/tareas/{tarea.pk}/', {'fecha_comprometida': nuevo}, format='json').status_code, 200)

    def test_tarea_nueva_recibe_el_item_del_tubo(self):
        fijar_hoy(self, HOY, todo=True)
        item_tubo = ItemMedible.objects.create(cargo=self.cargo, periodo=self.periodo, nombre='Soluciones de ingresos al tubo', ponderacion=30, tipo_calculo='tubo')
        Meta.objects.create(item=item_tubo, funcionario=self.autor, valor_objetivo=5, unidad='tareas')
        respuesta = self.como(self.profesional).post('/api/v1/tareas/', self._datos(), format='json')
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(Compromiso.objects.get(pk=respuesta.json()['datos']['id']).item, item_tubo)
        self.assertNotIn('aviso', respuesta.json())

    def test_tarea_sin_item_del_tubo_avisa(self):
        respuesta = self.como(self.profesional).post('/api/v1/tareas/', self._datos(), format='json')
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertIsNone(Compromiso.objects.get(pk=respuesta.json()['datos']['id']).item)
        self.assertIn('aviso', respuesta.json())


class SeguridadAppMovilTests(BaseAPI):
    """Reglas de cuenta para un cliente que guarda tokens (la app Android): un token deja de servir si la cuenta cambia."""

    def _get(self, access):
        return APIClient().get('/api/v1/yo/', HTTP_AUTHORIZATION='Bearer ' + access)

    def _renovar(self, refresh):
        return APIClient().post('/api/token/refresh/', {'refresh': refresh}, format='json')

    def test_mi_cuenta_entrega_perfil_y_capacidades(self):
        datos = self.como(self.profesional).get('/api/v1/yo/').json()
        self.assertEqual(datos['usuario'], self.profesional.username)
        self.assertEqual(datos['delegacion']['id'], self.centro.pk)
        self.assertFalse(datos['capacidades']['confirmar_tareas'])
        self.assertFalse(datos['capacidades']['ver_todas_las_delegaciones'])
        self.assertTrue(self.como(self.delegado).get('/api/v1/yo/').json()['capacidades']['confirmar_tareas'])
        self.assertTrue(self.como(self.coordinador).get('/api/v1/yo/').json()['capacidades']['ver_todas_las_delegaciones'])

    def test_mi_cuenta_sin_token_responde_401(self):
        self.assertEqual(APIClient().get('/api/v1/yo/').status_code, 401)

    def test_cambiar_la_contrasena_invalida_los_tokens_emitidos(self):
        tokens = self.token(self.profesional)
        self.assertEqual(self._get(tokens['access']).status_code, 200)
        self.profesional.set_password('OtraClave.2026!')
        self.profesional.save()
        self.assertEqual(self._get(tokens['access']).status_code, 401)
        self.assertEqual(self._renovar(tokens['refresh']).status_code, 401)

    def test_funcionario_desactivado_pierde_el_acceso(self):
        tokens = self.token(self.profesional)
        Funcionario.objects.filter(usuario=self.profesional).update(estado=False)
        respuesta = self._get(tokens['access'])
        self.assertEqual(respuesta.status_code, 401)
        self.assertEqual(respuesta.json()['codigo'], 'funcionario_inactivo')
        self.assertEqual(self._renovar(tokens['refresh']).status_code, 401)

    def test_usuario_desactivado_pierde_el_acceso(self):
        tokens = self.token(self.profesional)
        type(self.profesional).objects.filter(pk=self.profesional.pk).update(is_active=False)
        self.assertEqual(self._get(tokens['access']).status_code, 401)
        self.assertEqual(self._renovar(tokens['refresh']).status_code, 401)

    def test_usuario_eliminado_no_renueva_el_token(self):
        # Un usuario sin funcionario (una cuenta técnica): con funcionario, la base de datos impide borrarlo.
        usuario = type(self.profesional).objects.create_user('suelto-api', password=CLAVE_PRUEBA)
        refresh = str(RefreshToken.for_user(usuario))
        usuario.delete()
        respuesta = self._renovar(refresh)
        self.assertEqual(respuesta.status_code, 401, respuesta.content)

    def test_documentacion_se_puede_ocultar(self):
        import api.urls
        import gestion_laserena.urls

        def recargar():
            importlib.reload(api.urls)
            importlib.reload(gestion_laserena.urls)
            clear_url_caches()
        self.addCleanup(recargar)
        with override_settings(API_DOCS=False):
            recargar()
            self.cliente.force_login(self.admin)
            self.assertEqual(self.cliente.get('/api/docs/').status_code, 404)
            self.assertEqual(self.cliente.get('/api/schema/').status_code, 404)
            self.assertEqual(self.como(self.profesional).get('/api/v1/yo/').status_code, 200)


class AlcanceDelPerfilLocalTests(BaseAPI):
    """Un Profesional no mueve registros a otra delegación ni vincula datos ajenos (las listas de la web, en la API)."""

    def setUp(self):
        super().setUp()
        self.territorio_rural = Territorio.objects.create(nombre='Sector Rural', delegacion=self.rural)
        self.vecino_rural = Vecino.objects.create(rut=rut(22222222), nombres='Beatriz', apellidos='Secreta', territorio=self.territorio_rural)
        self.org_rural = Organizacion.objects.create(nombre='Club Rural', delegacion=self.rural)
        self.otro = crear_funcionario('otro-api', 'funcionario', cargo=self.cargo, delegacion=self.centro).funcionario

    def _datos(self, **cambios):
        datos = {'solicitante': 'Vecina', 'origen': 'externo', 'territorio': 'Centro', 'descripcion': 'Poda',
                 'fecha_comprometida': str(timezone.localdate() + timedelta(days=10))}
        datos.update(cambios)
        return datos

    def test_profesional_no_mueve_su_tarea_a_otra_delegacion(self):
        tarea = self.nuevo_compromiso()
        respuesta = self.como(self.profesional).patch(f'/api/v1/tareas/{tarea.pk}/', {'delegacion': self.rural.pk}, format='json')
        self.assertEqual(respuesta.status_code, 400, respuesta.content)
        tarea.refresh_from_db()
        self.assertEqual(tarea.delegacion, self.centro)

    def test_profesional_no_cambia_el_responsable_de_la_tarea(self):
        tarea = self.nuevo_compromiso()
        respuesta = self.como(self.profesional).patch(f'/api/v1/tareas/{tarea.pk}/', {'funcionario_responsable': self.otro.pk}, format='json')
        self.assertEqual(respuesta.status_code, 400, respuesta.content)
        tarea.refresh_from_db()
        self.assertEqual(tarea.funcionario_responsable, self.autor)

    def test_profesional_reenvia_los_valores_actuales_sin_error(self):
        tarea = self.nuevo_compromiso()
        datos = {'delegacion': self.centro.pk, 'funcionario_responsable': self.autor.pk, 'descripcion': 'Poda corregida'}
        self.assertEqual(self.como(self.profesional).patch(f'/api/v1/tareas/{tarea.pk}/', datos, format='json').status_code, 200)

    def test_profesional_no_vincula_un_vecino_de_otra_delegacion_ni_ve_su_nombre(self):
        api = self.como(self.profesional)
        creada = api.post('/api/v1/tareas/', self._datos(vecino=self.vecino_rural.pk), format='json')
        self.assertEqual(creada.status_code, 400, creada.content)
        self.assertNotIn('Secreta', creada.content.decode())
        tarea = self.nuevo_compromiso()
        editada = api.patch(f'/api/v1/tareas/{tarea.pk}/', {'vecino': self.vecino_rural.pk}, format='json')
        self.assertEqual(editada.status_code, 400, editada.content)
        self.assertNotIn('Secreta', editada.content.decode())
        # El mismo mensaje que un id que no existe: no revela si el vecino existe en otra delegación.
        inexistente = api.patch(f'/api/v1/tareas/{tarea.pk}/', {'vecino': 999999}, format='json')
        self.assertEqual(editada.json()['errores']['vecino'][0].replace(str(self.vecino_rural.pk), 'ID'), inexistente.json()['errores']['vecino'][0].replace('999999', 'ID'))

    def test_profesional_no_vincula_una_organizacion_de_otra_delegacion(self):
        respuesta = self.como(self.profesional).post('/api/v1/tareas/', self._datos(organizacion=self.org_rural.pk), format='json')
        self.assertEqual(respuesta.status_code, 400, respuesta.content)

    def test_profesional_no_mueve_su_actividad_a_otra_delegacion(self):
        actividad = self.nueva_actividad()
        respuesta = self.como(self.profesional).patch(f'/api/v1/actividades/{actividad.pk}/', {'delegacion': self.rural.pk}, format='json')
        self.assertEqual(respuesta.status_code, 400, respuesta.content)
        actividad.refresh_from_db()
        self.assertEqual(actividad.delegacion, self.centro)

    def test_profesional_no_usa_un_item_de_otro_cargo(self):
        otro_cargo = type(self.cargo).objects.create(nombre='Otro cargo')
        otro_cargo_item = ItemMedible.objects.create(cargo=otro_cargo, periodo=self.periodo, nombre='Ítem ajeno', ponderacion=0)
        actividad = self.nueva_actividad()
        respuesta = self.como(self.profesional).patch(f'/api/v1/actividades/{actividad.pk}/', {'item': otro_cargo_item.pk}, format='json')
        self.assertEqual(respuesta.status_code, 400, respuesta.content)

    def test_coordinacion_si_reasigna_la_tarea_a_otra_delegacion(self):
        tarea = self.nuevo_compromiso()
        delegado_rural = crear_funcionario('delegado-rural-api', 'delegado', cargo=self.cargo, delegacion=self.rural).funcionario
        datos = {'delegacion': self.rural.pk, 'funcionario_responsable': delegado_rural.pk}
        respuesta = self.como(self.coordinador).patch(f'/api/v1/tareas/{tarea.pk}/', datos, format='json')
        self.assertEqual(respuesta.status_code, 200, respuesta.content)


class LimiteDeSolicitudesTests(BaseAPI):
    """El límite de /api/token/ (10 por minuto) no se salta inventando la cabecera X-Forwarded-For."""

    def _intento(self, **cabeceras):
        return APIClient().post('/api/token/', {'username': 'nadie', 'password': 'x'}, format='json', **cabeceras)

    def test_x_forwarded_for_inventado_no_salta_el_limite(self):
        for numero in range(10):
            self.assertNotEqual(self._intento(HTTP_X_FORWARDED_FOR=f'10.0.0.{numero}').status_code, 429)
        self.assertEqual(self._intento(HTTP_X_FORWARDED_FOR='10.0.0.250').status_code, 429)

    @override_settings(LOGIN_IP_HEADER='HTTP_X_REAL_IP')
    def test_con_proxy_cuenta_por_la_ip_que_entrega_nginx(self):
        for _ in range(10):
            self._intento(HTTP_X_REAL_IP='203.0.113.9')
        self.assertEqual(self._intento(HTTP_X_REAL_IP='203.0.113.9').status_code, 429)
        self.assertNotEqual(self._intento(HTTP_X_REAL_IP='198.51.100.20').status_code, 429)   # otro cliente sigue entrando

    @override_settings(LOGIN_IP_HEADER='HTTP_X_FORWARDED_FOR')
    def test_con_x_forwarded_for_vale_la_ip_que_agrega_nginx(self):
        for numero in range(10):
            self._intento(HTTP_X_FORWARDED_FOR=f'10.0.0.{numero}, 203.0.113.9')
        self.assertEqual(self._intento(HTTP_X_FORWARDED_FOR='10.9.9.9, 203.0.113.9').status_code, 429)


class FuncionariosPorDelegacionTests(BaseAPI):
    """Un perfil local ve solo a los funcionarios activos de su delegación, como en el filtro del Tubo de la web."""

    def setUp(self):
        super().setUp()
        self.de_rural = crear_funcionario('rural-api', 'funcionario', cargo=self.cargo, delegacion=self.rural).funcionario
        self.inactivo = crear_funcionario('inactivo-api', 'funcionario', cargo=self.cargo, delegacion=self.centro).funcionario
        Funcionario.objects.filter(pk=self.inactivo.pk).update(estado=False)

    def _ids(self, usuario):
        respuesta = self.como(usuario).get('/api/v1/funcionarios/')
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        datos = respuesta.json()
        return {f['id'] for f in (datos['results'] if isinstance(datos, dict) else datos)}

    def test_profesional_ve_solo_su_delegacion(self):
        ids = self._ids(self.profesional)
        self.assertIn(self.autor.pk, ids)
        self.assertIn(self.verificador.pk, ids)                 # su delegado
        self.assertNotIn(self.de_rural.pk, ids)
        self.assertNotIn(self.inactivo.pk, ids)
        self.assertEqual(self.como(self.profesional).get(f'/api/v1/funcionarios/{self.de_rural.pk}/').status_code, 404)

    def test_delegado_ve_solo_su_delegacion(self):
        self.assertNotIn(self.de_rural.pk, self._ids(self.delegado))

    def test_coordinacion_ve_a_todos(self):
        ids = self._ids(self.coordinador)
        self.assertTrue({self.de_rural.pk, self.inactivo.pk, self.autor.pk} <= ids)


# ===================================================================================== Integrante 3
class Integrante3TerritorioTests(BaseAPI):

    def setUp(self):
        super().setUp()
        self.territorio = Territorio.objects.create(nombre='Villa Centro', delegacion=self.centro)

    def test_crud_delegaciones(self):
        api = self.como(self.admin)
        creado = api.post('/api/v1/delegaciones/', {'nombre': 'Avenida del Mar', 'ambito': 'Costero'}, format='json')
        self.assertEqual(creado.status_code, 201, creado.content)
        pk = creado.json()['datos']['id']
        self.assertEqual(api.put(f'/api/v1/delegaciones/{pk}/', {'nombre': 'Avenida del Mar', 'ambito': 'Borde costero'}, format='json').status_code, 200)
        self.assertEqual(api.delete(f'/api/v1/delegaciones/{pk}/').status_code, 200)
        # Con funcionarios, no se borra: queda desactivada.
        self.assertEqual(api.delete(f'/api/v1/delegaciones/{self.centro.pk}/').status_code, 200)
        self.centro.refresh_from_db()
        self.assertFalse(self.centro.estado)

    def test_profesional_no_modifica_delegaciones(self):
        self.assertEqual(self.como(self.profesional).patch(f'/api/v1/delegaciones/{self.centro.pk}/', {'ambito': 'X'}, format='json').status_code, 403)

    def test_crud_territorios_con_nombre_unico_por_delegacion(self):
        api = self.como(self.admin)
        repetido = api.post('/api/v1/territorios/', {'nombre': 'Villa Centro', 'delegacion': self.centro.pk}, format='json')
        self.assertEqual(repetido.status_code, 400)
        creado = api.post('/api/v1/territorios/', {'nombre': 'Villa Norte', 'delegacion': self.centro.pk}, format='json')
        self.assertEqual(creado.status_code, 201, creado.content)
        pk = creado.json()['datos']['id']
        self.assertEqual(api.patch(f'/api/v1/territorios/{pk}/', {'descripcion': 'Sector alto'}, format='json').status_code, 200)
        self.assertEqual(api.delete(f'/api/v1/territorios/{pk}/').status_code, 200)

    def test_no_crea_territorio_en_delegacion_desactivada(self):
        Delegacion.objects.filter(pk=self.rural.pk).update(estado=False)
        respuesta = self.como(self.admin).post('/api/v1/territorios/', {'nombre': 'Sector Alto', 'delegacion': self.rural.pk}, format='json')
        self.assertEqual(respuesta.status_code, 400)
        self.assertFalse(Territorio.objects.filter(nombre='Sector Alto').exists())

    def test_crear_hito_con_responsables_en_una_transaccion(self):
        apoyo = crear_funcionario('apoyo-api', 'funcionario', cargo=self.cargo, delegacion=self.centro).funcionario
        datos = {'nombre': 'Operativo de poda', 'delegacion': self.centro.pk, 'territorio': self.territorio.pk, 'fecha_programada': '2026-09-20',
                 'responsable_principal': self.autor.pk, 'responsables_apoyo': [apoyo.pk]}
        respuesta = self.como(self.admin).post('/api/v1/hitos/', datos, format='json')
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        hito = Hito.objects.get()
        self.assertEqual(set(hito.asignaciones.values_list('rol', flat=True)), {'principal', 'apoyo'})
        self.assertIn('correo', respuesta.json()['datos']['responsables'][0])

    def test_responsable_de_otra_delegacion_revierte_todo(self):
        ajeno = crear_funcionario('rural-hito', 'funcionario', cargo=self.cargo, delegacion=self.rural).funcionario
        datos = {'nombre': 'Hito', 'delegacion': self.centro.pk, 'fecha_programada': '2026-09-20', 'responsable_principal': ajeno.pk}
        respuesta = self.como(self.admin).post('/api/v1/hitos/', datos, format='json')
        self.assertEqual(respuesta.status_code, 400)
        self.assertFalse(Hito.objects.exists())
        self.assertFalse(ResponsableHito.objects.exists())

    def test_delegado_crea_hitos_solo_en_su_delegacion_y_no_ve_correos(self):
        datos = {'nombre': 'Reunión con dirigentes', 'delegacion': self.rural.pk, 'fecha_programada': '2026-09-25', 'responsable_principal': self.autor.pk}
        respuesta = self.como(self.delegado).post('/api/v1/hitos/', datos, format='json')
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(Hito.objects.get().delegacion, self.centro)
        self.assertNotIn('correo', respuesta.json()['datos']['responsables'][0])

    def test_hito_realizado_exige_fecha_y_se_elimina(self):
        hito = Hito.objects.create(nombre='Hito', delegacion=self.centro, fecha_programada=date(2026, 9, 5))
        ResponsableHito.objects.create(hito=hito, funcionario=self.autor, rol='principal')
        api = self.como(self.admin)
        self.assertEqual(api.patch(f'/api/v1/hitos/{hito.pk}/', {'estado': 'realizado'}, format='json').status_code, 400)
        self.assertEqual(api.patch(f'/api/v1/hitos/{hito.pk}/', {'estado': 'realizado', 'fecha_realizacion': '2026-09-05'}, format='json').status_code, 200)
        self.assertEqual(api.delete(f'/api/v1/hitos/{hito.pk}/').status_code, 200)
        self.assertFalse(ResponsableHito.objects.exists())


# ===================================================================================== Integrante 4
class Integrante4PersonasTests(BaseAPI):

    def test_crear_funcionario_con_contrasena_temporal(self):
        rol = Rol.objects.get(nombre_rol='funcionario')
        datos = {'username': 'jperez', 'nombre': 'Juan Pérez', 'email': 'jperez@example.com', 'cargo': self.cargo.pk,
                 'delegacion': self.centro.pk, 'perfil': 'Profesional', 'roles': [rol.pk]}
        respuesta = self.como(self.admin).post('/api/v1/funcionarios/', datos, format='json')
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        creado = respuesta.json()['datos']
        self.assertTrue(creado['debe_cambiar_contrasena'])
        funcionario = Funcionario.objects.get(pk=creado['id'])
        self.assertTrue(funcionario.usuario.check_password(creado['contrasena_temporal']))
        # La contraseña temporal no se vuelve a mostrar ni queda en la auditoría.
        self.assertNotIn('contrasena_temporal', self.como(self.admin).get(f'/api/v1/funcionarios/{funcionario.pk}/').json())
        self.assertFalse(Auditoria.objects.filter(valor_nuevo__contains=creado['contrasena_temporal']).exists())

    def test_modificar_y_eliminar_funcionario(self):
        rol = Rol.objects.get(nombre_rol='funcionario')
        nuevo = crear_funcionario('temporal-api', 'funcionario', cargo=self.cargo, delegacion=self.centro).funcionario
        api = self.como(self.admin)
        self.assertEqual(api.patch(f'/api/v1/funcionarios/{nuevo.pk}/', {'nombre': 'Nombre corregido', 'roles': [rol.pk]}, format='json').status_code, 200)
        self.assertEqual(api.delete(f'/api/v1/funcionarios/{nuevo.pk}/').status_code, 200)
        self.assertFalse(Funcionario.objects.filter(pk=nuevo.pk).exists())

    def test_funcionario_con_registros_se_desactiva(self):
        self.nueva_actividad()
        respuesta = self.como(self.admin).delete(f'/api/v1/funcionarios/{self.autor.pk}/')
        self.assertEqual(respuesta.status_code, 200)
        self.autor.refresh_from_db()
        self.assertFalse(self.autor.estado)

    def test_datos_de_la_cuenta_ocultos_para_otros_perfiles(self):
        publico = self.como(self.profesional).get(f'/api/v1/funcionarios/{self.verificador.pk}/').json()
        for campo in ('username', 'email', 'perfil', 'roles'):
            self.assertNotIn(campo, publico)
        self.assertEqual(self.como(self.profesional).post('/api/v1/funcionarios/', {}, format='json').status_code, 403)

    def test_crud_periodos(self):
        api = self.como(self.admin)
        creado = api.post('/api/v1/periodos/', {'nombre': 'Enero 2027', 'fecha_inicio': '2027-01-01', 'fecha_termino': '2027-01-31'}, format='json')
        self.assertEqual(creado.status_code, 201, creado.content)
        pk = creado.json()['datos']['id']
        malo = api.patch(f'/api/v1/periodos/{pk}/', {'fecha_termino': '2026-12-01'}, format='json')
        self.assertEqual(malo.status_code, 400)
        self.assertEqual(api.patch(f'/api/v1/periodos/{pk}/', {'estado': 'abierto'}, format='json').status_code, 200)
        self.assertEqual(api.delete(f'/api/v1/periodos/{pk}/').status_code, 200)

    def test_periodo_cerrado_no_se_modifica(self):
        Periodo.objects.filter(pk=self.periodo.pk).update(estado='cerrado')
        respuesta = self.como(self.admin).patch(f'/api/v1/periodos/{self.periodo.pk}/', {'nombre': 'Otro'}, format='json')
        self.assertEqual(respuesta.status_code, 400)

    def test_registrar_ausencia_es_una_transaccion_con_auditoria(self):
        datos = {'funcionario': self.autor.pk, 'periodo': self.periodo.pk, 'tipo': 'licencia', 'desde': '2026-09-14', 'hasta': '2026-09-18'}
        respuesta = self.como(self.delegado).post('/api/v1/ausencias/', datos, format='json')
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        ausencia = Ausencia.objects.get()
        self.assertEqual(ausencia.registrada_por, self.verificador)
        self.assertNotIn('tipo', respuesta.json()['datos'])                 # licencia: dato sensible
        self.assertEqual(self.como(self.admin).get(f'/api/v1/ausencias/{ausencia.pk}/').json()['tipo'], 'licencia')
        self.assertTrue(Auditoria.objects.filter(entidad='Ausencia', evento='crear').exists())

    def test_ausencia_superpuesta_o_con_fechas_invertidas_responde_400(self):
        Ausencia.objects.create(funcionario=self.autor, periodo=self.periodo, tipo='vacaciones', desde=date(2026, 9, 14), hasta=date(2026, 9, 18), registrada_por=self.verificador)
        api = self.como(self.admin)
        base = {'funcionario': self.autor.pk, 'periodo': self.periodo.pk, 'tipo': 'administrativo'}
        self.assertEqual(api.post('/api/v1/ausencias/', {**base, 'desde': '2026-09-16', 'hasta': '2026-09-17'}, format='json').status_code, 400)
        self.assertEqual(api.post('/api/v1/ausencias/', {**base, 'desde': '2026-09-25', 'hasta': '2026-09-20'}, format='json').status_code, 400)
        self.assertEqual(Ausencia.objects.count(), 1)

    def test_delegado_no_registra_ausencias_de_otra_delegacion(self):
        ajeno = crear_funcionario('rural-aus', 'funcionario', cargo=self.cargo, delegacion=self.rural).funcionario
        datos = {'funcionario': ajeno.pk, 'periodo': self.periodo.pk, 'tipo': 'vacaciones', 'desde': '2026-09-14', 'hasta': '2026-09-15'}
        self.assertEqual(self.como(self.delegado).post('/api/v1/ausencias/', datos, format='json').status_code, 403)

    def test_profesional_ve_solo_sus_ausencias(self):
        otro = crear_funcionario('otro-aus', 'funcionario', cargo=self.cargo, delegacion=self.centro).funcionario
        Ausencia.objects.create(funcionario=otro, periodo=self.periodo, tipo='vacaciones', desde=date(2026, 9, 1), hasta=date(2026, 9, 2), registrada_por=self.verificador)
        propia = Ausencia.objects.create(funcionario=self.autor, periodo=self.periodo, tipo='vacaciones', desde=date(2026, 9, 3), hasta=date(2026, 9, 4), registrada_por=self.verificador)
        ids = [a['id'] for a in self.como(self.profesional).get('/api/v1/ausencias/').json()['results']]
        self.assertEqual(ids, [propia.pk])

    def test_modificar_y_eliminar_ausencia(self):
        ausencia = Ausencia.objects.create(funcionario=self.autor, periodo=self.periodo, tipo='vacaciones', desde=date(2026, 9, 14), hasta=date(2026, 9, 15), registrada_por=self.verificador)
        api = self.como(self.admin)
        self.assertEqual(api.patch(f'/api/v1/ausencias/{ausencia.pk}/', {'hasta': '2026-09-16'}, format='json').status_code, 200)
        self.assertEqual(api.delete(f'/api/v1/ausencias/{ausencia.pk}/').status_code, 200)
        self.assertFalse(Ausencia.objects.exists())
