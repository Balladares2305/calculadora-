"""Utilidades comunes HTTP y SQLite para los microservicios."""

import json
import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


DATA_DIR = Path(__file__).resolve().parent.parent / "datos"


def conectar(ruta_db):
    """Crea una conexión independiente y devuelve filas accesibles por nombre."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conexion = sqlite3.connect(ruta_db)
    conexion.row_factory = sqlite3.Row
    return conexion


def fecha_actual():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ManejadorJSON(BaseHTTPRequestHandler):
    """Centraliza el formato JSON y permite llamadas desde el frontend local."""

    def responder(self, codigo, contenido):
        cuerpo = json.dumps(contenido, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(cuerpo)

    def leer_json(self):
        longitud = int(self.headers.get("Content-Length", "0"))
        if longitud <= 0:
            raise ValueError("El cuerpo JSON es obligatorio.")
        datos = json.loads(self.rfile.read(longitud))
        if not isinstance(datos, dict):
            raise ValueError("El cuerpo debe ser un objeto JSON.")
        return datos

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def ruta_no_encontrada(self):
        self.responder(404, {"error": "Ruta no encontrada."})

    def log_message(self, formato, *args):
        print("%s - %s" % (self.address_string(), formato % args))


def servir(manejador, puerto):
    servidor = ThreadingHTTPServer(("127.0.0.1", puerto), manejador)
    print("API disponible en http://127.0.0.1:%s" % puerto, flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
