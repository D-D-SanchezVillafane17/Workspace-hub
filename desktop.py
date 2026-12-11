"""Lanzador de escritorio: uvicorn en segundo plano + ventana pywebview."""
from __future__ import annotations

import socket
import sys
import threading
import time
import urllib.request

import uvicorn
import webview

from app.main import app


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_health(port: int, timeout: float = 30.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1) as r:
                if r.status == 200:
                    return True
        except OSError:
            pass
        time.sleep(0.2)
    return False


def main() -> None:
    port = free_port()
    threading.Thread(
        target=uvicorn.run,
        args=(app,),
        kwargs={"host": "127.0.0.1", "port": port, "log_config": None},
        daemon=True,
    ).start()
    if not wait_health(port):
        sys.exit("El servidor no respondió en /api/health")
    webview.create_window("Workspace Hub", f"http://127.0.0.1:{port}", width=1360, height=860)
    webview.start()


if __name__ == "__main__":
    main()
