"""Evita dos procesos contadores simultáneos usando la misma carpeta de datos."""
from __future__ import annotations
import fcntl
import os
from pathlib import Path


class ContadorExclusivo:
    def __init__(self, directory):
        self.path = Path(directory) / 'contador_activo.lock'
        self.fd = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.fd = os.open(str(self.path), os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(self.fd)
            self.fd = None
            raise RuntimeError('Ya hay otro contador usando este dispositivo. '\
                               'Detén el servicio con «sudo systemctl stop bananavision» '\
                               'o cierra la otra ventana antes de abrir la aplicación.')
        return self

    def __exit__(self, _type, _value, _tb):
        if self.fd is not None:
            fcntl.flock(self.fd, fcntl.LOCK_UN)
            os.close(self.fd)
            self.fd = None
