"""Page Objects de las pruebas de extremo a extremo con Selenium (PARTE C). No se descubre como prueba (no empieza con
«test»): test_selenium.py los usa. Cada clase representa una página y oculta sus selectores; si cambia una plantilla,
se corrige aquí y no en cada caso.

Todas las esperas son explícitas (WebDriverWait), nunca time.sleep.
"""
import os
import shutil
import tempfile

try:  # selenium está en requirements-dev.txt: en el servidor y en GitHub Actions puede no estar instalado
    from selenium.common.exceptions import WebDriverException
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as condicion
    from selenium.webdriver.support.ui import Select, WebDriverWait
except ImportError:  # sin selenium, abrir_navegador avisa y la suite se salta
    WebDriverException = By = condicion = Select = WebDriverWait = None

ESPERA = 15  # segundos máximos de cada espera explícita
NAVEGADORES = ('chrome', 'firefox')


class NavegadorNoDisponible(Exception):
    """No hay navegador o driver para la suite: las pruebas se saltan con este mensaje."""


def abrir_navegador(nombre=None):
    """Chrome sin interfaz (--headless=new) por defecto; Firefox con SGR_NAVEGADOR=firefox. Selenium Manager (Selenium 4)
    busca o descarga el driver. Con movimiento reducido, para que las animaciones de aparición no oculten elementos."""
    if WebDriverException is None:
        raise NavegadorNoDisponible('el paquete selenium no está instalado (pip install -r requirements-dev.txt)')
    nombre = (nombre or os.environ.get('SGR_NAVEGADOR') or 'chrome').strip().lower()
    if nombre not in NAVEGADORES:
        raise NavegadorNoDisponible(f'SGR_NAVEGADOR={nombre!r} no es válido: usa «chrome» o «firefox»')
    from selenium import webdriver
    perfil = tempfile.mkdtemp(prefix='sgr-selenium-')
    try:
        if nombre == 'chrome':
            opciones = webdriver.ChromeOptions()
            for argumento in ('--headless=new', '--window-size=1366,900', '--force-prefers-reduced-motion', '--disable-gpu',
                              '--no-sandbox', f'--user-data-dir={perfil}', '--lang=es-CL'):
                opciones.add_argument(argumento)
            navegador = webdriver.Chrome(options=opciones)
        else:
            opciones = webdriver.FirefoxOptions()
            opciones.add_argument('-headless')
            opciones.add_argument('--width=1366')
            opciones.add_argument('--height=900')
            opciones.set_preference('ui.prefersReducedMotion', 1)
            opciones.set_preference('intl.accept_languages', 'es-CL')
            navegador = webdriver.Firefox(options=opciones)
    except WebDriverException as error:
        shutil.rmtree(perfil, ignore_errors=True)
        primera_linea = (error.msg or str(error)).strip().splitlines()[0] if (error.msg or str(error)).strip() else type(error).__name__
        raise NavegadorNoDisponible(f'No se pudo abrir {nombre}: {primera_linea}') from error
    navegador.sgr_nombre = nombre
    navegador.sgr_perfil = perfil
    return navegador


def cerrar_navegador(navegador):
    try:
        navegador.quit()
    finally:
        shutil.rmtree(getattr(navegador, 'sgr_perfil', ''), ignore_errors=True)


class Pagina:
    """Base: navegar dentro del servidor de pruebas, esperar elementos y leer los mensajes de la página."""

    ruta = '/'

    def __init__(self, navegador, servidor):
        self.navegador = navegador
        self.servidor = servidor  # live_server_url: las pruebas nunca navegan fuera del servidor de pruebas

    def abrir(self, ruta=None):
        self.navegador.get(self.servidor + (ruta or self.ruta))
        self.esperar_carga()
        return self

    def esperar(self, condicion_, segundos=ESPERA):
        return WebDriverWait(self.navegador, segundos).until(condicion_)

    def esperar_carga(self):
        self.esperar(lambda navegador: navegador.execute_script('return document.readyState') == 'complete')

    def elemento(self, selector):
        return self.esperar(condicion.presence_of_element_located((By.CSS_SELECTOR, selector)))

    def elementos(self, selector):
        return self.navegador.find_elements(By.CSS_SELECTOR, selector)

    def texto(self, selector):
        """Texto completo del elemento (textContent): no depende de animaciones ni de lo que quepa en pantalla."""
        return ' '.join(self.elemento(selector).get_attribute('textContent').split())

    def mensajes(self):
        """Textos de los mensajes de Django (las alertas bajo el menú)."""
        return [' '.join(alerta.get_attribute('textContent').split()) for alerta in self.elementos('main .alert, .alert[role="alert"]')]

    def ruta_actual(self):
        return self.navegador.current_url.replace(self.servidor, '', 1)

    def enviar(self, boton):
        """Pulsa un botón de envío y espera a que la página siguiente termine de cargar."""
        anterior = self.navegador.find_element(By.TAG_NAME, 'html')
        boton.click()
        self.esperar(condicion.staleness_of(anterior))
        self.esperar_carga()

    def elegir(self, nombre, valor):
        Select(self.elemento(f'select[name="{nombre}"]')).select_by_value(str(valor))

    def escribir(self, nombre, valor):
        campo = self.elemento(f'[name="{nombre}"]')
        campo.clear()
        campo.send_keys(valor)

    def captura(self, carpeta, nombre):
        os.makedirs(carpeta, exist_ok=True)
        self.navegador.save_screenshot(os.path.join(carpeta, f'{nombre}.png'))

    def hay_enlace_a(self, ruta):
        return bool(self.navegador.find_elements(By.CSS_SELECTOR, f'a[href="{ruta}"]'))


