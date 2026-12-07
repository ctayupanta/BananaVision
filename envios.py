"""Entrega en segundo plano a HTTP o MQTT, con cola offline e idempotencia externa.

El único cuerpo de mensaje enviado es payload_evento():
  fecha, logo_id, cantidad_cajas.
Los ID de cliente y evento se envían como topic / cabeceras, no en el JSON.
"""
from __future__ import annotations
import json
from pathlib import Path
import ssl
import threading
import time

import requests
from eventos import payload_evento, nuevo_evento


def send_http(event: dict, cfg: dict):
    headers = {
        'Content-Type': 'application/json',
        'X-Cliente-ID': cfg['cliente_id'],
        'Idempotency-Key': event['id'],
    }
    token = cfg.get('http_token','').strip()
    if token:
        headers['Authorization'] = 'Bearer ' + token
    # Requests valida el certificado de servidor por defecto (verify=True).
    response = requests.post(cfg['http_url'], json=payload_evento(event),
                             headers=headers, timeout=cfg['http_timeout'])
    response.raise_for_status()
    return response.status_code


class MqttTransport:
    """Publicación MQTT 5, QoS 1 + evento_id como propiedad (payload sin extras)."""
    def __init__(self):
        self.client = None
        self.connected = threading.Event()
        self.key = None
        self.lock = threading.RLock()

    def close(self):
        with self.lock:
            if self.client is not None:
                try:
                    self.client.disconnect()
                    self.client.loop_stop()
                except Exception:
                    pass
            self.client, self.key = None, None
            self.connected.clear()

    def _ensure_connected(self, cfg):
        import paho.mqtt.client as mqtt
        key = (cfg['mqtt_host'], int(cfg['mqtt_puerto']), cfg.get('mqtt_usuario',''),
               cfg.get('mqtt_password',''), bool(cfg['mqtt_tls']), cfg.get('mqtt_ca',''),
               cfg['dispositivo_id'])
        if self.client is not None and self.key == key and self.connected.is_set():
            return
        self.close()
        self.key = key
        # Debian Bookworm incluye Paho 1.6; Trixie puede incluir Paho 2.x.
        # Ambas versiones soportan MQTT 5 pero sus callbacks son diferentes.
        kwargs = dict(client_id='bananavision-' + cfg['dispositivo_id'], protocol=mqtt.MQTTv5)
        if hasattr(mqtt, 'CallbackAPIVersion'):
            kwargs['callback_api_version'] = mqtt.CallbackAPIVersion.VERSION2
        client = mqtt.Client(**kwargs)
        if cfg.get('mqtt_usuario',''):
            client.username_pw_set(cfg['mqtt_usuario'], cfg.get('mqtt_password',''))
        if cfg['mqtt_tls']:
            context = ssl.create_default_context(cafile=cfg.get('mqtt_ca') or None)
            client.tls_set_context(context)
        def connected(_client, _userdata, _flags, reason_code, _properties=None):
            is_failure = (reason_code.is_failure if hasattr(reason_code, 'is_failure')
                          else int(reason_code) != 0)
            if not is_failure:
                self.connected.set()
            else:
                self.connected.clear()
        def disconnected(*_args):
            self.connected.clear()
        client.on_connect = connected
        client.on_disconnect = disconnected
        self.client = client
        try:
            client.connect(cfg['mqtt_host'], int(cfg['mqtt_puerto']), keepalive=30)
            client.loop_start()
            if not self.connected.wait(4):
                raise TimeoutError('El broker no aceptó la conexión MQTT (4 s).')
        except Exception:
            self.close()
            raise

    def send(self, event: dict, cfg: dict):
        from paho.mqtt.properties import Properties
        from paho.mqtt.packettypes import PacketTypes
        with self.lock:
            self._ensure_connected(cfg)
            props = Properties(PacketTypes.PUBLISH)
            props.UserProperty = [('evento_id', event['id'])]
            topic = cfg['mqtt_topic'].replace('{cliente_id}', cfg['cliente_id'])
            info = self.client.publish(topic, json.dumps(payload_evento(event),
                                       ensure_ascii=False, separators=(',',':')),
                                       qos=1, retain=False, properties=props)
            info.wait_for_publish(timeout=6)
            if not info.is_published():
                self.close()
                raise TimeoutError('MQTT no confirmó la publicación dentro de 6 segundos.')
            return True


class DeliveryWorker:
    """Sin imágenes, solo eventos persistidos; nunca bloquea el hilo de la cámara."""
    def __init__(self, events, config, callback=None):
        self.events = events
        self.config = config
        self.callback = callback or (lambda msg: None)
        self.stop_evt = threading.Event()
        self.wakeup = threading.Event()
        self.thread = None
        self.mqtt = MqttTransport()

    def start(self):
        if not self.thread or not self.thread.is_alive():
            self.thread = threading.Thread(target=self._run, name='envios-red',daemon=True)
            self.thread.start()

    def notify(self):
        self.wakeup.set()

    def stop(self):
        self.stop_evt.set()
        self.wakeup.set()
        if self.thread:
            self.thread.join(timeout=8)
        # No interrumpir una publicación activa que todavía está usando el cliente MQTT.
        if not self.thread or not self.thread.is_alive():
            self.mqtt.close()

    def _run(self):
        last_error = ''
        while not self.stop_evt.is_set():
            cfg = self.config.get()
            did_work = False
            # Eventos siguen atados al canal seleccionado al momento de contarlos.
            for channel in ('http', 'mqtt'):
                if self.stop_evt.is_set():
                    break
                batch = self.events.pending(channel, 10)
                if not batch:
                    continue
                for event in batch:
                    if self.stop_evt.is_set():
                        break
                    try:
                        if channel == 'http':
                            if not cfg['http_url']:
                                raise ValueError('Falta URL HTTP para los pendientes.')
                            send_http(event, cfg)
                        else:
                            if not cfg['mqtt_host']:
                                raise ValueError('Falta broker MQTT para los pendientes.')
                            self.mqtt.send(event, cfg)
                        self.events.delivered(channel, event['id'])
                        did_work = True
                        last_error = ''
                        self.callback('Envío ' + channel.upper() + ' confirmado')
                    except Exception as exc:
                        current = channel.upper() + ': ' + str(exc)[:130]
                        if current != last_error:
                            self.callback('Pendiente de reintento · ' + current)
                            last_error = current
                        if channel == 'mqtt':
                            self.mqtt.close()
                        break
            self.wakeup.wait(0.3 if did_work else 3.0)
            self.wakeup.clear()
        self.mqtt.close()

    def test(self, channel, logo_id):
        """Publica evento de prueba con cantidad_cajas=0; no añade conteo local."""
        cfg = self.config.get()
        event = nuevo_evento(logo_id, 0)
        if channel == 'http':
            return send_http(event, cfg)
        if channel == 'mqtt':
            return self.mqtt.send(event, cfg)
        raise ValueError('Canal de prueba no válido')
