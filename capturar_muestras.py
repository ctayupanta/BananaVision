#!/usr/bin/env python3
"""Guarda localmente fotogramas de la cámara USB, sin transmitirlos."""
import argparse
from pathlib import Path
from datetime import datetime
import cv2


def main():
    ap=argparse.ArgumentParser(description='Capturar muestras para entrenar DETECTOR de cajas')
    ap.add_argument('--camara',type=int,default=0)
    ap.add_argument('--salida',default='dataset_entrada')
    args=ap.parse_args()
    dest=Path(args.salida);dest.mkdir(parents=True,exist_ok=True)
    cam=cv2.VideoCapture(args.camara)
    if not cam.isOpened():raise RuntimeError('No se pudo abrir cámara; detén la aplicación y su servicio antes.')
    cam.set(cv2.CAP_PROP_FRAME_WIDTH,1920)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT,1080)
    try:
        print('ESPACIO: guardar foto JPG local. Q: salir. Captura cajas separadas, juntas, parciales y distintos turnos.')
        while True:
            ok,frame=cam.read()
            if not ok:break
            show=cv2.resize(frame,(960,round(frame.shape[0]*960/frame.shape[1]))) if frame.shape[1]>960 else frame.copy()
            cv2.putText(show,'ESPACIO=GUARDAR  Q=SALIR',(15,35),cv2.FONT_HERSHEY_SIMPLEX,.8,(30,220,60),2)
            cv2.imshow('BananaVision · muestras locales',show)
            k=cv2.waitKey(10)&255
            if k in (ord('q'),27):break
            if k==32:
                name='cajas_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.jpg'
                target=dest/name
                if cv2.imwrite(str(target),frame):print('Guardado',target)
    finally:
        cam.release()
        cv2.destroyAllWindows()

if __name__=='__main__':main()
