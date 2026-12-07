"""Capturas originales de la cámara, locales, sin anotaciones ni envíos."""
from __future__ import annotations
from datetime import datetime
from pathlib import Path
import os
import re
from uuid import uuid4

import cv2
import numpy as np


def guardar_foto_cajas(root: Path, frame: np.ndarray) -> Path:
    """Guarda un JPG completo para posterior etiquetado; NO entrena ONNX."""
    if frame is None or not isinstance(frame, np.ndarray) or frame.ndim != 3 or frame.size == 0:
        raise ValueError('No hay fotograma disponible para guardar.')
    dest = Path(root) / 'dataset_entrada'
    dest.mkdir(parents=True, exist_ok=True, mode=0o700)
    name = f"cajas_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}_{uuid4().hex[:6]}.jpg"
    output = dest / name
    ok, buf = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 94])
    if not ok:
        raise RuntimeError('No se pudo codificar la imagen de la cámara.')
    # Creación exclusiva para evitar sobrescribir accidentalmente capturas.
    fd = os.open(str(output), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, 'wb') as file:
        file.write(buf.tobytes())
    return output


def recortar_fotograma(frame: np.ndarray, cuadro: tuple[int, int, int, int],
                       vista: tuple[int, int]) -> np.ndarray:
    """Convierte una selección de Tk (tamaño de vista) a píxeles de cámara."""
    if frame is None or frame.ndim != 3:
        raise ValueError('Fotograma inválido.')
    vh, vw = frame.shape[:2]
    visw, vish = vista
    if visw <= 0 or vish <= 0:
        raise ValueError('Dimensiones de vista inválidas.')
    ax, ay, bx, by = cuadro
    x1 = max(0, min(vw, round(min(ax, bx) * vw / visw)))
    y1 = max(0, min(vh, round(min(ay, by) * vh / vish)))
    x2 = max(0, min(vw, round(max(ax, bx) * vw / visw)))
    y2 = max(0, min(vh, round(max(ay, by) * vh / vish)))
    if x2 - x1 < 70 or y2 - y1 < 70:
        raise ValueError('Amplía la selección: mínimo 70 × 70 píxeles reales.')
    return frame[y1:y2, x1:x2].copy()


def leer_resoluciones_v4l2(indice: int, runner=None) -> tuple[list[tuple[int,int]], str]:
    """Devuelve SOLO tamaños declarados por v4l2-ctl; si falla, lista vacía.

    No abre la webcam ni interrumpe el flujo en vivo. Linux /dev/videoN.
    """
    import subprocess
    if not isinstance(indice, int) or not 0 <= indice <= 20:
        return [], 'Índice USB inválido.'
    if runner is None:
        runner = subprocess.run
    try:
        proc = runner(['v4l2-ctl', f'--device=/dev/video{indice}', '--list-formats-ext'],
                      capture_output=True, text=True, timeout=6, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return [], f'No se pudo consultar v4l2-ctl: {exc}'
    if proc.returncode != 0:
        return [], f'No se pudieron leer los modos de /dev/video{indice}: {(proc.stderr or "dispositivo no disponible")[:130]}'
    matches = re.findall(r'Size:\s*Discrete\s+(\d+)\s*x\s*(\d+)', proc.stdout, re.I)
    sizes = {(int(w), int(h)) for w, h in matches if 320 <= int(w) <= 3840 and 240 <= int(h) <= 2160}
    if not sizes:
        return [], 'La webcam no reportó resoluciones discretas; comprueba v4l2-ctl.'
    return sorted(sizes, key=lambda xy: (xy[0] * xy[1], xy[0]), reverse=True), 'Modos reales reportados por la cámara USB.'
