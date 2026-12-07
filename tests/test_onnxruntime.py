from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cajas import YoloOnnxBoxDetector

class SessionFake:
    def __init__(self, path, sess_options=None, providers=None):
        self.path=path; self.providers=providers
        self.inputs=[SimpleNamespace(name='images', shape=[1,3,640,640])]
        self.outputs=[SimpleNamespace(name='output0')]
    def get_inputs(self): return self.inputs
    def get_outputs(self): return self.outputs
    def run(self, outputs, feed):
        assert outputs==['output0']
        assert feed['images'].shape==(1,3,640,640)
        assert feed['images'].dtype==np.float32
        raw=np.zeros((1,5,2), np.float32)
        raw[0,:,0]=[300,300,180,140,.91]
        raw[0,:,1]=[80,80,100,100,.05]
        return [raw]

class ORTFake:
    SessionOptions=staticmethod(lambda: SimpleNamespace(intra_op_num_threads=0,inter_op_num_threads=0))
    InferenceSession=SessionFake

class IntegrationTests(unittest.TestCase):
    def test_onnx_runtime_is_used_not_cv2_dnn(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'cajas.onnx';path.write_bytes(b'dummy')
            with patch.dict(sys.modules,{'onnxruntime':ORTFake()}):
                with patch('cv2.dnn.readNetFromONNX', side_effect=AssertionError('OpenCV DNN NO debe usarse')):
                    detector=YoloOnnxBoxDetector(str(path))
                    result=detector.detect(np.zeros((640,640,3),np.uint8))
            self.assertEqual(len(result),1)
            self.assertEqual(result[0]['source'],'onnx')
            self.assertEqual(result[0]['bbox'],[210,230,180,140])

    def test_clear_error_on_bad_input_shape(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'cajas.onnx';path.write_bytes(b'dummy')
            class InvalidSession(SessionFake):
                def __init__(self,*args,**kwargs):
                    super().__init__(*args,**kwargs)
                    self.inputs=[SimpleNamespace(name='input',shape=[1,640,640,3])]
            with patch.dict(sys.modules,{'onnxruntime':SimpleNamespace(SessionOptions=ORTFake.SessionOptions,InferenceSession=InvalidSession)}):
                with self.assertRaisesRegex(RuntimeError,'entrada'):
                    YoloOnnxBoxDetector(path)

if __name__=='__main__': unittest.main()
