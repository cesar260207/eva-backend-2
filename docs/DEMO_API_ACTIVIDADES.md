# Demostración API: Actividades

Mantenedores: Catálogo e Ítems medibles. Transacción: Registro de actividades.

## Pruebas realizadas en Swagger (ensayo en local)

| Paso | Endpoint | Resultado |
| --- | --- | --- |
| Sin token | GET /api/v1/catalogo/ | 401 |
| Crear catálogo | POST /api/v1/catalogo/ | 201 |
| Código duplicado | POST /api/v1/catalogo/ | 400 |
| Modificar catálogo | PUT /api/v1/catalogo/{id}/ | 200 |
| Consultar ítems | GET /api/v1/items/ | 200 |
| Ponderación sobre 100 % | POST /api/v1/items/ | 400 |
| Crear, modificar y borrar ítem | POST, PATCH, DELETE /api/v1/items/ | 201, 200, 200 |
| Registrar actividad (Profesional) | POST /api/v1/actividades/ | 201 |
| Teléfono inválido | POST /api/v1/actividades/ | 400 |
| Modificar actividad | PATCH /api/v1/actividades/{id}/ | 200 |
| Eliminar sin permiso (Profesional) | DELETE /api/v1/actividades/{id}/ | 403 |
| Eliminar con Administrador | DELETE /api/v1/actividades/{id}/ | 200 |

## Seguridad comprobada

- Todos los endpoints exigen token JWT (access dura 15 minutos).
- El Profesional no ve el nombre ni el teléfono del contacto; el Administrador sí.
- El Profesional no puede eliminar actividades (403).
