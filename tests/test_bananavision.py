import json
import sys
from pathlib import Path
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from configuracion import ConfigStore, validate_config
from conteo import LineCounter
from eventos import EventStore, nuevo_evento, payload_evento
from envios import send_http
from registro import RegistroMarcas
from vision import BrandRecognizer

ROOT = Path(__file__).resolve().parents[1]


def match(code, x, y=.44):
    return {'brand_id':code,'bbox':[round((x-.03)*1000),round((y-.03)*1000),60,60]}

class CoreTests(unittest.TestCase):
    def test_payload_exactly_three_fields(self):
        event = nuevo_evento('oro_verde')
        body = payload_evento(event)
        self.assertEqual(set(body), {'fecha','logo_id','cantidad_cajas'})
        self.assertEqual(body['logo_id'],'oro_verde')
        self.assertEqual(body['cantidad_cajas'],1)
        self.assertIn('T',body['fecha'])
        self.assertRegex(body['fecha'],r'[+-]\d\d:\d\d$')
        self.assertNotIn('imagen',json.dumps(body))

    def test_crossing_and_no_double_count(self):
        tracker = LineCounter('vertical', .62, 'positivo', min_hits=2)
        counted = []
        for i,x in enumerate([.36,.40,.45,.49,.53,.57,.61,.65,.68,.70,.73,.72]):
            counted += tracker.update([match('oro_verde',x)],1000,1000,now=10+i*.2)
        self.assertEqual(counted,['oro_verde'])
        self.assertEqual(tracker.total,1)

    def test_reverse_direction_not_counted(self):
        tracker = LineCounter('vertical', .62, 'positivo', min_hits=2)
        counted=[]
        for i,x in enumerate([.75,.71,.67,.63,.60,.55,.50]):
            counted += tracker.update([match('la_banana',x)],1000,1000,now=10+i*.2)
        self.assertEqual(counted,[])

    def test_two_sequential_boxes_counted(self):
        t = LineCounter('vertical', .62, 'positivo')
        counted=[]
        for i,x in enumerate([.43,.47,.51,.55,.59,.63,.67]):
            counted += t.update([match('brand_a',x)],1000,1000,now=i*.2)
        t.update([],1000,1000,now=10)
        for i,x in enumerate([.43,.47,.51,.55,.59,.63,.67]):
            counted += t.update([match('brand_b',x)],1000,1000,now=11+i*.2)
        self.assertEqual(counted,['brand_a','brand_b'])

    def test_store_recovers_pending_events(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'events.sqlite'
            store = EventStore(path)
            event = store.insert('oro_verde','ambos')
            self.assertEqual(len(store.pending('mqtt')),1)
            self.assertEqual(len(store.pending('http')),1)
            store.delivered('mqtt',event['id'])
            self.assertEqual(store.pending('mqtt'),[])
            self.assertEqual(len(store.pending('http')),1)
            store.close()
            store = EventStore(path)
            self.assertEqual(len(store.pending('http')),1)
            self.assertEqual(store.summary()['hoy'],1)
            store.delivered('http',event['id'])
            self.assertEqual(store.summary()['pendientes_http'],0)
            store.close()

    def test_config_stored_with_secret_permissions(self):
        with tempfile.TemporaryDirectory() as d:
            store = ConfigStore(Path(d))
            settings=store.get()
            settings.update({'modo_envio':'ambos','cliente_id':'finca_los_rios',
                    'mqtt_host':'broker.example.com','mqtt_password':'clave_privada',
                    'http_url':'https://api.example.com/contador'})
            store.save(settings)
            saved=ConfigStore(Path(d)).get()
            self.assertEqual(saved['mqtt_password'],'clave_privada')
            self.assertEqual(oct(store.path.stat().st_mode & 0o777),'0o600')

    def test_local_registry_recognizes_logo(self):
        import cv2
        engine=BrandRecognizer()
        with tempfile.TemporaryDirectory() as d:
            register=RegistroMarcas(d,engine)
            register.add_photo('Solfruta','solfruta',str(ROOT/'demo/logo_solfruta.jpg'))
            self.assertEqual(register.list()[0]['logo_id'],'solfruta')
            img=cv2.imread(str(ROOT/'demo/escena_solfruta.jpg'))
            detected=engine.detect(img)
            self.assertTrue(detected)
            self.assertEqual(detected[0]['brand_id'],'solfruta')

    def test_pipeline_real_orb_and_counter_on_moving_logo(self):
        import cv2
        import numpy as np
        logo=cv2.imread(str(ROOT/'demo/logo_solfruta.jpg'))
        engine=BrandRecognizer()
        engine.replace([engine.prepare(logo,'ref_1','solfruta','Solfruta')])
        tracker=LineCounter('vertical',.62,'positivo',min_hits=2)
        counted=[]
        for i,x in enumerate(range(60,581,40)):
            frame=np.full((540,1200,3),(88,96,103),np.uint8)
            frame[180:380,x:x+400]=cv2.resize(logo,(400,200))
            found=engine.detect(frame)
            counted += tracker.update(found,1200,540,now=i*.3)
        self.assertEqual(counted,['solfruta'])

    def test_http_delivery_only_metadata(self):
        received=[]
        class Receiver(BaseHTTPRequestHandler):
            def do_POST(self):
                raw=self.rfile.read(int(self.headers['Content-Length']))
                received.append((json.loads(raw),dict(self.headers)))
                self.send_response(201)
                self.end_headers()
            def log_message(self,*args):
                pass
        server=ThreadingHTTPServer(('127.0.0.1',0),Receiver)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            settings=validate_config({'cliente_id':'finca_x1','modo_envio':'http',
                                       'http_url':f'http://127.0.0.1:{server.server_port}/api/conteo'})
            event=nuevo_evento('marca_b')
            self.assertEqual(send_http(event,settings),201)
            self.assertEqual(received[0][0],payload_evento(event))
            self.assertEqual(set(received[0][0]),{'fecha','logo_id','cantidad_cajas'})
            self.assertEqual(received[0][1]['Idempotency-Key'],event['id'])
            self.assertEqual(received[0][1]['X-Cliente-ID'],'finca_x1')
        finally:
            server.shutdown()
            server.server_close()


if __name__=='__main__': unittest.main()
