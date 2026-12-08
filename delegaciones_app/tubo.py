"""Ingreso opcional de actividades y gestiones sociales al Tubo de seguimiento (Evaluación 3).

Una actividad o una gestión social puede ingresar o no al Tubo:
- Quien registra su propia actividad, de cualquier perfil (también el Profesional), marca «Ingresar al Tubo» con su
  plazo (permisos.puede_ingresar_al_tubo).
- Administrador, Coordinador o Delegado la ingresan además al aprobarla o después, desde la ficha de una actividad ya
  aprobada (permisos.puede_ingresar_al_revisar). Si ya está vinculada a una tarea, no se ingresa otra vez.
Si ingresa, se crea una tarea (Compromiso) en la delegación del registro, a cargo de quien lo registró, con los datos
de contacto ya ingresados (campos autocompletados), y el registro queda vinculado a esa tarea. Desde ahí la tarea sigue
el flujo normal del Tubo con su historial; marcarla «Realizada» lo confirma el Delegado o la coordinación
(permisos.puede_confirmar_tarea), nunca el Profesional.

La tarea recibe el ítem tipo «tubo» del período (item_tubo_para): sin ítem, el cálculo de «Soluciones de ingresos al
tubo» no la cuenta y confirmarla no cambia el porcentaje de la delegación.
"""
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Compromiso, ItemMedible

DIAS_PLAZO_POR_DEFECTO = 14
EJE_POR_TIPO = {'actividad': 'Gestión Social', 'caso_social': 'Gestión Social'}


# Aviso para el mensaje de éxito cuando la tarea queda sin ítem: entra al Tubo, pero no suma al porcentaje.
AVISO_SIN_ITEM = 'La tarea quedó en el Tubo, pero el período no tiene un ítem de Tubo con metas: no suma al porcentaje.'


def item_tubo_para(delegacion, fecha, responsable=None):
    """Ítem tipo «tubo» que mide las tareas de la delegación ingresadas en `fecha`, o None.

    Es el ítem con tipo_calculo='tubo' de un período no cerrado que contiene la fecha y que tiene metas de funcionarios
    de esa delegación (Indicador.tareas_del_tubo cuenta las tareas del ítem por delegación). Si hay más de uno (uno
    por cargo, como en la matriz), se elige el del cargo del responsable; si ninguno es de su cargo, el primero creado.
    """
    if delegacion is None or fecha is None:
        return None
    candidatos = list(
        ItemMedible.objects.filter(
            tipo_calculo='tubo', periodo__fecha_inicio__lte=fecha, periodo__fecha_termino__gte=fecha,
            metas__funcionario__delegacion=delegacion,
        ).exclude(periodo__estado='cerrado').distinct().order_by('pk')
    )
    if not candidatos:
        return None
    cargo_id = getattr(responsable, 'cargo_id', None)
    return next((item for item in candidatos if cargo_id and item.cargo_id == cargo_id), candidatos[0])


def _texto(valor, por_defecto):
    return (valor or '').strip() or por_defecto


def crear_tarea(*, funcionario, delegacion, solicitante, telefono, descripcion, fecha_base, plazo=None, interna=False, territorio='', rut='', vecino=None,
                autor_historial=None):
    """Crea la tarea del Tubo con su ítem tipo «tubo» (si el período lo tiene) y su primer historial. La valida como
    cualquier otra tarea (full_clean). Si queda sin ítem (tarea.item_id es None), quien la crea avisa con AVISO_SIN_ITEM.

    El responsable es `funcionario`; el primer historial lo firma `autor_historial` (quien decidió el ingreso, por
    ejemplo el revisor que aprueba la actividad) o, si no se indica, el mismo responsable.
    """
    if delegacion is None:
        raise ValidationError('Para ingresar al Tubo, el registro necesita una delegación.')
    if plazo is None:
        # 14 días desde el registro; si ese día ya pasó (una actividad antigua que ingresa después), 14 días desde hoy:
        # una tarea no nace vencida.
        plazo = fecha_base + timedelta(days=DIAS_PLAZO_POR_DEFECTO)
        if plazo < timezone.localdate():
            plazo = timezone.localdate() + timedelta(days=DIAS_PLAZO_POR_DEFECTO)
    hoy = timezone.localdate()
    tarea = Compromiso(
        tipo='solicitud', delegacion=delegacion, funcionario_responsable=funcionario,
        # Sin ítem, el ítem «Soluciones de ingresos al tubo» no la cuenta al confirmarla (PARTE 0.2 a).
        item=item_tubo_para(delegacion, hoy, funcionario),
        origen='interno' if interna else 'externo',
        solicitante=_texto(solicitante, 'Sin nombre informado')[:255], solicitante_telefono=(telefono or '')[:20],
        solicitante_rut=rut or '', vecino=vecino,
        territorio=_texto(territorio, delegacion.nombre)[:255], descripcion=_texto(descripcion, 'Sin descripción'),
        fecha_ingreso=hoy,
        fecha_comprometida=plazo,
    )
    tarea.folio = Compromiso.generar_folio('solicitud')
    tarea.full_clean()
    tarea.save()
    tarea.registrar_historial(autor_historial or funcionario, '', 'Ingreso al Tubo desde un registro')
    return tarea


def ingresar_actividad(actividad, funcionario, plazo=None, autor_historial=None):
    """Crea la tarea del Tubo para una actividad y la vincula: al registrarla, al aprobarla en la revisión o
    después, desde la ficha de una actividad ya aprobada.

    `funcionario` es el responsable de la tarea (el autor de la actividad, que hace el seguimiento en terreno);
    `autor_historial`, quien decidió el ingreso, si es otra persona.
    """
    tarea = crear_tarea(
        funcionario=funcionario, delegacion=actividad.delegacion, solicitante=actividad.contacto_nombre,
        telefono=actividad.contacto_telefono, descripcion=actividad.solicitud_problema,
        fecha_base=timezone.localtime(actividad.fecha).date(), plazo=plazo, interna=actividad.gestion_interna,
        territorio=actividad.lugar, autor_historial=autor_historial,
    )
    actividad.compromiso = tarea
    actividad.save(update_fields=['compromiso', 'actualizada'])
    return tarea


def ingresar_caso_social(caso, funcionario, plazo=None):
    """Crea la tarea del Tubo para una gestión social y la vincula."""
    vecino = caso.vecino
    tarea = crear_tarea(
        funcionario=funcionario, delegacion=funcionario.delegacion, solicitante=caso.nombre_usuario, telefono=caso.telefono_usuario,
        descripcion=f'Gestión social: {caso.get_tipo_display()}{" - " + caso.subtipo if caso.subtipo else ""}. {caso.observacion}'.strip(),
        fecha_base=timezone.localdate(), plazo=plazo, rut=vecino.rut if vecino else '', vecino=vecino,
        territorio=vecino.territorio.nombre if vecino else '',
    )
    caso.compromiso = tarea
    caso.save(update_fields=['compromiso'])
    return tarea
