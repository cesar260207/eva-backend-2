"""Ejecuta la suite Selenium (python manage.py test --tag selenium) en cada navegador y escribe el resumen real.

Para cada navegador (Chrome y Firefox, o los que indiques) corre la suite con SGR_NAVEGADOR y deja en
docs/resultados/selenium/resumen.md los casos ejecutados, aprobados, fallidos y la duración. Las capturas de cada
caso quedan en docs/resultados/selenium/<navegador>/. Si un navegador no se pudo abrir, queda «no ejecutado».

Uso, desde la raíz del proyecto (con SECRET_KEY, DB_ENGINE=sqlite, DEBUG y ALLOWED_HOSTS definidos):
    python scripts/ejecutar_selenium.py               # chrome y firefox
    python scripts/ejecutar_selenium.py chrome
"""
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CARPETA = RAIZ / 'docs' / 'resultados' / 'selenium'
NAVEGADORES = ('chrome', 'firefox')
# Línea de -v 2 con docstring: «CP-SEL-001 CU-01 ... ... ok» (o FAIL, ERROR, skipped '...').
RESULTADO = re.compile(r'^(CP-SEL-\d{3})\s+(.*?) \.\.\. (ok|FAIL|ERROR|skipped .*|expected failure|unexpected success)$')


def ejecutar(navegador):
    entorno = {**os.environ, 'SGR_NAVEGADOR': navegador, 'PYTHONIOENCODING': 'utf-8'}
    inicio = time.perf_counter()
    proceso = subprocess.run(
        [sys.executable, 'manage.py', 'test', '--tag', 'selenium', '-v', '2', '--noinput'],
        cwd=RAIZ, env=entorno, capture_output=True, text=True, encoding='utf-8', errors='replace',
    )
    duracion = time.perf_counter() - inicio
    salida = proceso.stdout + proceso.stderr
    casos = []
    for linea in salida.splitlines():
        encontrado = RESULTADO.match(linea.strip())
        if encontrado:
            codigo, descripcion, estado = encontrado.groups()
            casos.append({'codigo': codigo, 'descripcion': descripcion, 'estado': estado})
    saltada = re.search(r"skipped '([^']*Selenium no ejecutadas[^']*)'", salida)
    ran = re.search(r'Ran (\d+) tests? in ([\d.]+)s', salida)
    version = CARPETA / navegador / 'navegador.txt'
    return {
        'navegador': navegador, 'casos': sorted(casos, key=lambda caso: caso['codigo']),
        'ejecutado': bool(casos) and not saltada, 'motivo': saltada.group(1) if saltada else '',
        'segundos_suite': float(ran.group(2)) if ran else None, 'segundos_total': duracion, 'codigo_salida': proceso.returncode,
        'version': version.read_text(encoding='utf-8').strip() if version.exists() and casos else '',
    }


def estado_legible(estado):
    return {'ok': 'Aprobado', 'FAIL': 'Fallido', 'ERROR': 'Error'}.get(estado, 'Saltado' if estado.startswith('skipped') else estado)


def escribir(resultados):
    lineas = [
        '# Resumen de las pruebas Selenium',
        '',
        f'Generado por `scripts/ejecutar_selenium.py` el {datetime.now():%d-%m-%Y %H:%M}. Solo resultados reales de esta ejecución.',
        '',
        '| Navegador | Versión | Casos | Aprobados | Fallidos | Duración de la suite | Estado |',
        '| --- | --- | --- | --- | --- | --- | --- |',
    ]
    for resultado in resultados:
        if not resultado['ejecutado']:
            lineas.append(f"| {resultado['navegador']} | - | - | - | - | - | No ejecutado: {resultado['motivo'] or 'sin resultados'} |")
            continue
        casos = resultado['casos']
        aprobados = sum(caso['estado'] == 'ok' for caso in casos)
        fallidos = sum(caso['estado'] in ('FAIL', 'ERROR') for caso in casos)
        duracion = f"{resultado['segundos_suite']:.1f} s".replace('.', ',') if resultado['segundos_suite'] is not None else '-'
        estado = 'OK' if resultado['codigo_salida'] == 0 and not fallidos else 'Con fallas'
        lineas.append(f"| {resultado['navegador']} | {resultado['version'] or '-'} | {len(casos)} | {aprobados} | {fallidos} | {duracion} | {estado} |")
    for resultado in resultados:
        if not resultado['ejecutado']:
            continue
        lineas += ['', f"## {resultado['navegador'].capitalize()}", '', '| Caso | Descripción | Resultado | Capturas |', '| --- | --- | --- | --- |']
        for caso in resultado['casos']:
            capturas = sorted((CARPETA / resultado['navegador']).glob(f"{caso['codigo']}_*.png"))
            enlaces = ', '.join(f'[{captura.stem}]({resultado["navegador"]}/{captura.name})' for captura in capturas) or '-'
            lineas.append(f"| {caso['codigo']} | {caso['descripcion']} | {estado_legible(caso['estado'])} | {enlaces} |")
    CARPETA.mkdir(parents=True, exist_ok=True)
    (CARPETA / 'resumen.md').write_text('\n'.join(lineas) + '\n', encoding='utf-8')


def main():
    pedidos = [nombre.lower() for nombre in sys.argv[1:]] or list(NAVEGADORES)
    resultados = []
    for navegador in pedidos:
        print(f'Ejecutando la suite Selenium en {navegador}...', flush=True)
        resultado = ejecutar(navegador)
        resultados.append(resultado)
        if resultado['ejecutado']:
            fallidos = sum(caso['estado'] in ('FAIL', 'ERROR') for caso in resultado['casos'])
            print(f"  {len(resultado['casos'])} casos, {fallidos} fallidos ({resultado['version']}).")
        else:
            print(f"  No ejecutado: {resultado['motivo'] or 'sin resultados'}")
    escribir(resultados)
    print(f'Resumen: {CARPETA / "resumen.md"}')
    return 0 if all(r['ejecutado'] and r['codigo_salida'] == 0 for r in resultados) else 1


if __name__ == '__main__':
    sys.exit(main())
