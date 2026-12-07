#!/usr/bin/env python3
"""Modo sin pantalla para ejecución continua por systemd/SSH."""
from __future__ import annotations
import signal
import threading
import time

from camera import CameraWorker
from configuracion import ConfigStore, data_directory
from conteo import LineCounter
from seguimiento_cajas import BoxLineCounter, HybridLineCounter
from hibrido import HybridVision
from cajas import BoxVision, ContourBoxDetector, YoloOnnxBoxDetector
from envios import DeliveryWorker
from eventos import EventStore
from registro import RegistroMarcas
from vision import BrandRecognizer
from contador_exclusivo import ContadorExclusivo


def _run_exclusivo(directory):
    settings = ConfigStore(directory)
    config = settings.get()
    engine = BrandRecognizer()
    registry = RegistroMarcas(directory,engine)
    if engine.count() == 0 and config['modo_vision']=='logos':
        raise RuntimeError('Sin referencias. Abre la interfaz gráfica y registra logos primero.')
    db = EventStore(directory/'eventos.sqlite3')
    detector = None
    if config['modo_vision'] in ('cajas_onnx','hibrido'):
        detector = YoloOnnxBoxDetector(config['modelo_cajas'],confidence=config['confianza_cajas'])
    elif config['modo_vision']=='cajas_experimental':
        detector = ContourBoxDetector()
    vision_cls = HybridVision if config['modo_vision']=='hibrido' else BoxVision
    kwargs = {'logo_every':config['hibrido_logo_cada'], 'rescue_enabled':config['hibrido_rescate_logo']} if config['modo_vision']=='hibrido' else {}
    box_vision = vision_cls(engine,detector,line_orientation=config['linea_orientacion'],line_position=config['linea_posicion'],
        colores_cajas=config['colores_cajas'],filtrar_por_color=config['filtrar_por_color'],**kwargs) if detector is not None else None
    counter_cls = HybridLineCounter if config['modo_vision']=='hibrido' else (BoxLineCounter if box_vision is not None else LineCounter)
    tracker = counter_cls(config['linea_orientacion'],config['linea_posicion'],
                          config['linea_direccion'],config['min_confirmaciones'])
    if box_vision:
        tracker.count_unknown = config['contar_sin_logo']
    sender = DeliveryWorker(db,settings,callback=lambda msg:print(msg,flush=True))
    sender.start()
    def on_detections(matches,width,height):
        for logo_id in tracker.update(matches,width,height):
            if config['modo_vision']=='cajas_experimental':
                print('DIAGNOSTICO (sin guardar ni transmitir)',logo_id,flush=True)
                continue
            event = db.insert(logo_id, settings.get()['modo_envio'])
            sender.notify()
            print('CAJA',logo_id,event['fecha'],flush=True)
        return tracker.snapshots() if box_vision is not None else []
    camera = CameraWorker(engine,index=config['camara_indice'],
         width=config['camara_ancho'],height=config['camara_alto'],
         process_width=config['analisis_ancho'],period=config['intervalo_analisis'],camera_fps=config['camara_fps'],
         line_orientation=config['linea_orientacion'],line_position=config['linea_posicion'],
         generate_preview=False,on_detections=on_detections,box_vision=box_vision)
    if config['roi_habilitada']:
        camera.set_roi([config['roi_x'],config['roi_y'],config['roi_w'],config['roi_h']])
    stopped = threading.Event()
    def stop_handler(_signal,_frame):
        stopped.set()
    signal.signal(signal.SIGTERM,stop_handler)
    signal.signal(signal.SIGINT,stop_handler)
    if config['modo_vision']=='hibrido' and config['hibrido_rescate_logo'] and config['modo_envio']!='local':
        print('ADVERTENCIA: rescate por logo experimental con envío MQTT/HTTP activo. '
              'Validar con vídeo de producción para evitar conteos erróneos.',flush=True)
    print('BananaVision iniciado en modo headless. Cámara:',config['camara_indice'],
          'marcas:',len(registry.list()),'motor:',config['modo_vision'],'envío:',config['modo_envio'],flush=True)
    camera.start()
    try:
        last_status = ''
        while not stopped.wait(10):
            camera_state = camera.status()
            status = camera_state['message'] if not camera_state['camera_ok'] else 'Cámara operativa'
            if status != last_status:
                print(status,flush=True)
                last_status = status
    finally:
        camera.stop()
        sender.stop()
        db.close()
        print('BananaVision detenido',flush=True)

def run():
    directory=data_directory()
    with ContadorExclusivo(directory):
        _run_exclusivo(directory)


if __name__=='__main__':
    run()
