import json
import sys
from pathlib import Path
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from eventos import nuevo_evento, payload_evento
from envios import MqttTransport
from configuracion import validate_config

class MqttTests(unittest.TestCase):
    def _test_version(self,v2):
        published=[]
        class Client:
            def __init__(self,**kw):
                self.kw=kw
            def username_pw_set(self,*a): pass
            def tls_set_context(self,*a): pass
            def connect(self,host,port,keepalive):
                self.on_connect(self,None,None,0,None)
            def loop_start(self): pass
            def loop_stop(self): pass
            def disconnect(self): pass
            def publish(self,topic,payload,qos,retain,properties):
                published.append((topic,json.loads(payload),qos,retain,properties.UserProperty))
                class Info:
                    def wait_for_publish(self,timeout): pass
                    def is_published(self): return True
                return Info()
        modules={}
        for mod_name in ['paho','paho.mqtt','paho.mqtt.client','paho.mqtt.properties','paho.mqtt.packettypes']:
            mod=types.ModuleType(mod_name)
            mod.__path__=[]
            modules[mod_name]=mod
        modules['paho.mqtt.client'].Client=Client
        modules['paho.mqtt.client'].MQTTv5=5
        if v2:
            modules['paho.mqtt.client'].CallbackAPIVersion=types.SimpleNamespace(VERSION2=2)
        class Props:
            def __init__(self,kind): self.UserProperty=[]
        modules['paho.mqtt.properties'].Properties=Props
        modules['paho.mqtt.packettypes'].PacketTypes=types.SimpleNamespace(PUBLISH=3)
        settings=validate_config({'cliente_id':'cliente_123','dispositivo_id':'pi0001',
                 'modo_envio':'mqtt','mqtt_host':'localhost','mqtt_puerto':1883,'mqtt_tls':False,
                 'mqtt_topic':'clientes/{cliente_id}/conteos'})
        event=nuevo_evento('oro_verde')
        with patch.dict(sys.modules, modules):
            sender=MqttTransport()
            self.assertTrue(sender.send(event,settings))
            sender.close()
        self.assertEqual(len(published),1)
        topic,body,qos,retain,properties=published[0]
        self.assertEqual(topic,'clientes/cliente_123/conteos')
        self.assertEqual(body,payload_evento(event))
        self.assertEqual(qos,1)
        self.assertFalse(retain)
        self.assertEqual(properties,[('evento_id',event['id'])])

    def test_mqtt_package_v1(self): self._test_version(False)
    def test_mqtt_package_v2(self): self._test_version(True)

if __name__=='__main__': unittest.main()
