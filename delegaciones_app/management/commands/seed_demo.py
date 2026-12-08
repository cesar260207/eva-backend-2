import calendar
import json
import os
import secrets
from datetime import date, datetime, timedelta
from io import StringIO
from pathlib import Path

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from delegaciones_app.models import (
    Actividad, Ajuste, Ausencia, Cargo, CasoSocial, Catalogo, Compromiso, Delegacion, Evidencia, Funcionario, FuncionarioRol, Hito,
    Indicador, ItemMedible, MedicionDelegacion, MembresiaOrganizacion, Meta, Organizacion, ParametroVersionado, Periodo, ResponsableHito, Rol,
    SubtipoAtencion, Territorio, UsuarioMaestro, Validacion, Vecino,
)
from delegaciones_app.rut import digito_verificador
from delegaciones_app.management.commands.importar_organizaciones import Command as ImportarOrganizaciones
from delegaciones_app.permisos import PERFIL_ADMINISTRADOR, PERFILES, ROLES_DEL_SISTEMA, asignar_perfil

PERIODO = 'Trimestre julio-septiembre 2026'
ITEM = 'Seguridad y prevencion'
# Trimestre que incluye la fecha actual, como el del servidor: un ítem del cargo de funcionario.centro con una
# meta pequeña (2), para que aprobar una actividad en la demostración cambie el semáforo de rojo a ámbar.
ITEM_TRIMESTRE = 'Atención de casos sociales'
# Ítem tipo «tubo» de delegado.demo en el trimestre actual (como «Gestor de seguridad» en la matriz: 15 %).
ITEM_TUBO = 'Soluciones de ingresos al tubo'
PONDERACION_TUBO = 15
MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
MATRIZ = Path(__file__).resolve().parents[3] / 'data' / 'matriz_cargos.json'

# Organizaciones ficticias (sin datos reales): una por delegación y una sin territorio, para verificar a mano.
ORGANIZACIONES = [
    ('Junta de Vecinos Ejemplo Centro', 'Centro'),
    ('Club Adulto Mayor Ejemplo Rural', 'Rural'),
    ('Club Deportivo Ejemplo La Antena', 'La Antena'),
    ('Conjunto Folclórico Ejemplo La Pampa', 'La Pampa'),
    ('Comité de Seguridad Ejemplo Avenida del Mar', 'Avenida del Mar'),
    ('Comité de Vivienda Ejemplo Las Compañías', 'Las Compañías'),
    ('Agrupación Ejemplo sin territorio', None),
]

DELEGACIONES = {
    'Centro': ('Centro historico, administrativo, comercial y patrimonial', 'Atencion territorial y gestion del espacio publico.'),
    'Rural': ('Localidades y comunidades rurales dispersas', 'Acercamiento de servicios, emergencias y coordinacion intersectorial.'),
    'La Antena': ('Sector urbano oriental y barrios asociados', 'Participacion vecinal y apoyo social comunitario.'),
    'La Pampa': ('Sector urbano sur y areas residenciales', 'Asistencia social, subsidios y servicios comunitarios.'),
    'Avenida del Mar': ('Borde costero, turismo, residencial y servicios', 'Coordinacion estacional, seguridad y prevencion.'),
    'Las Compañías': ('Sector urbano norte de alta densidad', 'Gestión comunitaria y operativos sociales.'),
}

# (código, tipo, nombre): el catálogo se busca por tipo y nombre, así convive con lo que dejó la migración de datos.
CATALOGO = [
    ('ACT-TERR', 'actividad', 'Gestión territorial'),
    ('SRV-SOL', 'servicio', 'Solicitud ciudadana'),
    ('AT-OPER', 'atencion', 'Operativo en terreno'),
    ('AT-SOL', 'atencion', 'Solicitud ciudadana'),
    ('ITEM-SEG', 'item', ITEM),
]

