import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cv2
import numpy as np
from color_cajas import evaluar_colores
from configuracion import validate_config
from cajas import BoxVision
from vision import BrandRecognizer, resize_limit

ROOT=Path(__file__).resolve().parents[1]


class ColorsAndReferencesTests(unittest.TestCase):
    def test_color_classification_on_synthetic_cartons(self):
        palette = {
            'cafe': (84, 157, 211),  # BGR: marron carton claro
            'blanco': (244, 245, 241),
            'amarillo': (18, 230, 244),
        }
        for name, bgr in palette.items():
            with self.subTest(name=name):
                img=np.full((200, 230, 3), bgr, dtype=np.uint8)
                result=evaluar_colores(img,[10,10,200,175],[name])
                self.assertEqual(result['color_caja'],name)
                self.assertTrue(result['color_coincide'])

    def test_wrong_color_cannot_pass_filter(self):
        img=np.full((220, 300, 3), (18,160,15),dtype=np.uint8)
        result=evaluar_colores(img,[25,25,220,170],['cafe','blanco','amarillo'])
        self.assertFalse(result['color_coincide'])

    def test_filter_disabled_keeps_candidate_even_unknown_color(self):
        class Detector:
            def detect(self,img,roi=None):
                return [{'bbox':[20,20,150,120],'confidence':.70,'tipo':'caja'}]
        class Rec:
            def count(self): return 0
        image=np.full((190,210,3),(12,130,15),dtype=np.uint8)
        no_filter=BoxVision(Rec(),Detector(),filtrar_por_color=False)
        yes_filter=BoxVision(Rec(),Detector(),filtrar_por_color=True,colores_cajas=['blanco'])
        self.assertEqual(len(no_filter.detect(image)),1)
        self.assertEqual(len(yes_filter.detect(image)),0)

    def test_validated_selection_and_backward_compatibility(self):
        old=validate_config({'cliente_id':'cliente_cajas'})
        self.assertEqual(old['colores_cajas'],['cafe','blanco','amarillo'])
        self.assertFalse(old['filtrar_por_color'])
        valid=validate_config({'cliente_id':'cliente_cajas','colores_cajas':['blanco','amarillo'],
                               'filtrar_por_color':True})
        self.assertEqual(valid['colores_cajas'],['blanco','amarillo'])
        with self.assertRaises(ValueError):
            validate_config({'cliente_id':'cliente_cajas','colores_cajas':[],'filtrar_por_color':True})
        with self.assertRaises(ValueError):
            validate_config({'cliente_id':'cliente_cajas','colores_cajas':['morado']})

    def test_brand_combined_across_multiple_references(self):
        r=BrandRecognizer()
        sol=cv2.imread(str(ROOT/'demo/logo_solfruta.jpg'))
        oro=cv2.imread(str(ROOT/'demo/logo_oroverde.jpg'))
        r.replace([r.prepare(sol,'sol1','solfruta','Solfruta'),
                   r.prepare(sol,'sol2','solfruta','Solfruta'),
                   r.prepare(oro,'oro1','oroverde','Oroverde')])
        img=cv2.imread(str(ROOT/'demo/escena_solfruta.jpg'))
        result=r.classify_box(img)
        self.assertIsNotNone(result)
        self.assertEqual(result['brand_id'],'solfruta')
        self.assertGreaterEqual(result['reference_votes'],2)

    def test_high_resolution_logo_crop_from_low_resolution_box_detection(self):
        class FakeDet:
            def detect(self,low,roi=None):
                h,w=low.shape[:2]
                return [{'bbox':[0,0,w,h],'tipo':'caja','confidence':.8}]
        class ResCheck:
            def count(self): return 1
            def classify_box(self,img):
                return {'brand_id':'dole','brand':'Dole'} if img.shape[1]>800 else None
        source=np.full((720,1280,3),(250,250,250),dtype=np.uint8)
        low=resize_limit(source,640)
        classified=BoxVision(ResCheck(),FakeDet()).detect(low,detail_frame=source)
        self.assertEqual(classified[0]['brand_id'],'dole')

if __name__ == '__main__':
    unittest.main()
