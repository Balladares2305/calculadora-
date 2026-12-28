"""Microservicio de Libros: catálogo y disponibilidad en SQLite propio."""

import json
import os
from urllib.parse import parse_qs, urlsplit

from comun import DATA_DIR, ManejadorJSON, conectar, fecha_actual, servir


BASE_DATOS = DATA_DIR / "libros.sqlite"


def inicializar():
    with conectar(BASE_DATOS) as conexion:
        conexion.execute(
            """CREATE TABLE IF NOT EXISTS libros (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL,
                autor TEXT NOT NULL DEFAULT '',
                isbn TEXT NOT NULL DEFAULT '',
                disponible INTEGER NOT NULL DEFAULT 1,
                creado_en TEXT NOT NULL
            )"""
        )


class LibrosAPI(ManejadorJSON):
    """Endpoints del catálogo y operaciones internas de reserva/devolución."""

    def do_GET(self):
        solicitud = urlsplit(self.path)
        ruta = solicitud.path.rstrip("/")
        if ruta == "/health":
            self.responder(200, {"servicio": "libros", "estado": "activo"})
            return
        if ruta == "/api/libros":
            disponibles = parse_qs(solicitud.query).get("disponibles") == ["true"]
            filtro = " WHERE disponible = 1" if disponibles else ""
            with conectar(BASE_DATOS) as conexion:
                filas = conexion.execute(
                    "SELECT id, titulo, autor, isbn, disponible, creado_en FROM libros"
                    + filtro + " ORDER BY id DESC"
                ).fetchall()
            respuesta = [dict(fila) for fila in filas]
            for libro in respuesta:
                libro["disponible"] = bool(libro["disponible"])
            self.responder(200, respuesta)
            return
        segmentos = ruta.split("/")
        if len(segmentos) in (4, 5) and segmentos[1:3] == ["api", "libros"]:
            try:
                libro_id = int(segmentos[3])
            except ValueError:
                self.responder(400, {"error": "El identificador debe ser numérico."})
                return
            if len(segmentos) == 5 and segmentos[4] != "disponibilidad":
                self.ruta_no_encontrada()
                return
            with conectar(BASE_DATOS) as conexion:
                libro = conexion.execute(
                    "SELECT id, titulo, autor, isbn, disponible, creado_en FROM libros WHERE id = ?",
                    (libro_id,),
                ).fetchone()
            if libro is None:
                self.responder(404, {"error": "Libro no encontrado."})
                return
            resultado = dict(libro)
            resultado["disponible"] = bool(resultado["disponible"])
            if len(segmentos) == 5:
                resultado = {"id": resultado["id"], "disponible": resultado["disponible"]}
            self.responder(200, resultado)
            return
        self.ruta_no_encontrada()

    def do_POST(self):
        ruta = urlsplit(self.path).path.rstrip("/")
        segmentos = ruta.split("/")
        if ruta == "/api/libros":
            try:
                datos = self.leer_json()
                titulo = datos.get("titulo", "")
                autor = datos.get("autor", "")
                isbn = datos.get("isbn", "")
            except (ValueError, json.JSONDecodeError) as error:
                self.responder(400, {"error": str(error)})
                return
            if not all(isinstance(valor, str) for valor in (titulo, autor, isbn)):
                self.responder(400, {"error": "Título, autor e ISBN deben ser texto."})
                return
            titulo, autor, isbn = titulo.strip(), autor.strip(), isbn.strip()
            if not titulo:
                self.responder(400, {"error": "El título del libro es obligatorio."})
                return
            with conectar(BASE_DATOS) as conexion:
                cursor = conexion.execute(
                    """INSERT INTO libros (titulo, autor, isbn, disponible, creado_en)
                    VALUES (?, ?, ?, 1, ?)""",
                    (titulo, autor, isbn, fecha_actual()),
                )
                libro = conexion.execute(
                    "SELECT id, titulo, autor, isbn, disponible, creado_en FROM libros WHERE id = ?",
                    (cursor.lastrowid,),
                ).fetchone()
            resultado = dict(libro)
            resultado["disponible"] = bool(resultado["disponible"])
            self.responder(201, resultado)
            return
        # Préstamos reserva/libera libros por HTTP y no accede a esta base de datos.
        if len(segmentos) == 5 and segmentos[1:3] == ["api", "libros"]:
            accion = segmentos[4]
            if accion not in ("reservas", "liberaciones"):
                self.ruta_no_encontrada()
                return
            try:
                libro_id = int(segmentos[3])
            except ValueError:
                self.responder(400, {"error": "El identificador debe ser numérico."})
                return
            nuevo_estado = 0 if accion == "reservas" else 1
            estado_requerido = 1 if accion == "reservas" else 0
            with conectar(BASE_DATOS) as conexion:
                cursor = conexion.execute(
                    "UPDATE libros SET disponible = ? WHERE id = ? AND disponible = ?",
                    (nuevo_estado, libro_id, estado_requerido),
                )
                libro = conexion.execute(
                    "SELECT id, titulo, disponible FROM libros WHERE id = ?", (libro_id,)
                ).fetchone()
            if libro is None:
                self.responder(404, {"error": "Libro no encontrado."})
            elif cursor.rowcount == 0 and accion == "reservas":
                self.responder(409, {"error": "El libro no está disponible."})
            else:
                self.responder(200, {
                    "id": libro["id"],
                    "titulo": libro["titulo"],
                    "disponible": bool(libro["disponible"]),
                })
            return
        self.ruta_no_encontrada()


def main():
    inicializar()
    servir(LibrosAPI, int(os.environ.get("LIBROS_PORT", "8002")))


if __name__ == "__main__":
    main()
