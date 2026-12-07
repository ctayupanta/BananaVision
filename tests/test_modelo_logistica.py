import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2
import numpy as np
from cajas import YoloOnnxBoxDetector
from modelo_logistica import verificar_modelo_logistica, descargar_modelo

class FakeNet:
    def __init__(self, array):self.array=array
    def setInput(self,blob): self.blob=blob
    def forward(self):return self.array

class MultiClassesTests(unittest.TestCase):
    def getdetector(self, arr,verified=True):
        detector=YoloOnnxBoxDetector.__new__(YoloOnnxBoxDetector)
        detector.net=FakeNet(arr)
        detector.input_size=640
        detector.confidence=.48
        detector.modelo_logistica=verified
        return detector

    def test_multiclass_20_only_selects_cardboard_box_class_2(self):
        raw=np.zeros((1,24,3),np.float32)
        raw[0,0,:]=[180,410,560]
        raw[0,1,:]=[230,230,230]
        raw[0,2,:]=[105,105,105]
        raw[0,3,:]=[130,130,130]
        raw[0,6,:]=[.87,.91,.04]  # clase 2 carton, 2 detecciones
        raw[0,4,:]=[.91,0,.98]   # clase 0 codigo de barras: NO cuenta
        d=self.getdetector(raw).detect(np.zeros((640,640,3),np.uint8))
        self.assertEqual(len(d),2)
        self.assertEqual([round(x['confidence'],2) for x in d],[.91,.87])
        self.assertTrue(all(x['source']=='onnx' for x in d))

    def test_multiclass_Nx24_works(self):
        raw=np.zeros((1,2,24),np.float32)
        raw[0,:,0]=[130,470]
        raw[0,:,1]=320
        raw[0,:,2]=90
        raw[0,:,3]=140
        raw[0,:,6]=.8
        d=self.getdetector(raw).detect(np.zeros((640,640,3),np.uint8))
        self.assertEqual(len(d),2)

    def test_unknown_multiclass_model_is_not_assumed_safe(self):
        raw=np.zeros((1,24,2),np.float32)
        with self.assertRaisesRegex(RuntimeError,'multiclase'):
            self.getdetector(raw,False).detect(np.zeros((640,640,3),np.uint8))

    def test_fake_weights_are_not_accepted(self):
        with tempfile.TemporaryDirectory() as td:
            file=Path(td)/'cajas_logistica_demo.onnx'
            file.write_bytes(b'no es un modelo')
            self.assertFalse(verificar_modelo_logistica(file))

if __name__=='__main__': unittest.main()
