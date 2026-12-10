# Prueba de carga con Locust

Simula personas usando el SGR al mismo tiempo: Profesionales (6 de cada 10), Delegados (3 de cada 10) y
Coordinación (1 de cada 10). Cada usuario virtual ingresa con su cuenta y recorre sus páginas solo leyendo (GET):
no crea, modifica ni borra datos. El detalle de las páginas está en `locustfile.py`.

Resultados e interpretación: `docs/PRUEBAS_DE_CARGA.md`. CSV de cada corrida: `docs/resultados/carga/`.

## Reglas de seguridad

- **Nunca contra el servidor de la evaluación (EC2).** Por defecto el locustfile solo acepta `localhost` o
  `127.0.0.1`; cualquier otro destino se detiene antes de enviar una sola petición. Otro servidor de pruebas exige
  `SGR_CARGA_PERMITIR_REMOTO=1` y como máximo 10 usuarios.
- **Las credenciales van solo en variables de entorno**, nunca en el código, en un archivo del repositorio ni en la
  documentación.
- Los datos de volumen se crean en una **base separada** (`SQLITE_PATH`) con `cargar_volumen`, que se niega a
  ejecutarse con `DEBUG=False` salvo con `--confirmar-servidor`, no toca cuentas existentes y deja las cuentas nuevas
  con una contraseña aleatoria que no se imprime.

## Pasos (Windows, Git Bash; en Linux es igual con `.venv/bin/`)

1. Instala las herramientas de desarrollo: `pip install -r requirements-dev.txt`.
2. Prepara una base aparte, con sus archivos fuera del repositorio:

   ```bash
   export SECRET_KEY=clave-solo-para-pruebas DB_ENGINE=sqlite DEBUG=True ALLOWED_HOSTS=localhost,127.0.0.1
   export SQLITE_PATH=/ruta/temporal/carga.sqlite3 MEDIA_ROOT=/ruta/temporal/media_carga
   python manage.py migrate
   python manage.py seed_demo
   python manage.py cargar_volumen            # --funcionarios 10 --actividades 60 por defecto
   ```

3. Asigna una clave a las tres cuentas que usará Locust (pregunta la clave sin mostrarla):

   ```bash
   python manage.py changepassword carga.pro.centro.1
   python manage.py changepassword carga.del.centro
   python manage.py changepassword carga.coord
   ```

4. Levanta el servidor con `DEBUG=False`, como en producción: `DEBUG=False python manage.py runserver 127.0.0.1:8765 --noreload`.
5. En otra terminal, define las credenciales (sin dejarlas en el historial, por ejemplo con `read -s`):

   ```bash
   read -s -p "Clave de las cuentas de carga: " CLAVE; echo
   export SGR_CARGA_USUARIO_PROFESIONAL=carga.pro.centro.1 SGR_CARGA_CLAVE_PROFESIONAL="$CLAVE"
   export SGR_CARGA_USUARIO_DELEGADO=carga.del.centro     SGR_CARGA_CLAVE_DELEGADO="$CLAVE"
   export SGR_CARGA_USUARIO_COORDINADOR=carga.coord       SGR_CARGA_CLAVE_COORDINADOR="$CLAVE"
   ```

6. Ejecuta las tres corridas de 2 minutos (10, 25 y 50 usuarios, 5 nuevos por segundo):

   ```bash
   for u in 10 25 50; do
     locust -f pruebas_carga/locustfile.py --headless -u $u -r 5 -t 2m --host http://127.0.0.1:8765 \
       --csv docs/resultados/carga/usuarios_$u --only-summary
   done
   ```

7. Al terminar, borra los datos de volumen: `python manage.py cargar_volumen --borrar` (o elimina la base temporal).

Sin `--headless`, Locust abre su interfaz web en http://localhost:8089 para ver los gráficos en vivo.
