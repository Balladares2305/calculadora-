"""Inicia los tres microservicios y el frontend web."""

import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "frontend"
SERVICE_FILES = ("usuarios.py", "libros.py", "prestamos.py")


def wait_for_service(processes, url):
    """Espera a que un microservicio responda o informa si no pudo iniciar."""
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if any(process.poll() is not None for process in processes):
            raise RuntimeError("Un microservicio terminó antes de iniciar.")
        try:
            with urllib.request.urlopen(url, timeout=0.5) as response:
                if response.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.2)
    raise RuntimeError("Tiempo agotado esperando el servicio " + url)


def main():
    ports = {
        "USUARIOS_PORT": os.environ.get("USUARIOS_PORT", "8001"),
        "LIBROS_PORT": os.environ.get("LIBROS_PORT", "8002"),
        "PRESTAMOS_PORT": os.environ.get("PRESTAMOS_PORT", "8003"),
    }
    environment = os.environ.copy()
    environment.update(ports)
    environment["USUARIOS_URL"] = "http://127.0.0.1:" + ports["USUARIOS_PORT"]
    environment["LIBROS_URL"] = "http://127.0.0.1:" + ports["LIBROS_PORT"]
    processes = []
    frontend = None
    try:
        for file_name in SERVICE_FILES:
            processes.append(subprocess.Popen(
                [sys.executable, str(ROOT / "servicios" / file_name)],
                cwd=ROOT / "servicios",
                env=environment,
            ))
        for port in ports.values():
            wait_for_service(processes, "http://127.0.0.1:%s/health" % port)

        frontend_port = int(os.environ.get("FRONTEND_PORT", "5500"))
        handler = lambda *args, **kwargs: SimpleHTTPRequestHandler(
            *args, directory=str(FRONTEND), **kwargs
        )
        frontend = ThreadingHTTPServer(("127.0.0.1", frontend_port), handler)
        print("Aplicación web lista: http://127.0.0.1:%s" % frontend_port, flush=True)
        frontend.serve_forever()
    except KeyboardInterrupt:
        print("\nCerrando los microservicios.")
    finally:
        if frontend is not None:
            frontend.server_close()
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()
