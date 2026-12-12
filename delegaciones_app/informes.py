"""Filtros e informes compartidos por las listas (actividades, agenda) y por los informes exportables (RF-032, RF-033)."""
import csv
import re
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone

from .models import Actividad, Compromiso

TIPOS_INFORME = [
    ('actividades', 'Actividades'), ('compromisos', 'Tareas del tubo de trabajo'), ('resumen', 'Resumen del tubo de trabajo por responsable'),
    ('reciente', 'Actividad reciente por funcionario'), ('cumplimiento', 'Cumplimiento por delegación'),
]
PLAZOS = [('vencidos', 'Vencidas'), ('por_vencer', 'Próximas a vencer')]


def _fecha(valor):
    try:
        return date.fromisoformat(valor)
    except (TypeError, ValueError):
        return None


def _entero(valor):
    return int(valor) if valor and str(valor).isdigit() else None


def _inicio_del_dia(dia):
    return timezone.make_aware(datetime.combine(dia, time.min))


def filtrar_actividades(actividades, datos):
    """Aplica q, delegacion, estado, periodo, desde y hasta; un valor inválido se ignora."""
    texto = (datos.get('q') or '').strip()
    if texto:
        actividades = actividades.filter(Q(codigo_verificador__icontains=texto) | Q(solicitud_problema__icontains=texto) | Q(item__nombre__icontains=texto))
    if _entero(datos.get('delegacion')):
        actividades = actividades.filter(delegacion_id=int(datos['delegacion']))
    if datos.get('estado') in dict(Actividad.ESTADOS):
        actividades = actividades.filter(estado=datos['estado'])
    if _entero(datos.get('periodo')):
        actividades = actividades.filter(item__periodo_id=int(datos['periodo']))
    desde, hasta = _fecha(datos.get('desde')), _fecha(datos.get('hasta'))
    if desde:
        actividades = actividades.filter(fecha__gte=_inicio_del_dia(desde))
    if hasta:
        # Rango de instantes y no __date: en MySQL __date exige las tablas de zonas horarias.
        actividades = actividades.filter(fecha__lt=_inicio_del_dia(hasta + timedelta(days=1)))
    return actividades


def buscar_en_tubo(compromisos, texto):
    """Búsqueda del Tubo por código (folio), RUT o nombre del solicitante, además de descripción y delegación.

    El RUT se compara sin puntos ni guion, así que «12.345.678-5», «12345678-5» y «123456785» encuentran lo mismo.
    """
    texto = (texto or '').strip()
    if not texto:
        return compromisos
    condicion = (
        Q(folio__icontains=texto) | Q(descripcion__icontains=texto) | Q(solicitante__icontains=texto)
        | Q(delegacion__nombre__icontains=texto) | Q(vecino__nombres__icontains=texto) | Q(vecino__apellidos__icontains=texto)
    )
    rut = re.sub(r'[\s.\-]', '', texto).upper()
    if len(rut) >= 3 and re.fullmatch(r'[0-9]+K?', rut):
        # El RUT normalizado lleva guion antes del dígito verificador: se busca con y sin ese guion.
        condicion |= Q(solicitante_rut__icontains=rut) | Q(solicitante_rut__icontains=f'{rut[:-1]}-{rut[-1]}')
    return compromisos.filter(condicion).distinct()


def filtrar_compromisos(compromisos, datos):
    """Aplica q, tubo (solicitud o carta), delegacion, responsable, estado, plazo, periodo, desde y hasta (fecha comprometida)."""
    compromisos = buscar_en_tubo(compromisos, datos.get('q'))
    if datos.get('tubo') in dict(Compromiso.TIPOS):
        compromisos = compromisos.filter(tipo=datos['tubo'])
    if _entero(datos.get('responsable')):
        compromisos = compromisos.filter(funcionario_responsable_id=int(datos['responsable']))
    if _entero(datos.get('delegacion')):
        compromisos = compromisos.filter(delegacion_id=int(datos['delegacion']))
    if datos.get('estado') in dict(Compromiso.ESTADOS):
        compromisos = compromisos.filter(estado=datos['estado'])
    hoy = timezone.localdate()
    if datos.get('plazo') == 'vencidos':
        compromisos = compromisos.exclude(estado='realizado').filter(fecha_comprometida__lt=hoy)
    elif datos.get('plazo') == 'por_vencer':
        compromisos = compromisos.exclude(estado='realizado').filter(fecha_comprometida__gte=hoy, fecha_comprometida__lte=hoy + timedelta(days=settings.COMPROMISO_DIAS_ALERTA))
    desde, hasta = _fecha(datos.get('desde')), _fecha(datos.get('hasta'))
    if _entero(datos.get('periodo')):
        from .models import Periodo
        periodo = Periodo.objects.filter(pk=int(datos['periodo'])).first()
        if periodo:
            desde, hasta = max(filter(None, [desde, periodo.fecha_inicio])), min(filter(None, [hasta, periodo.fecha_termino]))
    if desde:
        compromisos = compromisos.filter(fecha_comprometida__gte=desde)
    if hasta:
        compromisos = compromisos.filter(fecha_comprometida__lte=hasta)
    return compromisos


