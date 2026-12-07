#!/usr/bin/env python3
"""Modelo ONNX público para demostración de cajas de cartón.

El modelo NO es un desarrollo propio de BananaVision. Procedencia exacta:
https://huggingface.co/MTerryJack/Element-Detect-WarehouseLogistics
Pesos: weights.onnx (YOLOv8n 20 clases, clase 2 = cardboard box).
NO está validado en la banda de una empacadora de banano.

No requiere cuenta ni servicios en nube tras una descarga inicial.
Los frames nunca se envían al proveedor del modelo.
"""
from __future__ import annotations
import hashlib
import os
from pathlib import Path
import urllib.request

REVISION='79350e40348ff519513963eb4149f9b1f3fd65da'
MODELO_URL=(f'https://huggingface.co/MTerryJack/Element-Detect-WarehouseLogistics/'
            f'resolve/{REVISION}/weights.onnx')
EXPECTED_SHA256='f695550212d2dd2059928f543f3550690527bc0ed7071dca040e5f12c849e432'
MODELO_NOMBRE='cajas_logistica_demo.onnx'

def sha256_file(path):
    h=hashlib.sha256()
    with open(path,'rb') as fp:
        while chunk:=fp.read(1024*1024):h.update(chunk)
    return h.hexdigest()


def verificar_modelo_logistica(path):
    path=Path(path)
    return path.is_file() and sha256_file(path).lower()==EXPECTED_SHA256


def descargar_modelo(destination, timeout=90):
    destination=Path(destination).expanduser()
    destination.mkdir(parents=True,exist_ok=True)
    out=destination/MODELO_NOMBRE
    if verificar_modelo_logistica(out): return out
    part=out.with_suffix('.descargando')
    part.unlink(missing_ok=True)
    request=urllib.request.Request(MODELO_URL,headers={'User-Agent':'BananaVision-Demo-Installer/2.2'})
    try:
        with urllib.request.urlopen(request,timeout=timeout) as resp, open(part,'wb') as dest:
            total=0
            while chunk:=resp.read(1024*1024):
                total+=len(chunk)
                if total>20_000_000:
                    raise ValueError('Descarga demasiado grande para los pesos previstos (>20 MB).')
                dest.write(chunk)
            dest.flush()
            os.fsync(dest.fileno())
        if not verificar_modelo_logistica(part):
            raise ValueError('El archivo descargado no coincide con SHA256 del autor. No se instaló.')
        os.replace(part,out)
        return out
    finally:
        part.unlink(missing_ok=True)

if __name__=='__main__':
    from configuracion import data_directory
    try:
        f=descargar_modelo(data_directory()/'modelos')
        print('MODELO DESCARGADO Y VERIFICADO:',f)
        print('En la aplicación: MOTOR = cajas_onnx; MODELO =',f)
        print('Para probar sin enviar eventos, selecciona CANAL = local.')
    except Exception as e:
        print('ERROR:',e)
        raise SystemExit(1)
