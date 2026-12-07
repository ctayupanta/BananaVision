"""Motor de detección visual de referencias planas: ORB + RANSAC.

Sin TensorFlow/PyTorch, sin entrenamiento. Las coincidencias se localizan
sobre el logo / la zona fotografiada, no sobre toda la caja física.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import threading
from typing import Sequence

import cv2
import numpy as np


@dataclass
class Reference:
    ref_id: str
    brand_id: str
    brand: str
    width: int
    height: int
    keypoints: Sequence[cv2.KeyPoint]
    descriptors: np.ndarray


def resize_limit(image: np.ndarray, limit: int) -> np.ndarray:
    height, width = image.shape[:2]
    scale = min(1.0, limit / max(height, width))
    if scale >= 1:
        return image
    return cv2.resize(image, (max(1, round(width * scale)), max(1, round(height * scale))),
                      interpolation=cv2.INTER_AREA)


class BrandRecognizer:
    """Preparar las referencias una vez y comparar con cada fotograma."""

    def __init__(self, min_inliers: int = 9, min_ratio: float = 0.48):
        self.orb = cv2.ORB_create(nfeatures=1800, scaleFactor=1.2,
                                  edgeThreshold=16, patchSize=31, fastThreshold=12)
        self.matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
        self.min_inliers = min_inliers
        self.min_ratio = min_ratio
        self._references: list[Reference] = []
        self._lock = threading.RLock()
        self._compute_lock = threading.RLock()

    def prepare(self, image: np.ndarray, ref_id: str = '', brand_id: str = '',
                brand: str = '') -> Reference:
        image = resize_limit(image, 900)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
        with self._compute_lock:
            keypoints, des = self.orb.detectAndCompute(gray, None)
        if des is None or len(keypoints) < 14:
            raise ValueError('La imagen tiene muy pocos detalles visuales. Usa una foto nítida del texto/logotipo impreso, no un logo demasiado simple sobre fondo blanco.')
        h, w = gray.shape[:2]
        return Reference(ref_id, brand_id, brand, w, h, keypoints, des)

    def replace(self, references: list[Reference]) -> None:
        with self._lock:
            self._references = list(references)

    def count(self) -> int:
        with self._lock:
            return len(self._references)

    def detect(self, frame: np.ndarray, roi: list[float] | None = None) -> list[dict]:
        """Detección sincronizada entre streaming y pruebas/subidas."""
        with self._compute_lock:
            return self._detect_internal(frame, roi)

    def classify_box(self, image: np.ndarray) -> dict | None:
        """Identifica la marca combinando evidencia de varias fotos registradas.

        No decide si existe una caja: solo clasifica un recorte dado por el
        detector físico. Las fotos se agrupan por `brand_id`, y el mejor
        resultado de cada foto se combina sin tratar dos logos como dos cajas.
        Para evitar falsos positivos exige coherencia geométrica (RANSAC).
        """
        if image is None or image.size == 0:
            return None
        image = resize_limit(image, 1100)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
        with self._compute_lock:
            keypoints, des = self.orb.detectAndCompute(gray, None)
            if des is None or len(keypoints) < 10:
                return None
            with self._lock:
                references = tuple(self._references)
            scores: dict[str, list[tuple[int, str]]] = {}
            names: dict[str, str] = {}
            for ref in references:
                if not ref.brand_id:
                    continue
                try:
                    pairs = self.matcher.knnMatch(ref.descriptors, des, k=2)
                except cv2.error:
                    continue
                good = [a for pair in pairs if len(pair) == 2
                        for a, b in [pair] if a.distance < .76 * b.distance and a.distance <= 78]
                if len(good) < 6:
                    continue
                src = np.float32([ref.keypoints[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
                dst = np.float32([keypoints[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
                if len(np.unique(src.reshape(-1, 2), axis=0)) < 5 or len(np.unique(dst.reshape(-1, 2), axis=0)) < 5:
                    continue
                try:
                    _, mask = cv2.findHomography(src, dst, cv2.RANSAC, 4.0)
                except cv2.error:
                    continue
                if mask is None:
                    continue
                inliers = int(np.count_nonzero(mask))
                if inliers < 6 or inliers / len(good) < .52:
                    continue
                # Cada referencia aporta una evidencia INDEPENDIENTE.
                # No concatenar puntos de escenas distintas para homografía.
                scores.setdefault(ref.brand_id, []).append((inliers, ref.ref_id))
                names[ref.brand_id] = ref.brand
            candidates = []
            for brand_id, evidence in scores.items():
                evidence.sort(reverse=True)
                best = evidence[0][0]
                second = evidence[1][0] if len(evidence) > 1 else 0
                # Una foto requiere al menos 9 inliers; dos fotos coherentes
                # admiten 6+6 (distintos puntos de vista de una misma marca).
                if best < 9 and not (best >= 6 and second >= 6):
                    continue
                combined = best + .45 * second
                candidates.append((combined, brand_id, best, len(evidence)))
            if not candidates:
                return None
            candidates.sort(reverse=True)
            winner = candidates[0]
            if len(candidates) > 1 and winner[0] < candidates[1][0] * 1.25 + 2.0:
                return None  # marca ambigua: nunca inventar un logo_id
            return {'brand_id': winner[1], 'brand': names[winner[1]],
                    'inliers': winner[2], 'reference_votes': winner[3]}

    def _detect_internal(self, frame: np.ndarray, roi: list[float] | None = None) -> list[dict]:
        """Detecta una región por referencia; devuelve polígonos y marcas.

        `roi`: [x,y,w,h] normalizado en el fotograma; útil para excluir el fondo.
        """
        H, W = frame.shape[:2]
        if roi:
            x = max(0, min(W - 1, round(roi[0] * W)))
            y = max(0, min(H - 1, round(roi[1] * H)))
            right = max(x + 1, min(W, round((roi[0] + roi[2]) * W)))
            bottom = max(y + 1, min(H, round((roi[1] + roi[3]) * H)))
            region = frame[y:bottom, x:right]
        else:
            x = y = 0
            region = frame
        gray = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY)
        keypoints, des = self.orb.detectAndCompute(gray, None)
        if des is None or len(keypoints) < 12:
            return []
        rh, rw = region.shape[:2]
        with self._lock:
            references = tuple(self._references)
        candidates = []
        for ref in references:
            try:
                pairs = self.matcher.knnMatch(ref.descriptors, des, k=2)
            except cv2.error:
                continue
            good = [a for pair in pairs if len(pair) == 2
                    for a, b in [pair] if a.distance < 0.77 * b.distance and a.distance <= 80]
            if len(good) < self.min_inliers:
                continue
            src = np.float32([ref.keypoints[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
            dst = np.float32([keypoints[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
            if len(np.unique(src.reshape(-1, 2), axis=0)) < 4:
                continue
            try:
                homography, inlier_mask = cv2.findHomography(src, dst, cv2.RANSAC, 4.0)
            except cv2.error:
                continue
            if homography is None or inlier_mask is None or not np.isfinite(homography).all():
                continue
            inliers = int(np.count_nonzero(inlier_mask))
            if inliers < self.min_inliers or inliers / len(good) < self.min_ratio:
                continue
            corners = np.float32([[0, 0], [ref.width, 0],
                                  [ref.width, ref.height], [0, ref.height]]).reshape(-1, 1, 2)
            try:
                quad = cv2.perspectiveTransform(corners, homography).reshape(4, 2)
            except cv2.error:
                continue
            if not np.isfinite(quad).all():
                continue
            # Geometría absurda => rechazar aunque el ajuste RANSAC parezca bueno.
            area = abs(cv2.contourArea(quad.astype(np.float32)))
            if area < max(350, rw * rh * 0.0005) or area > rw * rh * 0.95:
                continue
            if not cv2.isContourConvex(quad.astype(np.float32)):
                continue
            if (quad[:, 0].min() < -0.10 * rw or quad[:, 0].max() > 1.10 * rw or
                    quad[:, 1].min() < -0.10 * rh or quad[:, 1].max() > 1.10 * rh):
                continue
            side_lengths = np.linalg.norm(quad - np.roll(quad, 1, axis=0), axis=1)
            if side_lengths.min() < 10 or side_lengths.max() / side_lengths.min() > 22:
                continue
            quad[:, 0] += x
            quad[:, 1] += y
            bx, by, bw, bh = cv2.boundingRect(quad.astype(np.float32))
            candidates.append({
                'brand': ref.brand, 'brand_id': ref.brand_id,
                'reference_id': ref.ref_id, 'inliers': inliers,
                'good_matches': len(good),
                'polygon': [[round(float(a), 1), round(float(b), 1)] for a, b in quad],
                'bbox': [int(bx), int(by), int(bw), int(bh)],
                '_score': inliers + min(len(good), 80) * 0.03,
            })
        # Si varias referencias encuentran la misma zona, conservar la mejor.
        candidates.sort(key=lambda item: item['_score'], reverse=True)
        results = []
        for c in candidates:
            if all(_iou(c['bbox'], existing['bbox']) < 0.35 for existing in results):
                c.pop('_score', None)
                results.append(c)
        return results[:12]


def _iou(a: list[int], b: list[int]) -> float:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    left, top = max(ax, bx), max(ay, by)
    right, bottom = min(ax + aw, bx + bw), min(ay + ah, by + bh)
    inter = max(0, right - left) * max(0, bottom - top)
    return inter / (aw * ah + bw * bh - inter + 1e-9)


def annotate(frame: np.ndarray, matches: list[dict], roi: list[float] | None = None) -> np.ndarray:
    canvas = frame.copy()
    h, w = canvas.shape[:2]
    if roi:
        x, y, rw, rh = roi
        p1, p2 = (round(x * w), round(y * h)), (round((x + rw) * w), round((y + rh) * h))
        cv2.rectangle(canvas, p1, p2, (45, 205, 220), 2)
    for match in matches:
        corners = np.array(match['polygon'], dtype=np.int32).reshape(-1, 1, 2)
        cv2.polylines(canvas, [corners], True, (58, 203, 94), 3, cv2.LINE_AA)
        x, y, bw, bh = match['bbox']
        label = f"{match['brand']}  ({match['inliers']} puntos)"
        scale = 0.55
        tw, th = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)[0]
        tx, ty = max(0, min(w - tw - 12, x)), max(th + 10, y - 8)
        cv2.rectangle(canvas, (tx, ty - th - 9), (tx + tw + 12, ty + 5), (35, 77, 27), -1)
        cv2.putText(canvas, label, (tx + 6, ty), cv2.FONT_HERSHEY_SIMPLEX, scale,
                    (255, 255, 255), 1, cv2.LINE_AA)
    return canvas
