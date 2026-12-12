"""Carga un volumen realista de datos ficticios para ver los gráficos con información y medir el sistema (PARTE B).

Crea una cuenta de Coordinación (carga.coord) y, por cada delegación activa, en el período abierto que contiene la
fecha de hoy:
- un Delegado de carga (revisa las actividades) y N funcionarios con perfil Profesional, con metas;
- actividades repartidas en los días hábiles transcurridos del período, con estados variados (aprobadas, en
  revisión, rechazadas y con antecedentes pedidos), cada una con su evidencia (un PDF ficticio);
- tareas del Tubo en distintos estados, con su ítem tipo «tubo»;
- ritmos distintos por delegación y objetivos distintos por funcionario: unos cumplen, otros van justos y otros no
  alcanzarían su meta (RN-PRY). La meta cuenta las actividades de toda la delegación (RN-003), sin cambiar esa regla.

Respeta las reglas del modelo: cada actividad se valida con full_clean, con el tope diario (max_ingresos_diarios) y
el cierre semanal evaluados como si se hubiera registrado el mismo día de su fecha (se fija reglas.fecha_de_hoy a
ese día, igual que pruebas_base.fijar_hoy). Las tareas se validan con full_clean y se insertan en bloque. Al final
recalcula los indicadores con Indicador.recalcular, el mecanismo de siempre.

Todo lo creado queda marcado para poder borrarlo con --borrar: usuarios «carga.*», cargos e ítems «(carga)». Las cuentas
con auditoría no se eliminan (RNF-008): se desactivan y se renombran «retirada.<id>.<usuario>», para poder volver a cargar.

Seguridad:
- Se niega a ejecutarse si DEBUG es False, salvo con --confirmar-servidor.
- Nunca toca cuentas existentes ni sus contraseñas.
- Las cuentas nuevas quedan con contraseña aleatoria, que no se imprime. Para una prueba de carga con Locust se
  asigna una clave a mano: python manage.py changepassword carga.pro.centro.1 (ver pruebas_carga/README.md).

Uso: python manage.py cargar_volumen [--funcionarios 10] [--actividades 60] [--semilla 2026] [--borrar]
"""
import math
import random
import secrets
from datetime import datetime, time, timedelta
from unittest import mock

from django.conf import settings
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from delegaciones_app import reglas
from delegaciones_app.management.commands.seed_demo import pdf_demo
from delegaciones_app.models import (
    Actividad, Auditoria, Cargo, Catalogo, Compromiso, Delegacion, Evidencia, Funcionario, FuncionarioRol, HistorialCompromiso,
    Indicador, ItemMedible, MensajeDelegado, Meta, Periodo, Rol, Validacion,
)
from delegaciones_app.permisos import asignar_perfil
from delegaciones_app.tubo import item_tubo_para

PREFIJO = 'carga.'
# Prefijo de las cuentas de carga que no se pueden eliminar porque tienen auditoría (RNF-008).
RETIRADA = 'retirada.'
MARCA = '(carga)'
CARGO_PROFESIONAL = f'Profesional territorial {MARCA}'
CARGO_DELEGADO = f'Delegado territorial {MARCA}'
ITEM_ACTIVIDADES = f'Atención territorial {MARCA}'
ITEM_TUBO = f'Soluciones de ingresos al tubo {MARCA}'
ARCHIVO_EVIDENCIA = 'evidencias/carga/evidencia-carga.pdf'
# (perfil de ritmo, factor de actividades, factor de la meta sobre lo proyectado): <1 cumple, >1 no alcanzaría.
RITMOS = [('cumple', 1.2, 0.8), ('justo', 1.0, 1.0), ('atrasado', 0.6, 1.6)]
ESTADOS = [('aprobada', 65), ('pendiente', 20), ('rechazada', 10), ('antecedentes', 5)]
ESTADOS_TAREA = [('ingresado', 20), ('pendiente', 20), ('proceso', 25), ('realizado', 35)]
PROBLEMAS = ['Luminaria apagada en pasaje', 'Poda de árboles en plaza', 'Microbasural en sitio eriazo', 'Solicitud de reductor de velocidad',
             'Reparación de juegos infantiles', 'Orientación sobre subsidio habitacional', 'Retiro de escombros', 'Limpieza de canal']
