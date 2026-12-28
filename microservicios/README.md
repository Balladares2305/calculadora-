# Aplicación de préstamos con microservicios

Aplicación web académica con tres servicios REST independientes. Cada servicio tiene su propia base de datos SQLite y se comunica con los demás únicamente mediante HTTP.

## Requisitos y ejecución

Requiere Python 3.10 o superior. No utiliza dependencias externas.

Desde esta carpeta:

```bash
python run.py
```

Abre <http://localhost:5500>. Las bases se crean automáticamente en `datos/`. Detén el conjunto de servicios con `Ctrl+C`. Los puertos predeterminados son Usuarios `8001`, Libros `8002`, Préstamos `8003` y frontend `5500`; se pueden cambiar con las variables de entorno `USUARIOS_PORT`, `LIBROS_PORT`, `PRESTAMOS_PORT` y `FRONTEND_PORT`.

## Servicios y API

| Servicio | Puerto | Persistencia | Operaciones |
| --- | ---: | --- | --- |
| Usuarios | 8001 | `datos/usuarios.sqlite` | `POST /api/usuarios`, `GET /api/usuarios`, `GET /api/usuarios/{id}` |
| Libros | 8002 | `datos/libros.sqlite` | `POST /api/libros`, `GET /api/libros`, `GET /api/libros?disponibles=true`, `GET /api/libros/{id}/disponibilidad` |
| Préstamos | 8003 | `datos/prestamos.sqlite` | `POST /api/prestamos`, `GET /api/prestamos`, `POST /api/prestamos/{id}` (devolución) |

Ejemplos de creación:

```json
{ "nombre": "Ana Pérez", "correo": "ana@ejemplo.com" }
{ "titulo": "El principito", "autor": "Antoine de Saint-Exupéry", "isbn": "9780156012195" }
{ "usuario_id": 1, "libro_id": 1 }
```

Préstamos comprueba al usuario en la API de Usuarios y solicita a Libros una reserva atómica antes de insertar el préstamo. Las tablas solo almacenan identificadores y datos de referencia; no comparten base de datos. Si un servicio requerido no está disponible, la operación reporta el fallo en lugar de registrar un préstamo incompleto.

## Aportes por integrante

Reemplace los campos pendientes por los nombres de los integrantes y sus aportes reales.

| Integrante | Aporte |
| --- | --- |
| Pendiente de completar | Microservicio de Usuarios y persistencia |
| Pendiente de completar | Microservicio de Libros y disponibilidad |
| Pendiente de completar | Microservicio de Préstamos e integración entre servicios |
| Pendiente de completar | Frontend, pruebas y documentación |

## Repositorio compartido

[Balladares2305/calculadora-](https://github.com/Balladares2305/calculadora-)
