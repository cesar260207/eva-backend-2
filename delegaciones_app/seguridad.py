"""Registro y aviso de actividad sospechosa (OWASP A09: registro y alertas).

- Cada intento fallido de ingreso (web o API) queda en la auditoría como «ingreso_fallido», con el usuario escrito y la
  IP de origen. Al llegar a LOGIN_MAX_INTENTOS se registra además «bloqueo_ingreso».
- Cada acceso denegado ya queda en la auditoría (permisos.registrar_acceso_denegado); aquí se cuentan por usuario y,
  si un mismo usuario llega a ALERTA_DENEGADOS_UMBRAL en ALERTA_DENEGADOS_MINUTOS, se avisa una vez por ventana.
- El aviso va al registro «sgr.seguridad» (logs/seguridad.log y la consola del servidor) y por correo a
  ALERTAS_CORREOS (ADMINS) si hay direcciones configuradas.

La auditoría y el contador del bloqueo usan el usuario tal como se escribió: nunca se guarda la contraseña intentada.
"""
import hashlib
import logging

from django.conf import settings
from django.core.cache import cache
from django.core.mail import mail_admins

from .models import Auditoria

logger = logging.getLogger('sgr.seguridad')


def alertar(asunto, detalle):
    """Deja el aviso en el registro de seguridad y lo envía por correo a los administradores, si hay."""
    logger.warning('%s. %s', asunto, detalle)
    if settings.ADMINS:
        # Un correo que no sale (servidor de correo caído) no debe impedir el ingreso ni la respuesta.
        mail_admins(asunto, detalle, fail_silently=True)


def registrar_fallo_ingreso(username, ip, canal, intentos):
    """Un intento fallido de ingreso: auditoría siempre; bloqueo y alerta al llegar al máximo de intentos."""
    usuario = (username or '')[:255]
    origen = ip or 'IP desconocida'
    Auditoria.objects.create(evento='ingreso_fallido', entidad=canal, identificador_registro=usuario,
                             valor_nuevo=f'Intento {intentos} de {settings.LOGIN_MAX_INTENTOS} desde {origen}')
    logger.info('Ingreso fallido (%s): usuario «%s» desde %s, intento %s', canal, usuario, origen, intentos)
    if intentos == settings.LOGIN_MAX_INTENTOS:
        Auditoria.objects.create(evento='bloqueo_ingreso', entidad=canal, identificador_registro=usuario,
                                 valor_nuevo=f'{intentos} intentos fallidos desde {origen}')
        alertar('Cuenta bloqueada por intentos fallidos',
                f'El usuario «{usuario}» quedó bloqueado {settings.LOGIN_BLOQUEO_MINUTOS} minutos tras {intentos} '
                f'intentos fallidos desde {origen} ({canal}). Revise la auditoría si el usuario no reconoce los intentos.')


def contar_acceso_denegado(user, ruta, motivo):
    """Avisa una vez por ventana cuando un usuario acumula accesos denegados (posible búsqueda de rutas ajenas)."""
    clave = 'sgr-denegados-' + hashlib.sha256(str(user.pk).encode()).hexdigest()
    ventana = settings.ALERTA_DENEGADOS_MINUTOS * 60
    if cache.add(clave, 1, ventana):
        cantidad = 1
    else:
        try:
            cantidad = cache.incr(clave)
        except ValueError:      # la clave venció entre add e incr
            cache.set(clave, 1, ventana)
            cantidad = 1
    if cantidad == settings.ALERTA_DENEGADOS_UMBRAL:
        alertar('Accesos denegados repetidos',
                f'El usuario «{user.get_username()}» acumuló {cantidad} accesos denegados en '
                f'{settings.ALERTA_DENEGADOS_MINUTOS} minutos. Último: {ruta} ({motivo}). El detalle está en la auditoría.')
