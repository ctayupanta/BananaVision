#!/usr/bin/env python3
"""Simulación offline del conteo sobre un VIDEO local; NO crea eventos MQTT/HTTP."""
import argparse
import time
from pathlib import Path
import cv2
from cajas import BoxVision, ContourBoxDetector, YoloOnnxBoxDetector, draw_boxes
from hibrido import HybridVision
from seguimiento_cajas import BoxLineCounter, HybridLineCounter
from registro import RegistroMarcas
from vision import BrandRecognizer, resize_limit
from configuracion import data_directory


def run():
    ap=argparse.ArgumentParser(description='Validar conteo desde un video; nunca envía nada')
    ap.add_argument('--video',required=True)
    ap.add_argument('--modelo',default='',help='Modelo custom ONNX de una clase caja')
    ap.add_argument('--hibrido',action='store_true',help='ONNX + logos de respaldo (sin enviar datos)')
    ap.add_argument('--logo-cada',type=int,default=2,choices=(1,2,3,4))
    ap.add_argument('--diagnostico',action='store_true',help='Contornos experimentales (resultados NO confiables)')
    ap.add_argument('--orientacion',choices=['vertical','horizontal'],default='vertical')
    ap.add_argument('--direccion',choices=['positivo','negativo'],default='positivo')
    ap.add_argument('--linea',type=float,default=.62)
    ap.add_argument('--roi',nargs=4,type=float,metavar=('X','Y','W','H'),default=None)
    ap.add_argument('--ancho',type=int,default=960)
    ap.add_argument('--sin-ventana',action='store_true')
    args=ap.parse_args()
    if not args.diagnostico and not args.modelo:
        ap.error('Cargar --modelo archivo.onnx, o --diagnostico para contornos de prueba.')
    detector=ContourBoxDetector() if args.diagnostico else YoloOnnxBoxDetector(args.modelo)
    engine=BrandRecognizer()
    RegistroMarcas(data_directory(),engine)
    cls = HybridVision if args.hibrido else BoxVision
    kwargs = {'logo_every':args.logo_cada} if args.hibrido else {}
    pipeline=cls(engine,detector,line_orientation=args.orientacion,line_position=args.linea,**kwargs)
    tracker=(HybridLineCounter if args.hibrido else BoxLineCounter)(args.orientacion,args.linea,args.direccion,min_hits=3)
    cap=cv2.VideoCapture(args.video)
    if not cap.isOpened():raise RuntimeError('No se pudo leer el vídeo.')
    fps=cap.get(cv2.CAP_PROP_FPS)
    if fps<1 or fps>240:fps=25
    counts={};idx=0;start=time.perf_counter()
    print('VIDEO LOCAL',args.video,'| ESPACIO: pausa | Q: salir | NO genera eventos')
    try:
        while True:
            ok,frame=cap.read()
            if not ok:break
            original=frame
            frame=resize_limit(original,args.ancho)
            boxes=pipeline.detect(frame,args.roi,detail_frame=original)
            new=tracker.update(boxes,frame.shape[1],frame.shape[0],now=idx/fps)
            for name in new:
                counts[name]=counts.get(name,0)+1
                print(f'T={idx/fps:0.2f}s | +1 CAJA {name} | TOTAL {sum(counts.values())}')
            idx+=1
            if args.sin_ventana:continue
            canvas=draw_boxes(frame,boxes,args.roi,tracker.snapshots())
            h,w=canvas.shape[:2]
            if args.orientacion=='vertical':
                x=round(w*args.linea);cv2.line(canvas,(x,0),(x,h),(0,220,255),2)
            else:
                y=round(h*args.linea);cv2.line(canvas,(0,y),(w,y),(0,220,255),2)
            cv2.putText(canvas,f'SIMULACION (SIN ENVIOS) | TOTAL: {sum(counts.values())}',
                        (10,30),cv2.FONT_HERSHEY_SIMPLEX,.65,(0,255,255),2)
            cv2.imshow('Validar BananaVision 2.7 · video local',canvas)
            key=cv2.waitKey(1)&255
            if key in (ord('q'),27):break
            if key==32:
                while (cv2.waitKey(50)&255) not in (32,ord('q'),27):pass
    finally:
        cap.release()
        if not args.sin_ventana:cv2.destroyAllWindows()
    print('RESUMEN:',sum(counts.values()),'cajas, por logo:',counts,
          'fotogramas:',idx,'duración:',round(time.perf_counter()-start,2),'seg.')
    if args.diagnostico:
        print('AVISO: contornos de diagnóstico, NO considerar como conteo real.')

if __name__=='__main__':run()