ACCIONES = ['Se deriva a la unidad municipal responsable.', 'Visita en terreno y registro fotográfico.', 'Se coordina con la junta de vecinos.',
            'Se informa al vecino el procedimiento y los plazos.']


def _elegir(azar, opciones):
    total = sum(peso for _, peso in opciones)
    punto = azar.uniform(0, total)
    for valor, peso in opciones:
        punto -= peso
        if punto <= 0:
            return valor
    return opciones[-1][0]



def _eliminar(consulta):
    """Elimina y devuelve cuántas filas del propio modelo se borraron (sin contar las que caen en cascada)."""
    return consulta.delete()[1].get(consulta.model._meta.label, 0)


class Command(BaseCommand):
    help = 'Carga datos ficticios en volumen (funcionarios, metas, actividades, evidencias y tareas) para pruebas de carga.'

    def add_arguments(self, parser):
        parser.add_argument('--funcionarios', type=int, default=10, help='Profesionales por delegación (10 por defecto).')
        parser.add_argument('--actividades', type=int, default=60, help='Actividades por funcionario (60 por defecto).')
        parser.add_argument('--semilla', type=int, default=2026, help='Semilla del azar, para que la carga sea reproducible.')
        parser.add_argument('--borrar', action='store_true', help='Elimina solo lo que creó este comando y termina.')
        parser.add_argument('--confirmar-servidor', action='store_true', help='Permite ejecutarlo con DEBUG=False (nunca en una evaluación).')

    def handle(self, *args, **opciones):
        if not settings.DEBUG and not opciones['confirmar_servidor']:
            raise CommandError('DEBUG es False: este comando crea datos ficticios en volumen. Si de verdad es una base de pruebas, '
                               'agrega --confirmar-servidor.')
        if opciones['borrar']:
            return self._borrar()
        if opciones['funcionarios'] < 1 or opciones['actividades'] < 1:
            raise CommandError('--funcionarios y --actividades deben ser mayores que 0.')
        if User.objects.filter(username__startswith=PREFIJO).exists():
            raise CommandError('Ya hay datos de carga en esta base. Bórralos antes con: python manage.py cargar_volumen --borrar')
        hoy = timezone.localdate()
        periodo = (Periodo.objects.filter(estado='abierto', fecha_inicio__lte=hoy, fecha_termino__gte=hoy).order_by('-fecha_inicio').first())
        if periodo is None:
            raise CommandError('No hay un período abierto que contenga la fecha de hoy. Ejecuta seed_demo o abre uno desde Administración.')
        catalogo = Catalogo.objects.filter(tipo='atencion', activo=True).order_by('pk').first()
        if catalogo is None:
            raise CommandError('No hay tipos de atención activos en el catálogo. Ejecuta seed_demo primero.')
        self.azar = random.Random(opciones['semilla'])
        inicio = timezone.now()
        with transaction.atomic():
            conteos = self._cargar(periodo, catalogo, hoy, opciones['funcionarios'], opciones['actividades'])
        conteos['indicadores'] = self._recalcular(Delegacion.objects.filter(estado=True))
        segundos = (timezone.now() - inicio).total_seconds()
        self.stdout.write(self.style.SUCCESS(
            f'Carga lista en «{periodo.nombre}» ({segundos:.0f} s): ' + ', '.join(f'{clave} {valor}' for clave, valor in conteos.items()) + '.'
        ))
        self.stdout.write('Las cuentas nuevas tienen una contraseña aleatoria que no se muestra. Para Locust, asigna una con changepassword.')

    # --- creación ---------------------------------------------------------------------------------------------

    def _cuenta(self, username, nombre, rol, cargo, delegacion):
        usuario = User.objects.create_user(username, password=secrets.token_urlsafe(24), first_name=nombre)
        funcionario = Funcionario.objects.create(
            usuario=usuario, identificador_institucional=username, nombre=nombre, cargo=cargo, delegacion=delegacion, debe_cambiar_contrasena=False,
        )
        FuncionarioRol.objects.create(funcionario=funcionario, rol=Rol.objects.get(nombre_rol=rol))
        asignar_perfil(usuario)
        return funcionario

    def _dias_habiles(self, periodo, hoy):
        dia, dias = periodo.fecha_inicio, []
        while dia <= hoy:
            if dia.weekday() < 5:
                dias.append(dia)
            dia += timedelta(days=1)
        return dias or [hoy]

    def _cargar(self, periodo, catalogo, hoy, por_delegacion, actividades):
        cargo_pro = Cargo.objects.get_or_create(nombre=CARGO_PROFESIONAL)[0]
        cargo_del = Cargo.objects.get_or_create(nombre=CARGO_DELEGADO)[0]
        item = ItemMedible.objects.create(cargo=cargo_pro, periodo=periodo, nombre=ITEM_ACTIVIDADES, ponderacion=85)
        item_tubo = ItemMedible.objects.create(cargo=cargo_pro, periodo=periodo, nombre=ITEM_TUBO, ponderacion=15, tipo_calculo='tubo')
        almacen = default_storage
        if not almacen.exists(ARCHIVO_EVIDENCIA):
            almacen.save(ARCHIVO_EVIDENCIA, ContentFile(pdf_demo('Evidencia ficticia de la prueba de carga SGR')))
        dias = self._dias_habiles(periodo, hoy)
        transcurridos = (hoy - periodo.fecha_inicio).days + 1
        total_dias = (periodo.fecha_termino - periodo.fecha_inicio).days + 1
        maximo = reglas.maximo_diario(periodo) or 7
        conteos = {'funcionarios': 0, 'metas': 0, 'actividades': 0, 'evidencias': 0, 'validaciones': 0, 'tareas': 0}
        # El tope diario y el cierre semanal se evalúan como si cada actividad se registrara el día de su fecha.
        # Una cuenta de Coordinación (sin delegación) para medir el dashboard, el semáforo global y el tablero.
        self._cuenta(f'{PREFIJO}coord', 'Coordinación carga', 'coordinador', cargo_del, None)
        conteos['funcionarios'] += 1
        with mock.patch.object(reglas, 'fecha_de_hoy') as dia_de_registro:
            for indice, delegacion in enumerate(Delegacion.objects.filter(estado=True).order_by('nombre')):
                # RN-003: cada meta del ítem cuenta las actividades aprobadas de toda la delegación. Por eso el ritmo
                # varía por delegación (volumen de actividades) y por funcionario (objetivo sobre ese total proyectado).
                factor_delegacion = RITMOS[indice % len(RITMOS)][1]
                slug = slugify(delegacion.nombre)
                delegado = self._cuenta(f'{PREFIJO}del.{slug}', f'Delegado carga {delegacion.nombre}', 'delegado', cargo_del, delegacion)
                conteos['funcionarios'] += 1
                profesionales, aprobadas = [], 0
                for numero in range(1, por_delegacion + 1):
                    profesional = self._cuenta(f'{PREFIJO}pro.{slug}.{numero}', f'Profesional carga {delegacion.nombre} {numero}', 'funcionario', cargo_pro, delegacion)
                    conteos['funcionarios'] += 1
                    cantidad = max(1, round(actividades * factor_delegacion * RITMOS[(numero - 1) % len(RITMOS)][1]))
                    aprobadas += self._actividades(profesional, delegado, delegacion, item, catalogo, dias, cantidad, maximo, dia_de_registro, conteos)
                    profesionales.append((profesional, RITMOS[(numero - 1) % len(RITMOS)][2], cantidad))
                proyectado = aprobadas * total_dias / max(transcurridos, 1)
                for profesional, factor_meta, cantidad in profesionales:
                    Meta(item=item, funcionario=profesional, valor_objetivo=max(1, math.ceil(proyectado * factor_meta)), unidad='actividades', ponderador=100).save()
                    Meta(item=item_tubo, funcionario=profesional, valor_objetivo=max(1, cantidad // 10), unidad='tareas', ponderador=100).save()
                    conteos['metas'] += 2
                # Las tareas van después de las metas: item_tubo_para busca el ítem del Tubo con metas en la delegación.
                for profesional, _, cantidad in profesionales:
                    self._tareas(profesional, delegacion, dias, max(1, cantidad // 10), conteos)
        return conteos

    def _actividades(self, profesional, delegado, delegacion, item, catalogo, dias, cantidad, maximo, dia_de_registro, conteos):
        por_dia, aprobadas = {}, 0
        for _ in range(cantidad):
            libres = [dia for dia in dias if por_dia.get(dia, 0) < maximo]
            if not libres:
                break
            dia = self.azar.choice(libres)
            por_dia[dia] = por_dia.get(dia, 0) + 1
            dia_de_registro.return_value = dia
            momento = timezone.make_aware(datetime.combine(dia, time(self.azar.randint(8, 17), self.azar.choice((0, 15, 30, 45)))))
            sin_telefono = self.azar.random() < 0.08
            try:
                actividad = profesional.registrar_actividad({
                    'delegacion': delegacion, 'item': item, 'catalogo': catalogo, 'fecha': momento, 'lugar': f'Sector {self.azar.randint(1, 12)}',
                    'solicitud_problema': f'{self.azar.choice(PROBLEMAS)} {MARCA}', 'accion': self.azar.choice(ACCIONES),
                    'contacto_nombre': f'Vecino ficticio {self.azar.randint(1, 999)}', 'contacto_telefono': '' if sin_telefono else f'9{self.azar.randint(10000000, 99999999)}',
                    'tipo_accion': 'ejecucion',
                })
            except ValidationError:
                continue  # una regla del modelo la rechazó (por ejemplo, el tope): se respeta y se sigue
            conteos['actividades'] += 1
            evidencia = profesional.subir_evidencia(actividad, ARCHIVO_EVIDENCIA, 'Evidencia ficticia de carga')
            conteos['evidencias'] += 1
            estado = _elegir(self.azar, ESTADOS)
            if estado == 'pendiente':
                continue
            validacion = Validacion(evidencia=evidencia, funcionario_verificador=delegado)
            if estado == 'aprobada':
                validacion.aprobar_evidencia('Aprobada en la carga de volumen.')
                aprobadas += 0 if sin_telefono else 1
            elif estado == 'rechazada':
                validacion.rechazar_evidencia('La foto no corresponde (dato ficticio de carga).')
            else:
                validacion.solicitar_antecedentes('Falta la dirección exacta (dato ficticio de carga).')
            conteos['validaciones'] += 1
        return aprobadas

    def _tareas(self, profesional, delegacion, dias, cantidad, conteos):
        tareas = []
        for _ in range(cantidad):
            dia = self.azar.choice(dias)
            tarea = Compromiso(
                tipo='solicitud', folio=Compromiso.generar_folio('solicitud'), delegacion=delegacion, funcionario_responsable=profesional,
                item=item_tubo_para(delegacion, dia, profesional), origen='externo', solicitante=f'Vecino ficticio {self.azar.randint(1, 999)}',
                solicitante_telefono=f'9{self.azar.randint(10000000, 99999999)}', territorio=delegacion.nombre,
                descripcion=f'{self.azar.choice(PROBLEMAS)} {MARCA}', fecha_ingreso=dia, fecha_comprometida=dia + timedelta(days=14),
                estado=_elegir(self.azar, ESTADOS_TAREA),
            )
            tarea.full_clean()
            tareas.append(tarea)
        creadas = Compromiso.objects.bulk_create(tareas)
        HistorialCompromiso.objects.bulk_create([
            HistorialCompromiso(compromiso=tarea, autor=profesional, estado_anterior='', estado_nuevo=tarea.estado, observacion='Tarea ficticia de la carga de volumen')
            for tarea in creadas
        ])
        conteos['tareas'] += len(creadas)

    def _recalcular(self, delegaciones):
        """Indicadores de las metas de los períodos abiertos de esas delegaciones, con Indicador.recalcular."""
        metas = Meta.objects.filter(funcionario__delegacion__in=delegaciones, item__periodo__estado='abierto')
        return len(Indicador.recalcular(metas))

    # --- borrado ----------------------------------------------------------------------------------------------

    @transaction.atomic
    def _borrar(self):
        funcionarios = Funcionario.objects.filter(usuario__username__startswith=PREFIJO)
        delegaciones = list(Delegacion.objects.filter(funcionarios__in=funcionarios).distinct())
        conteos = {
            'mensajes': _eliminar(MensajeDelegado.objects.filter(autor__in=funcionarios)) + _eliminar(MensajeDelegado.objects.filter(destinatario__in=funcionarios)),
            'tareas': _eliminar(Compromiso.objects.filter(funcionario_responsable__in=funcionarios)),
            'validaciones': _eliminar(Validacion.objects.filter(funcionario_verificador__in=funcionarios)),
            'evidencias': _eliminar(Evidencia.objects.filter(funcionario_autor__in=funcionarios)),
            'actividades': _eliminar(Actividad.objects.filter(funcionario_autor__in=funcionarios)),
            'metas': _eliminar(Meta.objects.filter(funcionario__in=funcionarios)) + _eliminar(Meta.objects.filter(item__nombre__endswith=MARCA)),
        }
        conteos['items'] = _eliminar(ItemMedible.objects.filter(nombre__endswith=MARCA))
        # La auditoría no se borra (RNF-008): las cuentas con eventos auditados quedan desactivadas, no eliminadas.
        con_auditoria = set(Auditoria.objects.filter(funcionario__in=funcionarios).values_list('funcionario_id', flat=True))
        borrables = funcionarios.exclude(pk__in=con_auditoria)
        usuarios = list(borrables.values_list('usuario_id', flat=True))
        conteos['cuentas_eliminadas'] = borrables.count()
        FuncionarioRol.objects.filter(funcionario__in=borrables).delete()
        borrables.delete()
        User.objects.filter(pk__in=usuarios).delete()
        # Además se renombran (retirada.<id>.<usuario>): así dejan de tener el prefijo de la carga y el comando puede
        # volver a ejecutarse. La auditoría sigue apuntando al mismo funcionario, porque se relaciona por id.
        desactivadas = list(Funcionario.objects.filter(pk__in=con_auditoria).select_related('usuario'))
        for funcionario in desactivadas:
            usuario = funcionario.usuario
            usuario.username = f'{RETIRADA}{funcionario.pk}.{usuario.username}'[:150]
            usuario.is_active = False
            usuario.save(update_fields=['username', 'is_active'])
            funcionario.identificador_institucional = f'{RETIRADA}{funcionario.pk}.{funcionario.identificador_institucional}'[:255]
            funcionario.estado = False
            funcionario.save(update_fields=['identificador_institucional', 'estado'])
        conteos['cuentas_desactivadas'] = len(desactivadas)
        Cargo.objects.filter(nombre__in=(CARGO_PROFESIONAL, CARGO_DELEGADO), funcionarios__isnull=True).delete()
        if default_storage.exists(ARCHIVO_EVIDENCIA) and not Evidencia.objects.filter(archivo_vinculo=ARCHIVO_EVIDENCIA).exists():
            default_storage.delete(ARCHIVO_EVIDENCIA)
        conteos['indicadores_recalculados'] = self._recalcular(delegaciones)
        self.stdout.write(self.style.SUCCESS('Datos de carga eliminados: ' + ', '.join(f'{clave} {valor}' for clave, valor in conteos.items()) + '.'))
