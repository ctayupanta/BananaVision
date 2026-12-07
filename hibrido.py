"""Fusión conservadora de detector ONNX y localización ORB de logos.

No se generan cajas a partir de colores. El respaldo por logo es una
*hipótesis de objeto* sin contorno físico certificado: requiere seguimiento
con cruce de línea y se muestra de forma distinta a una caja ONNX.
"""
from __future__ import annotations

from cajas import BoxVision, box_iou
from vision import resize_limit


def _inside(point, rect, pad=0.02):
    x, y = point
    rx, ry, rw, rh = rect
    return rx-pad*rw <= x <= rx+(1+pad)*rw and ry-pad*rh <= y <= ry+(1+pad)*rh


def _center(box):
    x,y,w,h = box
    return x+w/2.0, y+h/2.0


class HybridVision(BoxVision):
    """Detección ONNX + clasificación de crops + rescate ORB global.

    Cada caja ONNX es la fuente preferida. Un logo sin caja física asociada
    puede crear una detección de respaldo. El recuadro naranja es SOLO el logo.
    Varios logos que caen dentro de la misma caja ONNX se fusionan sin sumar
    cajas adicionales.
    """
    def __init__(self, recognizer, detector, logo_every=2, rescue_enabled=True, **kwargs):
        super().__init__(recognizer, detector, **kwargs)
        self.logo_every = max(1, int(logo_every))
        self.rescue_enabled = bool(rescue_enabled)
        self._cycle = 0

    def detect(self, frame, roi=None, detail_frame=None):
        # BoxVision se encarga de ONNX, colores opcionales y clasificación
        # dentro de la caja (resolución alta).
        physical = super().detect(frame, roi, detail_frame=detail_frame)
        self._cycle += 1
        if self.recognizer.count() == 0 or self._cycle % self.logo_every:
            return physical

        original = detail_frame if detail_frame is not None else frame
        # Aumentar detalle frente al análisis de 640 px sin procesar los 1080p
        # completos, reduciendo trabajo ORB en Raspberry Pi 5.
        logo_input = resize_limit(original, max(960, frame.shape[1]))
        sx = frame.shape[1] / logo_input.shape[1]
        sy = frame.shape[0] / logo_input.shape[0]
        logos = self.recognizer.detect(logo_input, roi)
        parsed = []
        for logo in logos:
            if not logo.get('brand_id'):
                continue
            x,y,w,h = logo['bbox']
            bbox = [int(round(x*sx)), int(round(y*sy)),
                    max(1,int(round(w*sx))), max(1,int(round(h*sy)))]
            if bbox[2] < 7 or bbox[3] < 7:
                continue
            parsed.append((bbox,logo))

        assigned = {}  # índice de caja física -> logos en su interior
        unmatched = []
        for bbox, logo in parsed:
            cx, cy = _center(bbox)
            choices = []
            for i, box in enumerate(physical):
                x,y,w,h = box['bbox']
                if _inside((cx,cy),box['bbox'],pad=.04):
                    # Proximidad del centro normalizada por tamaño físico.
                    bx,by = _center(box['bbox'])
                    distance = abs(cx-bx)/max(1,w)+abs(cy-by)/max(1,h)
                    choices.append((distance,i))
            choices.sort()
            # Ante cajas ONNX superpuestas, NO atribuir arbitrariamente un logo.
            if choices and (len(choices) == 1 or choices[1][0]-choices[0][0]>.10):
                assigned.setdefault(choices[0][1],[]).append((bbox,logo))
            elif not choices:
                unmatched.append((bbox,logo))
            # Si está entre dos cajas, se ignora la atribución ambigua.

        for i, candidates in assigned.items():
            box = physical[i]
            # El mejor logo aporta el ancla para conservar un ID si ONNX
            # desaparece durante unos fotogramas.
            candidates.sort(key=lambda item:item[1].get('inliers',0),reverse=True)
            (bb, best) = candidates[0]
            box['logo_bbox'] = bb
            ids = {d['brand_id'] for _, d in candidates}
            if len(ids) == 1:
                # No sobrescribir una marca de crop válida con una contradictoria.
                if not box.get('brand_id'):
                    box['brand_id'] = best['brand_id']
                    box['brand'] = best.get('brand',best['brand_id'])
            else:
                box['logo_ambiguo'] = True
                box.pop('logo_bbox',None)
                # No convertir varias marcas en falsas cajas.

        if not self.rescue_enabled:
            return physical
        fallback = []
        for bbox,logo in sorted(unmatched,key=lambda pair:pair[1].get('inliers',0),reverse=True):
            candidate = {
                'bbox': bbox,
                'logo_bbox': bbox,
                'brand_id': logo['brand_id'],
                'brand': logo.get('brand',logo['brand_id']),
                'confidence': min(.99, .55+float(logo.get('inliers',8))*.012),
                'source': 'logo_respaldo',
                'tipo': 'indicio_logo',
            }
            # El mismo logo registrado en varias fotos puede producir varios
            # recuadros casi iguales: unir SOLO si se superponen claramente.
            if any(candidate['brand_id']==prev['brand_id'] and
                   box_iou(candidate['bbox'],prev['bbox'])>.42 for prev in fallback):
                continue
            fallback.append(candidate)
        return physical + fallback
