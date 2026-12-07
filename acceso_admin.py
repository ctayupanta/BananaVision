"""Protección por PIN del menú de administración (no sustituye seguridad del SO)."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from pathlib import Path

ITERATIONS = 260_000


def validar_pin(pin: str) -> None:
    if not isinstance(pin, str) or not pin.isascii() or not pin.isdecimal() or not 6 <= len(pin) <= 8:
        raise ValueError('El PIN debe tener entre 6 y 8 dígitos.')
    if len(set(pin)) == 1 or pin in ('123456', '1234567', '12345678', '87654321', '654321'):
        raise ValueError('Elige un PIN menos predecible.')


class AccesoAdmin:
    """El PIN no se guarda en claro. Bloqueo temporal tras intentos fallidos."""

    def __init__(self, directory: Path):
        self.path = Path(directory) / 'pin_admin.json'
        self._lock = threading.RLock()
        self._fallos = 0
        self._bloqueado_hasta = 0.0
        self._data = None
        if self.path.exists():
            self._data = json.loads(self.path.read_text(encoding='utf-8'))
            if not all(k in self._data for k in ('salt', 'digest', 'iteraciones')):
                raise ValueError('El archivo de PIN está incompleto.')

    @property
    def configurado(self) -> bool:
        return self._data is not None

    def segundos_bloqueo(self) -> int:
        return max(0, int(self._bloqueado_hasta - time.monotonic() + 0.999))

    def establecer(self, pin: str, *, reemplazar: bool = False):
        validar_pin(pin)
        with self._lock:
            if self.configurado and not reemplazar:
                raise PermissionError('El PIN ya está configurado. Verifica el anterior antes de cambiarlo.')
            salt = secrets.token_bytes(16)
            digest = hashlib.pbkdf2_hmac('sha256', pin.encode('ascii'), salt, ITERATIONS)
            data = {'version': 1, 'salt': salt.hex(), 'digest': digest.hex(), 'iteraciones': ITERATIONS}
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            temp = self.path.with_name(self.path.name + '.tmp')
            try:
                fd = os.open(temp, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
                with os.fdopen(fd, 'w', encoding='utf-8') as out:
                    json.dump(data, out, separators=(',', ':'))
                    out.flush()
                    os.fsync(out.fileno())
                os.replace(temp, self.path)
                os.chmod(self.path, 0o600)
                self._data = data
                self._fallos = 0
                self._bloqueado_hasta = 0.0
            finally:
                temp.unlink(missing_ok=True)

    def verificar(self, pin: str) -> bool:
        with self._lock:
            if not self.configurado:
                return False
            if self.segundos_bloqueo():
                return False
            data = self._data
            # Una verificación siempre implica PBKDF2; evitar comparaciones de hash en claro.
            salt = bytes.fromhex(data['salt'])
            expected = bytes.fromhex(data['digest'])
            calc = hashlib.pbkdf2_hmac('sha256', pin.encode('utf-8'), salt, int(data['iteraciones']))
            if hmac.compare_digest(calc, expected):
                self._fallos = 0
                return True
            self._fallos += 1
            if self._fallos >= 5:
                self._bloqueado_hasta = time.monotonic() + min(300, 30 * (2 ** min(3, (self._fallos - 5) // 5)))
            return False
