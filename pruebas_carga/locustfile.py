"""Prueba de carga del SGR con Locust (PARTE B3). Instrucciones en pruebas_carga/README.md.

Tres tipos de usuario virtual recorren sus páginas, solo con lecturas (GET): no crean ni modifican datos.
- Profesional: su panel (metas, gráficos y alertas), Mi ficha, sus actividades y el formulario de actividad nueva.
- Delegado: su panel, el semáforo de su equipo, la lista de actividades y el Tubo.
- Coordinador: el dashboard, el semáforo global y el tablero analítico.

Las credenciales se leen SOLO de variables de entorno; nunca se escriben en este archivo ni en la documentación:
  SGR_CARGA_USUARIO_PROFESIONAL / SGR_CARGA_CLAVE_PROFESIONAL
  SGR_CARGA_USUARIO_DELEGADO    / SGR_CARGA_CLAVE_DELEGADO
  SGR_CARGA_USUARIO_COORDINADOR / SGR_CARGA_CLAVE_COORDINADOR
Un perfil sin sus dos variables no participa (se avisa al iniciar).

Seguridad: por defecto solo se permite un servidor local (localhost o 127.0.0.1). Otro host exige
SGR_CARGA_PERMITIR_REMOTO=1 y como máximo 10 usuarios; nunca se usa contra el servidor de la evaluación (EC2).
"""
import os
import re
from urllib.parse import urlparse

from locust import HttpUser, between, events, task
from locust.exception import StopUser

HOSTS_LOCALES = {'localhost', '127.0.0.1', '::1'}
MAXIMO_REMOTO = 10


def credenciales(perfil):
    usuario = os.environ.get(f'SGR_CARGA_USUARIO_{perfil}', '').strip()
    clave = os.environ.get(f'SGR_CARGA_CLAVE_{perfil}', '')
    return (usuario, clave) if usuario and clave else None


@events.test_start.add_listener
def revisar_destino(environment, **_):
    """Detiene la prueba antes de empezar si el destino no es local y no se autorizó, o si supera 10 usuarios."""
    host = urlparse(environment.host or '').hostname or ''
    usuarios = getattr(environment.parsed_options, 'num_users', None) or 0
    if host not in HOSTS_LOCALES:
        motivo = None
        if os.environ.get('SGR_CARGA_PERMITIR_REMOTO') != '1':
            motivo = f'El destino «{host}» no es local. Para otro servidor de pruebas define SGR_CARGA_PERMITIR_REMOTO=1.'
        elif usuarios > MAXIMO_REMOTO:
            motivo = f'Contra un servidor remoto se permiten como máximo {MAXIMO_REMOTO} usuarios (pediste {usuarios}).'
        if motivo:
            print(f'Prueba detenida: {motivo}')
            environment.process_exit_code = 2
            if environment.runner is not None:
                environment.runner.quit()
            return
    for perfil in ('PROFESIONAL', 'DELEGADO', 'COORDINADOR'):
        if credenciales(perfil) is None:
            print(f'Aviso: faltan SGR_CARGA_USUARIO_{perfil} o SGR_CARGA_CLAVE_{perfil}; ese perfil no participa.')


class UsuarioSGR(HttpUser):
    abstract = True
    perfil = ''
    wait_time = between(1, 3)  # segundos de «lectura» entre una página y la siguiente

    def on_start(self):
        datos = credenciales(self.perfil)
        if datos is None:
            raise StopUser()
        respuesta = self.client.get('/login/', name='login (formulario)')
        token = self.client.cookies.get('csrftoken') or _token_del_formulario(respuesta.text)
        with self.client.post('/login/', data={'username': datos[0], 'password': datos[1], 'csrfmiddlewaretoken': token},
                              headers={'Referer': f'{self.host}/login/'}, name='login (enviar)', catch_response=True) as envio:
            # Un ingreso correcto redirige fuera de /login/; si se queda ahí, las credenciales no sirvieron.
            if urlparse(envio.url).path.startswith('/login'):
                envio.failure(f'No se pudo ingresar con la cuenta del perfil {self.perfil}.')
                raise StopUser()

    def pagina(self, ruta, nombre):
        with self.client.get(ruta, name=nombre, catch_response=True) as respuesta:
            if respuesta.status_code != 200:
                respuesta.failure(f'{nombre}: código {respuesta.status_code}')
            elif urlparse(respuesta.url).path.startswith('/login'):
                respuesta.failure(f'{nombre}: la sesión se perdió y volvió al ingreso')


def _token_del_formulario(html):
    encontrado = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html or '')
    return encontrado.group(1) if encontrado else ''


class Profesional(UsuarioSGR):
    perfil = 'PROFESIONAL'
    weight = 6  # la mayoría de quienes usan el sistema

    @task(4)
    def panel(self):
        self.pagina('/gestion/panel/', 'Profesional: panel')

    @task(2)
    def mi_ficha(self):
        self.pagina('/gestion/mi-ficha/', 'Profesional: Mi ficha')

    @task(2)
    def actividades(self):
        self.pagina('/actividades/', 'Profesional: actividades')

    @task(1)
    def actividad_nueva(self):
        self.pagina('/actividad/nueva/', 'Profesional: formulario de actividad')


class Delegado(UsuarioSGR):
    perfil = 'DELEGADO'
    weight = 3

    @task(3)
    def panel(self):
        self.pagina('/gestion/panel/', 'Delegado: panel')

    @task(2)
    def semaforo(self):
        self.pagina('/gestion/semaforo/', 'Delegado: semáforo')

    @task(2)
    def actividades(self):
        self.pagina('/actividades/', 'Delegado: actividades')

    @task(1)
    def tubo(self):
        self.pagina('/agenda/', 'Delegado: Tubo')


class Coordinador(UsuarioSGR):
    perfil = 'COORDINADOR'
    weight = 1

    @task(2)
    def dashboard(self):
        self.pagina('/gestion/', 'Coordinador: dashboard')

    @task(2)
    def semaforo(self):
        self.pagina('/gestion/semaforo/', 'Coordinador: semáforo')

    @task(1)
    def tablero(self):
        self.pagina('/gestion/tablero/', 'Coordinador: tablero')
