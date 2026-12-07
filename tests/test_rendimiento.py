import sys, time, threading, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from camera import CameraWorker
from configuracion import validate_config

class SlowRecognizer:
    def __init__(self): self.seen=[]; self.lock=threading.Lock()
    def detect(self,img,roi=None):
        time.sleep(.06)
        with self.lock: self.seen.append(int(img[0,0,0]))
        return []
    def count(self): return 0

class PerfTests(unittest.TestCase):
    def test_backward_compatible_config_and_speed_values(self):
        cfg=validate_config({'cliente_id':'cliente_9'})
        self.assertEqual(cfg['camara_fps'],30)
        self.assertEqual(cfg['intervalo_analisis'],.08)
        cfg=validate_config({'cliente_id':'cliente_9','camara_fps':'20','intervalo_analisis':'0.05'})
        self.assertEqual(cfg['camara_fps'],20)
        self.assertEqual(cfg['intervalo_analisis'],.05)

    def test_latest_frame_wins_without_backlog(self):
        rec=SlowRecognizer()
        worker=CameraWorker(rec,process_width=640,period=.02,generate_preview=False)
        t=threading.Thread(target=worker._analyze_loop,daemon=True)
        t.start()
        # Simula que la cámara produce imágenes más rápido que la IA.
        for n in range(1,16):
            with worker.lock:
                worker.latest_frame=np.full((64,64,3),n,dtype=np.uint8)
                worker.frame_seq+=1
            worker.frame_event.set()
            time.sleep(.005)
        time.sleep(.2)
        worker.stop_event.set();worker.frame_event.set();t.join(timeout=2)
        self.assertFalse(t.is_alive())
        self.assertTrue(rec.seen)
        self.assertEqual(rec.seen[-1],15)
        self.assertLess(len(rec.seen),15)
        self.assertGreater(worker.analysis_fps,0)

if __name__=='__main__':unittest.main()