def situacion_de_plazo(compromiso):
    """Etiqueta y clase Bootstrap de un compromiso según su estado y su plazo (RF-018, RF-019)."""
    if compromiso.vencido:
        return 'Vencida', 'danger'
    if compromiso.proximo_a_vencer:
        return 'Próxima a vencer', 'warning'
    return compromiso.get_estado_display(), 'success' if compromiso.estado == 'realizado' else 'warning'


def filas_de_actividades(actividades):
    """Columnas y filas planas de un informe de actividades."""
    columnas = ['Código', 'Fecha', 'Delegación', 'Ítem', 'Funcionario', 'Estado', 'Solicitud o problema']
    filas = [
        [a.codigo_verificador, timezone.localtime(a.fecha).strftime('%d-%m-%Y %H:%M'), a.delegacion.nombre, a.item.nombre,
         a.funcionario_autor.nombre, a.get_estado_display(), a.solicitud_problema]
        for a in actividades
    ]
    return columnas, filas


def filas_de_compromisos(compromisos):
    """Columnas y filas planas de un informe de compromisos."""
    # «Tubo» y «RUT» van al final para no mover las columnas que ya usaban los informes exportados.
    columnas = ['Folio', 'Delegación', 'Eje', 'Solicitante', 'Responsable', 'Fecha comprometida', 'Estado', 'Situación del plazo', 'Descripción', 'Tubo', 'RUT']
    filas = [
        [c.folio, c.delegacion.nombre, c.eje, c.solicitante, c.funcionario_responsable.nombre if c.funcionario_responsable_id else '',
         c.fecha_comprometida.strftime('%d-%m-%Y'), c.get_estado_display(), situacion_de_plazo(c)[0], c.descripcion,
         'Cartas' if c.tipo == 'carta' else 'Trabajo', c.solicitante_rut]
        for c in compromisos
    ]
    return columnas, filas


ESTADOS_DEL_RESUMEN = ('ingresado', 'pendiente', 'proceso', 'realizado')


def _porcentaje(parte, total):
    return (Decimal(parte) * 100 / Decimal(total)).quantize(Decimal('0.01')) if total else Decimal('0.00')


def resumen_por_responsable(compromisos):
    """RF-021: compromisos totalizados por responsable y estado, con el porcentaje realizado y el pendiente.

    Cuenta exactamente los compromisos que recibe, así que los totales coinciden con el detalle filtrado.
    «Pendiente» es todo lo que aún no está realizado. Devuelve (filas por responsable, fila de totales).
    """
    por_responsable = {}
    total = {'nombre': 'Total', **{estado: 0 for estado in ESTADOS_DEL_RESUMEN}, 'vencidos': 0, 'total': 0}
    for compromiso in compromisos:
        fila = por_responsable.setdefault(
            compromiso.funcionario_responsable_id,
            {'nombre': compromiso.funcionario_responsable.nombre, **{estado: 0 for estado in ESTADOS_DEL_RESUMEN}, 'vencidos': 0, 'total': 0},
        )
        for destino in (fila, total):
            destino[compromiso.estado] += 1
            destino['total'] += 1
            destino['vencidos'] += 1 if compromiso.vencido else 0
    filas = sorted(por_responsable.values(), key=lambda fila: fila['nombre'])
    for fila in (*filas, total):
        fila['pct_realizado'] = _porcentaje(fila['realizado'], fila['total'])
        fila['pct_pendiente'] = Decimal('100.00') - fila['pct_realizado'] if fila['total'] else Decimal('0.00')
    return filas, total


