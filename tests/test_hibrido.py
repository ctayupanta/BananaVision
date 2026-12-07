"""Escenarios sintéticos: verifican lógica de fusión y conteo, no precisión del ONNX real."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from hibrido import HybridVision
from seguimiento_cajas import HybridLineCounter
from configuracion import validate_config
from eventos import nuevo_evento,payload_evento


def box(cx, cy=250, width=200, height=130, brand=None):
    item={'bbox':[int(cx-width/2),int(cy-height/2),width,height],
          'source':'onnx','tipo':'caja','confidence':.90}
    if brand: item['brand_id']=brand
    return item

def logo(cx, cy=260,brand='dole',width=65,height=45):
    return {'bbox':[int(cx-width/2),int(cy-height/2),width,height],
            'brand_id':brand,'brand':brand,'inliers':16}

class FakeDetector:
    def __init__(self,seq):self.seq=seq;self.index=0
    def detect(self,img,roi=None):
        n=min(self.index,len(self.seq)-1);self.index+=1
        return [dict(item) for item in self.seq[n]]

class FakeRecognizer:
    def __init__(self,seq):self.seq=seq;self.index=0
    def count(self):return 1
    def classify_box(self,img):return None
    def detect(self,img,roi=None):
        n=min(self.index,len(self.seq)-1);self.index+=1
        return [dict(item) for item in self.seq[n]]

class HybridTests(unittest.TestCase):
    def setUp(self):
        self.frame=np.full((500,1000,3),180,dtype=np.uint8)

    def test_config_accepts_hybrid_old_default_preserved(self):
        old=validate_config({'cliente_id':'plant_01'})
        self.assertEqual(old['modo_vision'],'logos')
        new=validate_config({'cliente_id':'plant_01','modo_vision':'hibrido',
                             'hibrido_logo_cada':'2','hibrido_rescate_logo':False})
        self.assertEqual(new['modo_vision'],'hibrido')
        self.assertEqual(new['hibrido_logo_cada'],2)
        self.assertFalse(new['hibrido_rescate_logo'])
        with self.assertRaises(ValueError):
            validate_config({'cliente_id':'plant_01','hibrido_logo_cada':0})

    def test_two_logos_inside_one_onnx_box_become_one_detection(self):
        pipeline=HybridVision(FakeRecognizer([[logo(400),logo(490)]]),
                              FakeDetector([[box(445,width=260)]]),logo_every=1)
        matches=pipeline.detect(self.frame)
        self.assertEqual(len(matches),1)
        self.assertEqual(matches[0]['source'],'onnx')
        self.assertEqual(matches[0]['brand_id'],'dole')
        self.assertIn('logo_bbox',matches[0])

    def test_two_close_onnx_boxes_same_brand_remain_two(self):
        pipeline=HybridVision(FakeRecognizer([[logo(360),logo(620)]]),
                              FakeDetector([[box(355,width=190),box(620,width=190)]]),logo_every=1)
        matches=pipeline.detect(self.frame)
        self.assertEqual(len(matches),2)
        self.assertTrue(all(m.get('brand_id')=='dole' for m in matches))

    def test_onnx_missing_logo_fallback_counts_on_crossing(self):
        positions=[230,300,370,435,495,555,610,650]
        pipeline=HybridVision(FakeRecognizer([[logo(x)] for x in positions]),
                              FakeDetector([[] for _ in positions]),logo_every=1)
        tracker=HybridLineCounter('vertical',.50,'positivo',min_hits=3)
        found=[]
        for i,_ in enumerate(positions):
            candidates=pipeline.detect(self.frame)
            self.assertEqual(len(candidates),1)
            self.assertEqual(candidates[0]['source'],'logo_respaldo')
            found+=tracker.update(candidates,1000,500,now=i*.25)
        self.assertEqual(found,['dole'])
        self.assertEqual(tracker.total,1)

    def test_onnx_logo_onnx_transition_keeps_one_track(self):
        positions=[250,315,385,445,510,560,620,670]
        bseq=[[box(x)] if i not in (2,3,4) else [] for i,x in enumerate(positions)]
        lseq=[[logo(x)] for x in positions]
        pipeline=HybridVision(FakeRecognizer(lseq),FakeDetector(bseq),logo_every=1)
        tracker=HybridLineCounter('vertical',.5,'positivo',min_hits=2)
        events=[]
        ids=[]
        for i,x in enumerate(positions):
            dets=pipeline.detect(self.frame)
            events+=tracker.update(dets,1000,500,now=i*.20)
            ids.append([s['id'] for s in tracker.snapshots()])
        self.assertEqual(events,['dole'])
        self.assertEqual(tracker.total,1)
        self.assertEqual(tracker.next_id,2,ids)

    def test_throttled_global_logos_still_classifies_physical_boxes(self):
        r=FakeRecognizer([[logo(500)]])
        pipeline=HybridVision(r,FakeDetector([[box(500)]]*4),logo_every=2)
        dets=[pipeline.detect(self.frame) for _ in range(4)]
        self.assertEqual(r.index,2)
        self.assertEqual(len(dets[0]),1)
        self.assertEqual(dets[1][0].get('brand_id'),'dole')

    def test_disable_rescue_does_not_hide_onnx_boxes(self):
        pipeline=HybridVision(FakeRecognizer([[logo(750)]]),
                              FakeDetector([[box(300)]]),logo_every=1,rescue_enabled=False)
        dets=pipeline.detect(self.frame)
        self.assertEqual(len(dets),1)
        self.assertEqual(dets[0]['source'],'onnx')

    def test_unknown_onnx_passes_count_unknown_option(self):
        positions=[240,330,410,480,540,630]
        p=HybridVision(FakeRecognizer([[] for _ in positions]),
                       FakeDetector([[box(x)] for x in positions]),logo_every=1)
        tracker=HybridLineCounter('vertical',.5,'positivo',min_hits=2,count_unknown=True)
        events=[]
        for i,_ in enumerate(positions):
            events+=tracker.update(p.detect(self.frame),1000,500,now=i*.20)
        self.assertEqual(events,['sin_identificar'])
        self.assertEqual(set(payload_evento(nuevo_evento(events[0]))),{'fecha','logo_id','cantidad_cajas'})

    def test_two_physical_boxes_cross_same_line_even_if_adjacent(self):
        t=HybridLineCounter('vertical',.50,'positivo',min_hits=2)
        events=[]
        for i in range(9):
            # 2 cajas juntas, se mantienen separadas por detecciones ONNX
            dets=[box(170+70*i,width=150,brand='dole'),
                  box(400+70*i,width=150,brand='dole')]
            events+=t.update(dets,1000,500,now=i*.18)
        self.assertEqual(events,['dole','dole'])
        self.assertEqual(t.total,2)

    def test_real_orb_recognition_in_hybrid_fallback(self):
        import cv2
        from vision import BrandRecognizer,resize_limit
        base=Path(__file__).resolve().parents[1]
        engine=BrandRecognizer()
        ref=cv2.imread(str(base/'demo/logo_solfruta.jpg'))
        scene=cv2.imread(str(base/'demo/escena_solfruta.jpg'))
        engine.replace([engine.prepare(ref,'demo1','solfruta','Solfruta')])
        pipeline=HybridVision(engine,FakeDetector([[]]),logo_every=1)
        matches=pipeline.detect(resize_limit(scene,640),detail_frame=scene)
        self.assertEqual(len(matches),1)
        self.assertEqual(matches[0]['brand_id'],'solfruta')
        self.assertEqual(matches[0]['source'],'logo_respaldo')

    def test_logo_references_remain_only_metadata_in_payload(self):
        data=payload_evento(nuevo_evento('dole'))
        self.assertEqual(sorted(data),['cantidad_cajas','fecha','logo_id'])
        self.assertNotIn('imagen',data)

if __name__=='__main__':unittest.main()
