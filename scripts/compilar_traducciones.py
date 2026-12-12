"""Compila locale/*/LC_MESSAGES/django.po a .mo sin depender de GNU gettext (msgfmt).

Uso: python scripts/compilar_traducciones.py
Solo entiende el formato simple que usa este proyecto: msgid y msgstr de una línea, sin plurales ni contexto.
"""
import ast
import struct
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent / 'locale'


def leer_po(ruta):
    mensajes, msgid = {}, None
    for linea in ruta.read_text(encoding='utf-8').splitlines():
        if linea.startswith('msgid '):
            msgid = ast.literal_eval(linea[6:])
        elif linea.startswith('msgstr ') and msgid is not None:
            mensajes[msgid] = ast.literal_eval(linea[7:])
            msgid = None
    return mensajes


def escribir_mo(mensajes, ruta):
    claves = sorted(mensajes)
    ids = [k.encode('utf-8') for k in claves]
    strs = [mensajes[k].encode('utf-8') for k in claves]
    inicio_tablas = 7 * 4
    inicio_ids = inicio_tablas + len(claves) * 16
    tabla_ids, tabla_strs, datos = [], [], b''
    desplazamiento = inicio_ids
    for texto in ids:
        tabla_ids.append((len(texto), desplazamiento))
        datos += texto + b'\0'
        desplazamiento += len(texto) + 1
    for texto in strs:
        tabla_strs.append((len(texto), desplazamiento))
        datos += texto + b'\0'
        desplazamiento += len(texto) + 1
    cabecera = struct.pack('<7I', 0x950412de, 0, len(claves), inicio_tablas, inicio_tablas + len(claves) * 8, 0, 0)
    cuerpo = b''.join(struct.pack('<2I', *t) for t in tabla_ids) + b''.join(struct.pack('<2I', *t) for t in tabla_strs)
    ruta.write_bytes(cabecera + cuerpo + datos)


for po in RAIZ.glob('*/LC_MESSAGES/*.po'):
    escribir_mo(leer_po(po), po.with_suffix('.mo'))
    print('compilado', po.with_suffix('.mo').relative_to(RAIZ.parent))