class PaginaIngreso(Pagina):
    ruta = '/login/'

    def ingresar(self, usuario, clave):
        self.abrir()
        self.escribir('username', usuario)
        self.escribir('password', clave)
        self.enviar(self.elemento('button.btn-ingresar'))
        return self

    def error(self):
        return self.texto('[data-resumen-errores]')

    def salir(self):
        """Cierra la sesión borrando las cookies (el botón «Salir» está dentro de un menú desplegable)."""
        self.navegador.delete_all_cookies()


class PaginaPanel(Pagina):
    ruta = '/gestion/panel/'

    def porcentaje_delegacion(self):
        """Valor final del anillo de cumplimiento (data-contar), sin esperar la animación del contador."""
        return float(self.elemento('.panel-hero-avance [data-contar]').get_attribute('data-contar'))

    def mis_metas(self):
        return self.texto('#mis-metas')

    def dias_restantes(self):
        return self.texto('#dias-restantes')

    def tiene_torta(self):
        return bool(self.elementos('svg.viz-torta'))

    def mensajes_del_delegado(self):
        return [' '.join(seccion.get_attribute('textContent').split()) for seccion in self.elementos('section.mensaje-delegado')]

    def marcar_primer_mensaje_leido(self):
        self.enviar(self.elemento('section.mensaje-delegado form button[type="submit"]'))


class PaginaActividadNueva(Pagina):
    ruta = '/actividad/nueva/'

    def completar(self, *, delegacion, item, catalogo, solicitud, accion, contacto, telefono, ingresar_al_tubo=False):
        self.elegir('delegacion', delegacion)
        self.elegir('item', item)
        self.elegir('catalogo', catalogo)
        self.escribir('solicitud_problema', solicitud)
        self.escribir('accion', accion)
        self.escribir('contacto_nombre', contacto)
        self.escribir('contacto_telefono', telefono)
        casilla = self.elementos('input[name="ingresar_al_tubo"]')
        if ingresar_al_tubo:
            self.navegador.execute_script('arguments[0].scrollIntoView({block: "center"});', casilla[0])
            if not casilla[0].is_selected():
                casilla[0].click()
        return self

    def tiene_casilla_tubo(self):
        return bool(self.elementos('input[name="ingresar_al_tubo"]'))

    def aviso_tope(self):
        return self.texto('#aviso-tope-diario')

    def guardar(self):
        boton = self.elemento('form button.btn-sgr[type="submit"]')
        self.navegador.execute_script('arguments[0].scrollIntoView({block: "center"});', boton)
        self.enviar(boton)

    def errores(self):
        return ' '.join(' '.join(error.get_attribute('textContent').split()) for error in self.elementos('.invalid-feedback, [data-resumen-errores]'))


class PaginaEvidencia(Pagina):
    def subir(self, archivo):
        self.elemento('input[type="file"][name="archivo_vinculo"]').send_keys(archivo)
        boton = self.elemento('form[enctype="multipart/form-data"] button[type="submit"]')
        self.navegador.execute_script('arguments[0].scrollIntoView({block: "center"});', boton)
        self.enviar(boton)


class PaginaRevision(Pagina):
    """Detalle de una actividad, con la decisión de quien revisa."""

    def abrir_actividad(self, codigo):
        return self.abrir(f'/actividad/{codigo}/')

    def aprobar(self):
        boton = self.elemento('button[formaction$="/aprobar/"]')
        self.navegador.execute_script('arguments[0].scrollIntoView({block: "center"});', boton)
        self.enviar(boton)

    def aporte(self):
        return self.texto('#aporte-actividad')


class PaginaTubo(Pagina):
    """Ficha de una tarea del Tubo de trabajo."""

    def abrir_tarea(self, pk):
        return self.abrir(f'/agenda/{pk}/')

    def confirmar_realizada(self, observacion=''):
        if observacion:
            self.escribir('observacion', observacion)
        boton = self.elemento('button[formaction$="/estado/realizado/"]')
        self.navegador.execute_script('arguments[0].scrollIntoView({block: "center"});', boton)
        self.enviar(boton)

    def estado(self):
        return self.texto('main')


class PaginaSemaforo(Pagina):
    ruta = '/gestion/semaforo/'

    def enviar_mensaje_a(self, funcionario_pk, texto):
        enlace = self.elemento(f'a[href="/gestion/mensajes/nuevo/{funcionario_pk}/"]')
        self.navegador.execute_script('arguments[0].scrollIntoView({block: "center"});', enlace)
        self.enviar(enlace)
        self.escribir('texto', texto)
        self.enviar(self.elemento('main form button.btn-sgr[type="submit"]'))