def filas_de_resumen(compromisos):
    """Columnas y filas planas del resumen de compromisos por responsable (la última fila es el total)."""
    columnas = ['Responsable', 'Ingresadas', 'Pendientes', 'En proceso', 'Realizadas', 'Vencidas', 'Total', 'Realizado (%)', 'Pendiente (%)']
    filas, total = resumen_por_responsable(compromisos)
    return columnas, [
        [f['nombre'], f['ingresado'], f['pendiente'], f['proceso'], f['realizado'], f['vencidos'], f['total'], f['pct_realizado'], f['pct_pendiente']]
        for f in (*filas, total)
    ]


def filas_de_actividad_reciente(resultados):
    """Columnas y filas planas de la actividad reciente por funcionario."""
    columnas = ['Funcionario', 'Delegación', 'Registros', 'Último registro', 'Días sin ingreso', 'Promedio diario']
    filas = [
        [r['nombre'], r['delegacion'], r['cantidad'], r['ultimo'].strftime('%d-%m-%Y'), r['dias_sin_ingreso'], r['promedio_diario'] if r['promedio_diario'] is not None else '']
        for r in resultados
    ]
    return columnas, filas


def filas_de_cumplimiento(resultados, esperado):
    """Columnas y filas planas de un informe de cumplimiento por delegación."""
    columnas = ['Delegación', 'Cumplimiento (%)', 'Esperado al día (%)', 'Diferencia (puntos)', 'Estado']
    filas = [
        [r['nombre'], r['cumplimiento'], esperado, r['diferencia'] if r['diferencia'] is not None else '', r['estado']]
        for r in resultados
    ]
    return columnas, filas


# Inyección de fórmulas (CSV injection, OWASP): un texto que empieza con estos caracteres una planilla lo toma como
# fórmula al abrir el archivo. Los números escritos como texto (un teléfono +569..., un -5) no son fórmulas.
INICIO_DE_FORMULA = ('=', '+', '-', '@', '\t', '\r')
SOLO_NUMERO = re.compile(r'^[+-]?[\d\s.,]+$')


def texto_seguro(valor):
    """Valor para un CSV: si un texto podría leerse como fórmula, le antepone un apóstrofo y queda como texto."""
    if isinstance(valor, str) and valor.startswith(INICIO_DE_FORMULA) and not SOLO_NUMERO.match(valor):
        return "'" + valor
    return valor


def respuesta_csv(nombre_archivo, columnas, filas):
    """CSV con BOM y separador «;» para que Excel en configuración regional chilena lo abra con tildes y columnas."""
    respuesta = HttpResponse(content_type='text/csv; charset=utf-8')
    respuesta['Content-Disposition'] = f'attachment; filename="{nombre_archivo}"'
    respuesta.write('﻿')
    escritor = csv.writer(respuesta, delimiter=';')
    escritor.writerow(columnas)
    escritor.writerows([texto_seguro(valor) for valor in fila] for fila in filas)
    return respuesta


def respuesta_excel(nombre_archivo, columnas, filas):
    """Libro Excel institucional con encabezado y fecha de emisión."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    libro = Workbook()
    hoja = libro.active
    hoja.title = 'Informe'
    hoja.append(['Fecha de emisión', timezone.localdate().strftime('%d-%m-%Y')])
    hoja.append([])
    hoja.append(columnas)
    for celda in hoja[3]:
        celda.font = Font(bold=True)
    for fila in filas:
        hoja.append(list(fila))
    # openpyxl guarda como fórmula todo texto que empieza con «=»: se fuerza a texto, sin alterar lo que se ve.
    # Una sola pasada al final: consultar hoja.max_row dentro del ciclo recorre todas las celdas en cada fila
    # (tiempo cuadrático) y un informe de miles de filas superaba el tiempo límite de Gunicorn.
    for fila_excel in hoja.iter_rows(min_row=4):
        for celda in fila_excel:
            if celda.data_type == 'f':
                celda.data_type = 's'
    hoja.freeze_panes = 'A4'
    hoja.auto_filter.ref = hoja.dimensions
    for columna in hoja.columns:
        ancho = min(max(len(str(celda.value or '')) for celda in columna) + 2, 45)
        hoja.column_dimensions[columna[0].column_letter].width = ancho
    respuesta = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    respuesta['Content-Disposition'] = f'attachment; filename="{nombre_archivo}"'
    libro.save(respuesta)
    return respuesta
