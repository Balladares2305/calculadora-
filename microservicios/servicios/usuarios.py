"""Microservicio de Usuarios: registro y consulta con base SQLite propia."""

import json
import os
import sqlite3
from urllib.parse import urlsplit

from comun import DATA_DIR, ManejadorJSON, conectar, fecha_actual, servir


BASE_DATOS = DATA_DIR / "usuarios.sqlite"


def inicializar():
    with conectar(BASE_DATOS) as conexion:
        conexion.execute(
            """CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                correo TEXT NOT NULL UNIQUE,
                creado_en TEXT NOT NULL
            )"""
        )


class UsuariosAPI(ManejadorJSON):
    """Endpoints GET /api/usuarios y POST /api/usuarios."""

    def do_GET(self):
        ruta = urlsplit(self.path).path.rstrip("/")
        if ruta == "/health":
            self.responder(200, {"servicio": "usuarios", "estado": "activo"})
            return
        if ruta == "/api/usuarios":
            with conectar(BASE_DATOS) as conexion:
                filas = conexion.execute(
                    "SELECT id, nombre, correo, creado_en FROM usuarios ORDER BY id DESC"
                ).fetchall()
            self.responder(200, [dict(fila) for fila in filas])
            return
        segmentos = ruta.split("/")
        if len(segmentos) == 4 and segmentos[1:3] == ["api", "usuarios"]:
            try:
                usuario_id = int(segmentos[3])
            except ValueError:
                self.responder(400, {"error": "El identificador debe ser numérico."})
                return
            with conectar(BASE_DATOS) as conexion:
                usuario = conexion.execute(
                    "SELECT id, nombre, correo, creado_en FROM usuarios WHERE id = ?",
                    (usuario_id,),
                ).fetchone()
            if usuario is None:
                self.responder(404, {"error": "Usuario no encontrado."})
            else:
                self.responder(200, dict(usuario))
            return
        self.ruta_no_encontrada()

    def do_POST(self):
        if urlsplit(self.path).path.rstrip("/") != "/api/usuarios":
            self.ruta_no_encontrada()
            return
        try:
            datos = self.leer_json()
            nombre = datos.get("nombre", "")
            correo = datos.get("correo", "")
        except (ValueError, json.JSONDecodeError) as error:
            self.responder(400, {"error": str(error)})
            return
        if not isinstance(nombre, str) or not isinstance(correo, str):
            self.responder(400, {"error": "Nombre y correo deben ser texto."})
            return
        nombre = nombre.strip()
        correo = correo.strip().lower()
        if not nombre or not correo or "@" not in correo:
            self.responder(400, {"error": "Nombre y correo válido son obligatorios."})
            return
        try:
            with conectar(BASE_DATOS) as conexion:
                cursor = conexion.execute(
                    "INSERT INTO usuarios (nombre, correo, creado_en) VALUES (?, ?, ?)",
                    (nombre, correo, fecha_actual()),
                )
                usuario = conexion.execute(
                    "SELECT id, nombre, correo, creado_en FROM usuarios WHERE id = ?",
                    (cursor.lastrowid,),
                ).fetchone()
        except sqlite3.IntegrityError:
            self.responder(409, {"error": "Ya existe un usuario con ese correo."})
            return
        self.responder(201, dict(usuario))


def main():
    inicializar()
    servir(UsuariosAPI, int(os.environ.get("USUARIOS_PORT", "8001")))


if __name__ == "__main__":
    main()
