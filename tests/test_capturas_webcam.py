import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import cv2
import numpy as np
from capturas import guardar_foto_cajas, recortar_fotograma, leer_resoluciones_v4l2
from registro import RegistroMarcas
from vision import BrandRecognizer

ROOT=Path(__file__).resolve().parents[1]


class CapturasTests(unittest.TestCase):
    def test_capture_raw_no_annotations_and_multiple_shots(self):
        img=np.zeros((720,1280,3),dtype=np.uint8)
        img[:]=(110,145,190)
        cv2.rectangle(img,(120,95),(900,550),(255,255,255),-1)
        with tempfile.TemporaryDirectory() as tmp:
            a=guardar_foto_cajas(Path(tmp),img)
            b=guardar_foto_cajas(Path(tmp),img)
            self.assertNotEqual(a,b)
            self.assertEqual(len(list((Path(tmp)/'dataset_entrada').glob('*.jpg'))),2)
            raw=cv2.imread(str(a))
            self.assertEqual(raw.shape,img.shape)
            self.assertEqual(int(raw[200,400,0]),255)
            self.assertEqual(a.stat().st_mode & 0o777,0o600)

    def test_crop_uses_original_resolution_and_rejects_too_small(self):
        img=np.zeros((1080,1920,3),dtype=np.uint8)
        img[200:500,300:700]=(0,180,230)
        crop=recortar_fotograma(img,(150,100,350,250),(960,540))
        self.assertEqual(crop.shape,(300,400,3))
        self.assertEqual(tuple(crop[10,10]),(0,180,230))
        inverse=recortar_fotograma(img,(350,250,150,100),(960,540))
        self.assertTrue(np.array_equal(crop,inverse))
        with self.assertRaises(ValueError):
            recortar_fotograma(img,(0,0,10,10),(960,540))

    def test_real_camera_modes_from_v4l2_and_remove_duplicates(self):
        output="""[0]: 'MJPG'
                Size: Discrete 1920x1080
                    Interval: Discrete 0.033s (30.000 fps)
                Size: Discrete 1280x720
             [1]: 'YUYV'
                Size: Discrete 1280x720
                Size: Discrete 640x480
                Size: Discrete 160x120
        """
        def fake_run(args,**kwargs):
            self.assertEqual(args,['v4l2-ctl','--device=/dev/video1','--list-formats-ext'])
            return SimpleNamespace(returncode=0,stdout=output,stderr='')
        modes,status=leer_resoluciones_v4l2(1,fake_run)
        self.assertEqual(modes,[(1920,1080),(1280,720),(640,480)])
        self.assertIn('reales',status)

    def test_camera_mode_failure_is_not_fake_preset(self):
        def err(args,**kwargs):
            return SimpleNamespace(returncode=1,stdout='',stderr='no device')
        modes,status=leer_resoluciones_v4l2(1,err)
        self.assertEqual(modes,[])
        self.assertIn('no device',status)

    def test_adding_webcam_logo_immediately_updates_references(self):
        image=cv2.imread(str(ROOT/'demo/logo_solfruta.jpg'))
        self.assertIsNotNone(image)
        with tempfile.TemporaryDirectory() as tmp:
            r=BrandRecognizer()
            registro=RegistroMarcas(Path(tmp),r)
            registro.add_frame('Solfruta','solfruta',image)
            registro.add_frame('Solfruta','solfruta',image)
            self.assertEqual(len(registro.list()[0]['fotos']),2)
            self.assertEqual(r.count(),2)
            self.assertEqual(len(list((Path(tmp)/'referencias').glob('*.jpg'))),2)
            self.assertEqual(registro.list()[0]['fotos'][0]['archivo_original'],'captura_webcam.jpg')


if __name__=='__main__':
    unittest.main()
