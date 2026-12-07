#!/usr/bin/env python3
"""Comprobación LOCAL de un modelo ONNX sin iniciar cámara ni guardar conteos."""
from __future__ import annotations
import sys
import cv2
import numpy as np
from configuracion import ConfigStore, data_directory
from cajas import YoloOnnxBoxDetector

def main():
    cfg = ConfigStore(data_directory()).get()
    path = sys.argv[1] if len(sys.argv)>1 else cfg.get('modelo_cajas')
    if not path:
        raise SystemExit('Falta modelo: usa .venv/bin/python verificar_modelo.py /ruta/modelo.onnx')
    import onnxruntime as ort
    print('ONNX Runtime:', ort.__version__, 'Proveedores:', ort.get_available_providers())
    print('OpenCV:', cv2.__version__)
    engine = YoloOnnxBoxDetector(path, confidence=cfg.get('confianza_cajas', .48))
    print('Archivo:', path)
    print('Entrada:', engine.input_name, 'Tamaño:', engine.input_size)
    print('Salida:', engine.output_name)
    fake = np.full((640, 640, 3), 114, dtype=np.uint8)
    boxes = engine.detect(fake)
    print('Inferencia correcta. Detecciones en imagen vacía:', len(boxes))
    print('Esto comprueba carga/inferencia, NO precisión en la banda.')
if __name__ == '__main__':
    main()