def pdf_demo(texto):
    """PDF mínimo de una página con una línea de texto, para el archivo ficticio de la evidencia de demostración."""
    salto = b'\n'
    contenido = f'BT /F1 14 Tf 60 760 Td ({texto}) Tj ET'.encode('latin-1')
    objetos = [
        b'<< /Type /Catalog /Pages 2 0 R >>',
        b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
        salto.join([b'<< /Length ' + str(len(contenido)).encode() + b' >>', b'stream', contenido, b'endstream']),
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    ]
    salida, posiciones = bytearray(b'%PDF-1.4' + salto), []
    for numero, objeto in enumerate(objetos, start=1):
        posiciones.append(len(salida))
        salida += salto.join([f'{numero} 0 obj'.encode(), objeto, b'endobj', b''])
    inicio_xref = len(salida)
    lineas = ['xref', f'0 {len(objetos) + 1}', '0000000000 65535 f ']
    lineas += [f'{posicion:010d} 00000 n ' for posicion in posiciones]
    lineas += ['trailer', f'<< /Size {len(objetos) + 1} /Root 1 0 R >>', 'startxref', str(inicio_xref), '%%EOF', '']
    salida += salto.join(linea.encode() for linea in lineas)
    return bytes(salida)


ESTADOS_COMPROMISO = {'Pendiente': 'pendiente', 'En proceso': 'proceso', 'Realizado': 'realizado'}
ESTADOS_MEDICION = {'Verde': 'verde', 'Amarillo': 'amarillo', 'Rojo': 'rojo'}


