import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import cv2
import numpy as np
from cajas import ContourBoxDetector, BoxVision, nms, YoloOnnxBoxDetector
from seguimiento_cajas import BoxLineCounter
from configuracion import validate_config
from eventos import nuevo_evento, payload_evento


def detection(centerx, centery=.48, logo='dole', w=120, h=120):
    return {'bbox':[round(centerx*1000-w/2),round(centery*600-h/2),w,h],
            'brand_id':logo,'brand':logo,'tipo':'caja','confidence':.9}


class BoxTests(unittest.TestCase):
    def test_two_close_boxes_same_brand_count_once_each(self):
        tracker=BoxLineCounter('vertical',.55,'positivo',min_hits=3)
        counted=[]
        # Cajas próximas en la MISMA imagen, ambas de marca Dole.
        for n in range(13):
            v=n*.045
            boxes=[detection(.21+v),detection(.40+v)]
            counted.extend(tracker.update(boxes,1000,600,now=5+n*.20))
        self.assertEqual(counted,['dole','dole'])
        self.assertEqual(tracker.total,2)
        self.assertEqual(len(tracker.tracks),2)

    def test_one_box_multiple_logos_one_event(self):
        class FakeDetector:
            def detect(self,frame,roi=None):
                return [{'bbox':[30,20,240,170],'confidence':.99,'tipo':'caja'}]
        class FakeRecognizer:
            def count(self):return 1
            def detect(self,crop):
                return [dict(brand_id='dole',brand='Dole',inliers=15),
                        dict(brand_id='dole',brand='Dole',inliers=13)]
        match=BoxVision(FakeRecognizer(),FakeDetector()).detect(np.zeros((280,360,3),np.uint8))
        self.assertEqual(len(match),1)
        self.assertEqual(match[0]['brand_id'],'dole')

    def test_unknown_logo_is_physical_box(self):
        tracker=BoxLineCounter('vertical',.5,'positivo',min_hits=2,count_unknown=True)
        events=[]
        for i,x in enumerate([.25,.32,.41,.48,.55,.60,.65,.70]):
            item=detection(x)
            del item['brand_id']
            events+=tracker.update([item],1000,600,now=i*.15)
        self.assertEqual(events,['sin_identificar'])
        self.assertEqual(set(payload_evento(nuevo_evento(events[0]))),
                         {'fecha','logo_id','cantidad_cajas'})

    def test_unknown_can_be_disallowed(self):
        tracker=BoxLineCounter('vertical',.5,'positivo',min_hits=2,count_unknown=False)
        events=[]
        for i,x in enumerate([.25,.32,.41,.48,.55,.60,.65,.70]):
            item=detection(x);item.pop('brand_id')
            events+=tracker.update([item],1000,600,now=i*.15)
        self.assertEqual(events,[])

    def test_reversed_direction_never_counts(self):
        tracker=BoxLineCounter('vertical',.5,'positivo',min_hits=2)
        events=[]
        for i,x in enumerate([.8,.7,.6,.53,.48,.4,.32,.20]):
            events+=tracker.update([detection(x)],1000,600,now=i*.15)
        self.assertEqual(events,[])

    def test_one_box_lost_one_frame_still_single_count(self):
        t=BoxLineCounter('vertical',.5,'positivo',min_hits=2,ttl=1.5)
        counted=[]
        for i,x in enumerate([.22,.29,.36,None,.46,.55,.61,.67,.70]):
            matches=[] if x is None else [detection(x)]
            counted+=t.update(matches,1000,600,now=2+i*.18)
        self.assertEqual(counted,['dole'])
        self.assertEqual(t.total,1)

    def test_pretrained_coco_is_not_an_onnx_box_model_without_file(self):
        with self.assertRaises(FileNotFoundError):
            YoloOnnxBoxDetector('/ruta/no/existe/cajas.onnx')

    def test_contour_detects_synthetic_rect_but_not_certified(self):
        frame=np.full((400,640,3),25,np.uint8)
        cv2.rectangle(frame,(120,110),(290,265),(255,255,255),-1)
        cv2.rectangle(frame,(120,110),(290,265),(0,0,0),3)
        out=ContourBoxDetector().detect(frame)
        self.assertGreaterEqual(len(out),1)
        self.assertTrue(all(x['source']=='contornos_experimental' for x in out))

    def test_nms_removes_duplicate_faces_not_close_boxes(self):
        xs=[{'bbox':[50,50,120,80],'confidence':.8},
            {'bbox':[55,53,116,83],'confidence':.7},
            {'bbox':[190,50,120,80],'confidence':.8}]
        self.assertEqual(len(nms(xs)),2)

    def test_new_config_compatible_with_old(self):
        cfg=validate_config({'cliente_id':'finca_1'})
        self.assertEqual(cfg['modo_vision'],'logos')
        cfg=validate_config({'cliente_id':'finca_1','modo_vision':'cajas_experimental'})
        self.assertEqual(cfg['modo_vision'],'cajas_experimental')

if __name__ == '__main__':unittest.main()

class OnnxParsingTests(unittest.TestCase):
    def test_raw_onnx_format_single_class(self):
        class DummyNet:
            def setInput(self,blob):pass
            def forward(self):
                # shape (1,5,2): 2 propuestas, una conf alta.
                return np.array([[[320,100],[320,100],[180,100],[160,100],[.93,.05]]],dtype=np.float32)
        detector=YoloOnnxBoxDetector.__new__(YoloOnnxBoxDetector)
        detector.net=DummyNet(); detector.input_size=640;detector.confidence=.48
        matches=detector.detect(np.zeros((640,640,3),np.uint8))
        self.assertEqual(len(matches),1)
        self.assertAlmostEqual(matches[0]['bbox'][0],230,delta=2)
        self.assertEqual(matches[0]['source'],'onnx')

    def test_post_nms_onnx_format(self):
        class DummyNet:
            def setInput(self,blob):pass
            def forward(self):
                return np.array([[[100,110,250,260,.9,0],
                                   [300,300,450,450,.05,0]]],dtype=np.float32)
        detector=YoloOnnxBoxDetector.__new__(YoloOnnxBoxDetector)
        detector.net=DummyNet(); detector.input_size=640;detector.confidence=.48
        matches=detector.detect(np.zeros((640,640,3),np.uint8))
        self.assertEqual(len(matches),1)
        self.assertEqual(matches[0]['bbox'],[100,110,150,150])

class LateBrandTests(unittest.TestCase):
    def test_brand_detected_after_crossing_still_counts_if_required(self):
        tracker=BoxLineCounter('vertical',.5,'positivo',min_hits=2,count_unknown=False)
        out=[]
        for i,x in enumerate([.25,.35,.44,.55,.61,.68,.72]):
            box=detection(x)
            if i<5:
                box.pop('brand_id')
            out+=tracker.update([box],1000,600,now=i*.2)
        self.assertEqual(out,['dole'])
