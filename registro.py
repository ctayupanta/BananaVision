"""Fotos de referencia guardadas solo en almacenamiento local; ID elegido por cliente."""
from __future__ import annotations
import json
import os
from pathlib import Path
import re
import threading
from uuid import uuid4

import cv2
import numpy as np
from vision import resize_limit

LOGO_PATTERN = re.compile(r'[a-z0-9][a-z0-9_-]{1,39}')

class RegistroMarcas:
    def __init__(self, root, recognizer):
        self.root = Path(root)
        self.photos = self.root / 'referencias'
        self.photos.mkdir(parents=True, exist_ok=True)
        self.path = self.root / 'marcas.json'
        self.lock = threading.RLock()
        self.recognizer = recognizer
        self.marcas = json.loads(self.path.read_text(encoding='utf-8')) if self.path.exists() else []
        self.refresh()

    def _save(self):
        temp = self.path.with_suffix('.tmp')
        temp.write_text(json.dumps(self.marcas, ensure_ascii=False, indent=2), encoding='utf-8')
        os.replace(temp, self.path)

    def list(self):
        with self.lock:
            return json.loads(json.dumps(self.marcas))

    def refresh(self):
        with self.lock:
            refs = []
            for marca in self.marcas:
                for file in marca['fotos']:
                    img = cv2.imread(str(self.photos / (file['id'] + '.jpg')))
                    if img is None:
                        continue
                    try:
                        refs.append(self.recognizer.prepare(img, file['id'], marca['logo_id'], marca['nombre']))
                    except ValueError:
                        pass
            self.recognizer.replace(refs)

    def add_photo(self, nombre: str, logo_id: str, file: str):
        """Importa desde disco; conserva la validación del registro original."""
        path = Path(file)
        if path.suffix.lower() not in ('.jpg', '.jpeg', '.png', '.webp'):
            raise ValueError('Se permiten JPG, PNG y WEBP.')
        if not path.is_file() or path.stat().st_size > 12_000_000:
            raise ValueError('Archivo inexistente o superior a 12 MB.')
        data = np.fromfile(str(path), dtype=np.uint8)
        img = cv2.imdecode(data, cv2.IMREAD_COLOR)
        return self.add_frame(nombre, logo_id, img, fuente=path.name)

    def add_frame(self, nombre: str, logo_id: str, img, fuente='captura_webcam.jpg'):
        """Registra una región recortada directamente de CameraWorker, sin archivo temporal."""
        nombre, logo_id = nombre.strip(), logo_id.strip().lower()
        if not (1 <= len(nombre) <= 60):
            raise ValueError('Nombre de marca entre 1 y 60 caracteres.')
        if not LOGO_PATTERN.fullmatch(logo_id):
            raise ValueError('Logo ID: 2–40 caracteres, letras minúsculas, dígitos, guion o guion bajo.')
        if (img is None or not isinstance(img, np.ndarray) or img.ndim != 3
                or min(img.shape[:2]) < 70 or img.shape[0] * img.shape[1] > 14_000_000):
            raise ValueError('Imagen no válida o con resolución inadecuada.')
        img = resize_limit(np.ascontiguousarray(img), 1400)
        self.recognizer.prepare(img)  # Exige rasgos suficientes; si no, no almacenar.
        with self.lock:
            brand = next((b for b in self.marcas if b['logo_id'] == logo_id), None)
            if brand is None:
                if len(self.marcas) >= 30:
                    raise ValueError('Máximo 30 marcas por dispositivo.')
                brand = {'nombre': nombre, 'logo_id': logo_id, 'fotos': []}
                # Solo guardar en la estructura después de verificar límites.
                is_new = True
            else:
                is_new = False
                if brand['nombre'] != nombre:
                    raise ValueError('Ese identificador de logo pertenece a otra marca.')
            if len(brand['fotos']) >= 12 or sum(len(b['fotos']) for b in self.marcas) >= 80:
                raise ValueError('Límite alcanzado: 12 fotos por logo / 80 fotos en total.')
            ref_id = uuid4().hex
            ok, encoded = cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, 90])
            if not ok:
                raise ValueError('Error al codificar fotografía.')
            path = self.photos / (ref_id + '.jpg')
            try:
                with os.fdopen(os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'wb') as f:
                    f.write(encoded.tobytes())
                if is_new:
                    self.marcas.append(brand)
                brand['fotos'].append({'id': ref_id, 'archivo_original': fuente[:100]})
                self._save()
                self.refresh()
            except Exception:
                # No dejar archivos residuales si falla el registro.
                path.unlink(missing_ok=True)
                if is_new and brand in self.marcas:
                    self.marcas.remove(brand)
                else:
                    brand['fotos'] = [r for r in brand['fotos'] if r['id'] != ref_id]
                raise
        return logo_id

    def delete_brand(self, logo_id):
        with self.lock:
            brand = next((b for b in self.marcas if b['logo_id'] == logo_id), None)
            if not brand:
                return False
            self.marcas.remove(brand)
            for file in brand['fotos']:
                (self.photos / (file['id'] + '.jpg')).unlink(missing_ok=True)
            self._save()
            self.refresh()
            return True

    def delete_photo(self, logo_id: str, photo_id: str) -> bool:
        """Borra una sola referencia, conservando la marca y sus otros recortes."""
        with self.lock:
            brand = next((b for b in self.marcas if b['logo_id'] == logo_id), None)
            if brand is None or not any(ref['id'] == photo_id for ref in brand['fotos']):
                return False
            before = list(brand['fotos'])
            brand['fotos'] = [ref for ref in brand['fotos'] if ref['id'] != photo_id]
            try:
                self._save()
            except Exception:
                brand['fotos'] = before
                raise
            (self.photos / (photo_id + '.jpg')).unlink(missing_ok=True)
            self.refresh()
            return True