class Command(BaseCommand):
    help = 'Carga delegaciones, funcionarios, metas y registros ficticios para la demostracion SGR (se puede repetir sin duplicar).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--password',
            help='Clave para las cuentas demo nuevas. Si se omite, se usa la variable DEMO_PASSWORD o se genera una aleatoria.',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        clave = options.get('password') or os.environ.get('DEMO_PASSWORD')
        clave_generada = not clave
        if clave_generada:
            clave = secrets.token_urlsafe(12)
        self.clave = clave

        self.roles = {nombre: Rol.objects.get_or_create(nombre_rol=nombre)[0] for nombre in ROLES_DEL_SISTEMA}
        # Los cargos se crean solo si hace falta crear al funcionario, así no quedan sueltos en una base ya migrada.
        cargos = {
            'administrador': 'Administración SGR', 'coordinador': 'Coordinación SGR',
            'delegado': 'Delegado territorial', 'funcionario': 'Profesional SGR',
        }
        delegaciones = {
            nombre: Delegacion.objects.update_or_create(nombre=nombre, defaults={'ambito': ambito, 'enfasis': enfasis, 'estado': True})[0]
            for nombre, (ambito, enfasis) in DELEGACIONES.items()
        }
        self._renombrar_delegado_demo()

        administrador = self._funcionario('admin.demo', 'Administrador', 'administrador', cargos['administrador'])
        self._funcionario('coordinador.demo', 'Coordinador SGR', 'coordinador', cargos['coordinador'])
        centro = self._funcionario('funcionario.centro', 'Profesional Centro', 'funcionario', cargos['funcionario'], delegaciones['Centro'])
        delegado_centro = self._funcionario('delegado.demo', 'Delegado Centro', 'delegado', cargos['delegado'], delegaciones['Centro'])
        self._configurar_administrador(administrador)

        # Un delegado por delegación; las que no tienen funcionario reciben uno con cuenta inactiva,
        # igual que la migración de datos, para que su meta tenga a quién asignarse.
        delegados = {'Centro': centro}
        for nombre, delegacion in delegaciones.items():
            if nombre != 'Centro':
                delegados[nombre] = self._funcionario(
                    f'delegado.{slugify(nombre)}', f'Delegado {nombre}', 'delegado', cargos['delegado'], delegacion, activo=False,
                )

        periodo = self._periodo()
        catalogo = self._catalogo()
        metas = self._metas(periodo, delegados)
        compromisos = self._compromisos(delegaciones, delegados)
        self._actividad_demo(delegaciones['Centro'], centro, delegado_centro, metas['Centro'].item, catalogo[('atencion', 'Solicitud ciudadana')])
        mediciones = self._mediciones(delegaciones)
        trimestre = self._trimestre_actual(centro, delegado_centro)
        self._organizaciones(delegaciones)
        if trimestre:
            self._ejemplos_de_octubre(trimestre, centro, delegado_centro, administrador)
        self._datos_evaluacion3(delegaciones, catalogo, centro, delegado_centro)
        indicadores = sum(self._indicadores(p) for p in (periodo, trimestre) if p)
        # PARTE 0.2 c: las tareas cargadas sin ítem reciben el ítem «tubo» de su período, si lo hay (idempotente).
        call_command('asignar_item_tubo', stdout=self.stdout)

        if clave_generada:
            self.stdout.write(self.style.WARNING(f'Clave generada para las cuentas demo NUEVAS (se muestra una sola vez): {clave}'))
        self.stdout.write(f'{len(delegaciones)} delegaciones, {len(metas)} metas, {compromisos} compromisos, {mediciones} mediciones historicas, {indicadores} indicadores nuevos.')
        self.stdout.write(self.style.SUCCESS('Datos demo cargados. Cuentas demo: admin.demo (Administrador), coordinador.demo (Coordinador), delegado.demo (Delegado) y funcionario.centro (Profesional)'))

    def _renombrar_delegado_demo(self):
        antiguo = User.objects.filter(username='delegado.centro').first()
        if antiguo and not User.objects.filter(username='delegado.demo').exists():
            antiguo.username = 'delegado.demo'
            antiguo.save(update_fields=['username'])

    def _funcionario(self, username, nombre, rol, cargo_nombre, delegacion=None, activo=True):
        usuario, creado = User.objects.get_or_create(username=username, defaults={'first_name': nombre, 'is_active': activo})
        if creado:
            if activo:
                usuario.set_password(self.clave)
            else:
                usuario.set_unusable_password()
            usuario.save()
        funcionario = Funcionario.objects.filter(usuario=usuario).first()
        if funcionario is None:
            funcionario = Funcionario.objects.create(
                usuario=usuario, identificador_institucional=username, nombre=nombre, delegacion=delegacion, estado=activo,
                cargo=Cargo.objects.get_or_create(nombre=cargo_nombre)[0],
            )
        FuncionarioRol.objects.get_or_create(funcionario=funcionario, rol=self.roles[rol])
        # El perfil (grupo) se deduce del rol solo si la cuenta aún no tiene uno: no pisa uno asignado a mano.
        if not usuario.groups.filter(name__in=PERFILES).exists():
            asignar_perfil(usuario)
        return funcionario

    def _configurar_administrador(self, funcionario):
        usuario = funcionario.usuario
        usuario.is_staff = usuario.is_superuser = True
        usuario.save(update_fields=['is_staff', 'is_superuser'])
        asignar_perfil(usuario, PERFIL_ADMINISTRADOR)
        UsuarioMaestro.objects.get_or_create(
            usuario=usuario,
            defaults={'identificador_maestro': usuario.username, 'nombre': funcionario.nombre, 'nivel_dominio': 'total'},
        )

    def _periodo(self, nombre=PERIODO, inicio=date(2026, 7, 1), termino=date(2026, 9, 30)):
        periodo = Periodo.objects.get_or_create(
            nombre=nombre,
            defaults={'fecha_inicio': inicio, 'fecha_termino': termino, 'estado': 'abierto', 'umbral_minimo': 80, 'version_parametros': 1},
        )[0]
        ParametroVersionado.objects.get_or_create(
            periodo=periodo, clave='maximo_cumplimiento',
            defaults={'valor': '120', 'descripcion': 'Tope del cumplimiento de cada meta.'},
        )
        ParametroVersionado.objects.get_or_create(periodo=periodo, clave='max_ingresos_diarios', defaults={'valor': '7', 'descripcion': 'Máximo de actividades ingresadas por autor y fecha.'})
        ParametroVersionado.objects.get_or_create(periodo=periodo, clave='valor_felicitacion', defaults={'valor': '10', 'descripcion': 'Porcentaje por felicitación aplicada.'})
        ParametroVersionado.objects.get_or_create(periodo=periodo, clave='max_felicitaciones', defaults={'valor': '3', 'descripcion': 'Máximo de felicitaciones aplicables.'})
        ParametroVersionado.objects.get_or_create(periodo=periodo, clave='valor_reclamo', defaults={'valor': '-30', 'descripcion': 'Porcentaje por reclamo aplicado.'})
        return periodo

    def _trimestre_actual(self, profesional, delegado=None):
        """Trimestre de la fecha actual con los cargos de la matriz, el ítem del Profesional y su meta de 2 y, para que
        delegado.demo también tenga su ficha y su semáforo en el trimestre en curso, un ítem de su cargo con su meta."""
        hoy = timezone.localdate()
        primer_mes = 3 * ((hoy.month - 1) // 3) + 1
        ultimo_mes = primer_mes + 2
        nombre = f'Trimestre {MESES[primer_mes - 1]}-{MESES[ultimo_mes - 1]} {hoy.year}'
        if nombre == PERIODO:
            return None
        termino = date(hoy.year, ultimo_mes, calendar.monthrange(hoy.year, ultimo_mes)[1])
        trimestre = self._periodo(nombre, date(hoy.year, primer_mes, 1), termino)
        if trimestre.estado == 'cerrado':
            return None
        if MATRIZ.exists():
            call_command('cargar_matriz', str(MATRIZ), periodo=nombre, stdout=StringIO())
        item = ItemMedible.objects.get_or_create(
            nombre=ITEM_TRIMESTRE, cargo=profesional.cargo, periodo=trimestre, defaults={'ponderacion': 100},
        )[0]
        Meta.objects.get_or_create(
            item=item, funcionario=profesional, defaults={'valor_objetivo': 2, 'unidad': 'actividades', 'ponderador': 100},
        )
        if delegado is not None:
            item_delegado = ItemMedible.objects.get_or_create(
                nombre=ITEM, cargo=delegado.cargo, periodo=trimestre, defaults={'ponderacion': 100 - PONDERACION_TUBO},
            )[0]
            Meta.objects.get_or_create(
                item=item_delegado, funcionario=delegado, defaults={'valor_objetivo': 3, 'unidad': 'actividades', 'ponderador': 100},
            )
            self._item_tubo(trimestre, delegado)
        return trimestre

    def _item_tubo(self, trimestre, delegado):
        """Ítem «Soluciones de ingresos al tubo» del cargo de delegado.demo, con su meta, para que en la demostración
        confirmar una tarea del Tubo suba el porcentaje de Centro (PARTE 0.2). Como la ponderación del cargo no puede
        pasar de 100 % (RN-001), en una base ya cargada con el ítem del delegado al 100 % no se agrega: se configura
        desde los mantenedores de ítems y metas."""
        existente = ItemMedible.objects.filter(nombre=ITEM_TUBO, cargo=delegado.cargo, periodo=trimestre).first()
        if existente is None:
            otros = sum(ItemMedible.objects.filter(cargo=delegado.cargo, periodo=trimestre).values_list('ponderacion', flat=True))
            if otros + PONDERACION_TUBO > 100:
                return None
            existente = ItemMedible.objects.create(
                nombre=ITEM_TUBO, cargo=delegado.cargo, periodo=trimestre, ponderacion=PONDERACION_TUBO, tipo_calculo='tubo',
            )
        Meta.objects.get_or_create(
            item=existente, funcionario=delegado, defaults={'valor_objetivo': 2, 'unidad': 'tareas', 'ponderador': 100},
        )
        return existente

    def _organizaciones(self, delegaciones):
        """Organizaciones ficticias con el tipo que deduce el importador a partir del nombre."""
        for nombre, delegacion in ORGANIZACIONES:
            Organizacion.objects.get_or_create(nombre=nombre, territorio=delegacion or '', defaults={
                'tipo': ImportarOrganizaciones._tipo(nombre, None), 'domicilio': 'Domicilio de ejemplo',
                'delegacion': delegaciones.get(delegacion), 'verificada': bool(delegacion),
                'observaciones': '' if delegacion else 'Ejemplo sin territorio: asignar la delegación a mano.',
            })

    def _ejemplos_de_octubre(self, trimestre, profesional, delegado, administrador):
        """Una felicitación informada (pendiente de decisión), una ausencia y una atención social, todas ficticias."""
        inicio = trimestre.fecha_inicio
        Ajuste.objects.get_or_create(
            tipo='felicitacion', funcionario=profesional, periodo=trimestre, emisor='Junta de Vecinos Ejemplo Centro',
            defaults={'origen': 'usuario', 'fecha': inicio, 'respaldo': 'ajustes/demo/carta-ejemplo.pdf', 'informado_por': delegado,
                      'observacion': 'Ejemplo de demostración: carta ficticia.'},
        )
        Ausencia.objects.get_or_create(
            funcionario=delegado, periodo=trimestre, desde=inicio,
            defaults={'tipo': 'administrativo', 'hasta': inicio, 'registrada_por': administrador, 'observacion': 'Ejemplo de demostración.'},
        )
        CasoSocial.objects.get_or_create(
            funcionario=profesional, nombre_usuario='Vecina de ejemplo', etapa=1,
            defaults={'telefono_usuario': '900000000', 'tipo': 'informe_social', 'subtipo': 'Informe aporte material', 'observacion': 'Ejemplo de demostración, datos ficticios.'},
        )

    def _datos_evaluacion3(self, delegaciones, catalogo, profesional, delegado):
        """Territorios, vecinos (RUT ficticios válidos), directiva de una junta de vecinos, un hito, subtipos y una carta."""
        territorios = {}
        for nombre_delegacion, sectores in {'Centro': ('Casco histórico', 'Barrio Estación'), 'Las Compañías': ('Villa El Indio',), 'Rural': ('Algarrobito',)}.items():
            for sector in sectores:
                territorios[sector] = Territorio.objects.get_or_create(delegacion=delegaciones[nombre_delegacion], nombre=sector)[0]
        vecinos = []
        for numero, (nombres, apellidos, sector) in enumerate([
            ('Vecina', 'Ejemplo Uno', 'Casco histórico'), ('Vecino', 'Ejemplo Dos', 'Casco histórico'),
            ('Vecina', 'Ejemplo Tres', 'Barrio Estación'), ('Vecino', 'Ejemplo Cuatro', 'Villa El Indio'),
        ], start=1):
            cuerpo = 11111110 + numero  # RUT ficticios con dígito verificador válido
            vecinos.append(Vecino.objects.get_or_create(rut=f'{cuerpo}-{digito_verificador(cuerpo)}', defaults={
                'nombres': nombres, 'apellidos': apellidos, 'telefono': f'+56 9 0000 000{numero}', 'territorio': territorios[sector],
                'direccion': 'Dirección de ejemplo',
            })[0])
        junta = Organizacion.objects.filter(nombre='Junta de Vecinos Ejemplo Centro').first()
        if junta:
            if junta.unidad_territorial_id is None:
                junta.unidad_territorial = territorios['Casco histórico']
                junta.save(update_fields=['unidad_territorial'])
            for vecino, cargo in ((vecinos[0], 'presidente'), (vecinos[1], 'tesorero'), (vecinos[2], 'socio')):
                MembresiaOrganizacion.objects.get_or_create(vecino=vecino, organizacion=junta, fecha_inicio=date(2026, 1, 1), defaults={'cargo': cargo})
        hito, creado = Hito.objects.get_or_create(nombre='Operativo de invierno Casco histórico', delegacion=delegaciones['Centro'], defaults={
            'territorio': territorios['Casco histórico'], 'fecha_programada': timezone.localdate(), 'descripcion': 'Hito de demostración.',
        })
        if creado:
            ResponsableHito.objects.create(hito=hito, funcionario=delegado, rol='principal')
            ResponsableHito.objects.create(hito=hito, funcionario=profesional, rol='apoyo')
        solicitud = catalogo[('atencion', 'Solicitud ciudadana')]
        for nombre in ('Alumbrado público', 'Poda y áreas verdes', 'Seguridad vecinal'):
            SubtipoAtencion.objects.get_or_create(tipo=solicitud, nombre=nombre)
        if not Compromiso.objects.filter(tipo='carta', delegacion=delegaciones['Centro']).exists():
            carta = Compromiso.objects.create(
                tipo='carta', folio=Compromiso.generar_folio('carta'), delegacion=delegaciones['Centro'], funcionario_responsable=delegado,
                origen='externo', vecino=vecinos[0], solicitante=vecinos[0].nombre_completo, solicitante_rut=vecinos[0].rut,
                solicitante_telefono=vecinos[0].telefono, territorio='Casco histórico', organizacion=junta,
                descripcion='Carta de la junta de vecinos solicitando reunión con el delegado (ejemplo ficticio).',
                fecha_comprometida=timezone.localdate() + timedelta(days=10),
            )
            carta.registrar_historial(delegado, '', 'Ingreso de la carta (datos de demostración)')

    def _catalogo(self):
        elementos = {}
        for codigo, tipo, nombre in CATALOGO:
            elemento = Catalogo.objects.filter(tipo=tipo, nombre=nombre).first()
            if elemento is None:
                elemento = Catalogo.objects.create(codigo=codigo, tipo=tipo, nombre=nombre, activo=True)
            elementos[(tipo, nombre)] = elemento
        return elementos

    def _metas(self, periodo, delegados):
        """Una meta de 10 actividades por delegación sobre un ítem compartido por cargo (suma 100 %, RN-001)."""
        metas = {}
        for nombre, delegado in delegados.items():
            item = ItemMedible.objects.get_or_create(nombre=ITEM, cargo=delegado.cargo, periodo=periodo, defaults={'ponderacion': 100})[0]
            metas[nombre] = Meta.objects.get_or_create(
                item=item, funcionario=delegado, defaults={'valor_objetivo': 10, 'unidad': 'actividades', 'ponderador': 100},
            )[0]
        return metas

    def _compromisos(self, delegaciones, delegados):
        """Carga inicial (una sola vez) desde data/solicitudes.json; las vistas ya no leen este archivo."""
        archivo = Path(__file__).resolve().parents[3] / 'data' / 'solicitudes.json'
        solicitudes = json.loads(archivo.read_text(encoding='utf-8')).get('solicitudes', [])
        total = 0
        for item in solicitudes:
            delegacion = delegaciones.get(item['delegacion'])
            if not delegacion:
                continue
            responsable = delegados[item['delegacion']]
            compromiso, creado = Compromiso.objects.update_or_create(folio=item['folio'], defaults={
                'delegacion': delegacion, 'funcionario_responsable': responsable, 'origen': 'externo',
                'solicitante': 'Organizacion territorial', 'territorio': item['delegacion'], 'eje': item.get('eje', 'Gestión Social'),
                'descripcion': item['descripcion'], 'fecha_comprometida': date.fromisoformat(item['fecha_compromiso']),
                'fecha_ingreso': date.fromisoformat(item['fecha_ingreso']), 'estado': ESTADOS_COMPROMISO.get(item['estado'], 'ingresado'),
            })
            if creado:
                compromiso.registrar_historial(responsable, '', 'Carga inicial desde solicitudes.json')
            total += 1
        return total

    def _actividad_demo(self, delegacion, autor, verificador, item, tipo_atencion):
        actividad, creada = Actividad.objects.get_or_create(codigo_verificador='EVD-DEMO-0001', defaults={
            'funcionario_autor': autor, 'delegacion': delegacion, 'item': item, 'catalogo': tipo_atencion,
            'fecha': timezone.make_aware(datetime(2026, 9, 1, 10, 0)),
            'solicitud_problema': 'Orientacion vecinal sobre reparacion de luminaria.',
            'accion': 'Derivacion a unidad municipal responsable y seguimiento territorial.',
        })
        if creada:
            # La evidencia es ficticia: permite mostrar una actividad aprobada que suma al avance (RN-009).
            evidencia = Evidencia.objects.create(
                actividad=actividad, funcionario_autor=autor, archivo_vinculo='evidencias/demo/acta-demo.pdf',
                metadatos={'comentario': 'Evidencia ficticia de demostracion.'},
            )
            Validacion(evidencia=evidencia, funcionario_verificador=verificador).aprobar_evidencia('Aprobada en la carga de demostracion.')
        # Su archivo se crea si falta (también en una base ya cargada), para que el enlace «Ver archivo» abra.
        for evidencia in Evidencia.objects.filter(actividad=actividad, archivo_vinculo='evidencias/demo/acta-demo.pdf'):
            almacen = evidencia.archivo_vinculo.storage
            if not almacen.exists(evidencia.archivo_vinculo.name):
                almacen.save(evidencia.archivo_vinculo.name, ContentFile(pdf_demo('Evidencia ficticia de demostracion SGR')))

    def _mediciones(self, delegaciones):
        archivo = Path(__file__).resolve().parents[3] / 'data' / 'metas_delegaciones.json'
        total = 0
        for item in json.loads(archivo.read_text(encoding='utf-8')).get('delegaciones', []):
            delegacion = delegaciones.get(item['nombre'])
            if not delegacion:
                continue
            MedicionDelegacion.objects.update_or_create(
                delegacion=delegacion, fecha_datos=date.fromisoformat(item['ultimos_datos']),
                defaults={
                    'cumplimiento': item['cumplimiento'], 'meta': item['meta'],
                    'estado_reportado': ESTADOS_MEDICION[item['estado']], 'observacion': item.get('observacion', ''),
                },
            )
            total += 1
        return total

    def _indicadores(self, periodo):
        """Calcula el indicador de las metas que todavía no tienen ninguno."""
        if periodo.estado == 'cerrado':
            return 0
        nuevos = 0
        for meta in Meta.objects.filter(item__periodo=periodo).select_related('funcionario', 'item__periodo'):
            if not meta.indicadores.exists():
                Indicador.generar(meta)
                nuevos += 1
        return nuevos
