"""Evidencia de color opcional para un bounding box YA encontrado por ONNX.

Solo diagnostica/valida candidatos: el color NO inventa cajas ni separa
objetos pegados. Usar en la zona ROI de la banda, no en toda la empacadora.
"""
from __future__ import annotations
import cv2
import numpy as np

PERMITIDOS = ('cafe', 'blanco', 'amarillo')
UMBRAL_MINIMO = .12   # Umbral deliberadamente moderado; calibrar con video.


def evaluar_colores(frame, bbox, seleccionados=PERMITIDOS):
    """Return dict(color_caja, color_fraccion, color_coincide, color_fracciones).

    La fraccion corresponde al area central del ROI de la CAJA, no a la
    probabilidad estadistica de que sea una caja. En baja iluminacion la
    estimacion puede fallar; por defecto no filtra.
    """
    if frame is None or frame.size == 0:
        return {'color_caja': 'indeterminado', 'color_fraccion': 0., 'color_coincide': False}
    h, w = frame.shape[:2]
    x, y, bw, bh = [float(v) for v in bbox]
    x0 = max(0, min(w, int(x + bw*.07)))
    y0 = max(0, min(h, int(y + bh*.07)))
    x1 = max(x0, min(w, int(x + bw*.93)))
    y1 = max(y0, min(h, int(y + bh*.93)))
    if x1-x0 < 10 or y1-y0 < 10:
        return {'color_caja': 'indeterminado', 'color_fraccion': 0., 'color_coincide': False}
    region=frame[y0:y1,x0:x1]
    if region.shape[1] > 96 or region.shape[0] > 96:
        region=cv2.resize(region, (96, 96), interpolation=cv2.INTER_AREA)
    hsv=cv2.cvtColor(region, cv2.COLOR_BGR2HSV)
    H=hsv[:,:,0]; S=hsv[:,:,1]; V=hsv[:,:,2]
    # Hue 0..179 en OpenCV. Rango amplio para cartón, amarillo y blanco;
    # blanco se define por saturación y luminosidad, no por hue.
    cafe=((H>=3)&(H<=23)&(S>=25)&(S<=220)&(V>=47)&(V<=245))
    blanco=(S<=95)&(V>=150)
    amarillo=(H>=18)&(H<=40)&(S>=48)&(V>=82)
    masks={'cafe':cafe,'blanco':blanco,'amarillo':amarillo}
    proportions={key:float(mask.mean()) for key,mask in masks.items()}
    primary=max(PERMITIDOS,key=lambda key: proportions[key])
    selected=[key for key in seleccionados if key in masks]
    strength=max((proportions[key] for key in selected),default=0.)
    return {'color_caja': primary if proportions[primary]>=.05 else 'indeterminado',
            'color_fraccion': round(strength,3),
            'color_coincide': bool(strength >= UMBRAL_MINIMO),
            'color_fracciones': {k:round(v,3) for k,v in proportions.items()}}
