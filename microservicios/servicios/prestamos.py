"""Microservicio de Préstamos con base independiente e integración HTTP."""

import json
import os
import sqlite3
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from comun import DATA_DIR, ManejadorJSON, conectar, fecha_actual, servir


BASE_DATOS = DATA_DIR / "prestamos.sqlite"
USUARIOS_URL = os.environ.get("USUARIOS_URL", "http://127.0.0.1:8001")
LIBROS_URL = os.environ.get("LIBROS_URL", "http://127.0.0.1:8002")


def inicializar():
    with conectar(BASE_DATOS) as conexion:
        conexion.execute(
            """CREATE TABLE IF NOT EXISTS prestamos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario_id INTEGER NOT NULL,
                usuario_nombre TEXT NOT NULL,
                libro_id INTEGER NOT NULL,
                libro_titulo TEXT NOT NULL,
                fecha_prestamo TEXT NOT NULL,
                estado TEXT NOT NULL DEFAULT 'activo'
            )"""
        )


def solicitud_servicio(url, metodo="GET"):
    """Consulta una API hermana y conserva el código HTTP del servicio remoto."""
    solicitud = urllib.request.Request(
        url,
        data=b"{}" if metodo == "POST" else None,
        headers={"Content-Type": "application/json"},
        method=metodo,
    )
    try:
        with urllib.request.urlopen(solicitud, timeout=3) as respuesta:
            return respuesta.status, json.loads(respuesta.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        try:
            datos = json.loads(error.read().decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            datos = {"error": "El servicio remoto rechazó la solicitud."}
        return error.code, datos
    except urllib.error.URLError as error:
        raise ConnectionError("No fue posible comunicarse con un microservicio.") from error


class PrestamosAPI(ManejadorJSON):
    """Valida usuario y libro mediante sus APIs antes de registrar el préstamo."""

    def do_GET(self):
        ruta = urlsplit(self.path).path.rstrip("/")
        if ruta == "/health":
            self.responder(200, {"servicio": "prestamos", "estado": "activo"})
            return
        if ruta == "/api/prestamos":
            with conectar(BASE_DATOS) as conexion:
                filas = conexion.execute(
                    """SELECT id, usuario_id, usuario_nombre, libro_id, libro_titulo,
                    fecha_prestamo, estado FROM prestamos ORDER BY id DESC"""
                ).fetchall()
            self.responder(200, [dict(fila) for fila in filas])
            return
        self.ruta_no_encontrada()

    def do_POST(self):
        ruta = urlsplit(self.path).path.rstrip("/")
        if ruta == "/api/prestamos":
            self.registrar_prestamo()
            return
        segmentos = ruta.split("/")
        if len(segmentos) == 4 and segmentos[1:3] == ["api", "prestamos"]:
            try:
                prestamo_id = int(segmentos[3])
            except ValueError:
                self.responder(400, {"error": "El identificador debe ser numérico."})
                return
            self.registrar_devolucion(prestamo_id)
            return
        self.ruta_no_encontrada()

    def registrar_prestamo(self):
        try:
            datos = self.leer_json()
            usuario_id = int(datos.get("usuario_id"))
            libro_id = int(datos.get("libro_id"))
        except (ValueError, TypeError, json.JSONDecodeError):
            self.responder(400, {"error": "Se requieren usuario_id y libro_id numéricos."})
            return

        # La identidad del usuario se valida por la API de Usuarios, no por su base.
        try:
            estado, usuario = solicitud_servicio(
                "%s/api/usuarios/%s" % (USUARIOS_URL, usuario_id)
            )
        except ConnectionError as error:
            self.responder(503, {"error": str(error)})
            return
        if estado == 404:
            self.responder(422, {"error": "El usuario indicado no existe."})
            return
        if estado != 200:
            self.responder(503, {"error": "No se pudo validar el usuario."})
            return

        # La API de Libros realiza una reserva atómica para evitar préstamos duplicados.
        try:
            estado, libro = solicitud_servicio(
                "%s/api/libros/%s/reservas" % (LIBROS_URL, libro_id), "POST"
            )
        except ConnectionError as error:
            self.responder(503, {"error": str(error)})
            return
        if estado == 404:
            self.responder(422, {"error": "El libro indicado no existe."})
            return
        if estado == 409:
            self.responder(409, {"error": "El libro no está disponible."})
            return
        if estado != 200:
            self.responder(503, {"error": "No se pudo reservar el libro."})
            return

        try:
            with conectar(BASE_DATOS) as conexion:
                cursor = conexion.execute(
                    """INSERT INTO prestamos
                    (usuario_id, usuario_nombre, libro_id, libro_titulo, fecha_prestamo, estado)
                    VALUES (?, ?, ?, ?, ?, 'activo')""",
                    (usuario_id, usuario["nombre"], libro_id, libro["titulo"], fecha_actual()),
                )
                prestamo = conexion.execute(
                    """SELECT id, usuario_id, usuario_nombre, libro_id, libro_titulo,
                    fecha_prestamo, estado FROM prestamos WHERE id = ?""",
                    (cursor.lastrowid,),
                ).fetchone()
        except sqlite3.Error as error:
            # Si falla la persistencia local, se intenta liberar la reserva remota.
            try:
                solicitud_servicio(
                    "%s/api/libros/%s/liberaciones" % (LIBROS_URL, libro_id), "POST"
                )
            except ConnectionError as error_reversion:
                print("No se pudo revertir la reserva del libro: %s" % error_reversion)
            print("No se pudo guardar el préstamo: %s" % error)
            self.responder(500, {"error": "No se pudo guardar el préstamo."})
            return
        self.responder(201, dict(prestamo))

    def registrar_devolucion(self, prestamo_id):
        with conectar(BASE_DATOS) as conexion:
            prestamo = conexion.execute(
                "SELECT id, libro_id, estado FROM prestamos WHERE id = ?", (prestamo_id,)
            ).fetchone()
        if prestamo is None:
            self.responder(404, {"error": "Préstamo no encontrado."})
            return
        if prestamo["estado"] == "devuelto":
            self.responder(409, {"error": "El préstamo ya fue devuelto."})
            return
        try:
            estado, resultado = solicitud_servicio(
                "%s/api/libros/%s/liberaciones" % (LIBROS_URL, prestamo["libro_id"]),
                "POST",
            )
        except ConnectionError as error:
            self.responder(503, {"error": str(error)})
            return
        if estado != 200:
            self.responder(503, {"error": resultado.get("error", "No se pudo liberar el libro.")})
            return
        with conectar(BASE_DATOS) as conexion:
            conexion.execute(
                "UPDATE prestamos SET estado = 'devuelto' WHERE id = ? AND estado = 'activo'",
                (prestamo_id,),
            )
            actualizado = conexion.execute(
                """SELECT id, usuario_id, usuario_nombre, libro_id, libro_titulo,
                fecha_prestamo, estado FROM prestamos WHERE id = ?""",
                (prestamo_id,),
            ).fetchone()
        self.responder(200, dict(actualizado))


def main():
    inicializar()
    servir(PrestamosAPI, int(os.environ.get("PRESTAMOS_PORT", "8003")))


if __name__ == "__main__":
    main()
