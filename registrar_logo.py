#!/usr/bin/env python3
"""Registro de logos vía SSH, sin interfaz gráfica.
Ejemplo: python3 registrar_logo.py --nombre 'Oro Verde' --logo-id oro_verde foto1.jpg foto2.jpg
"""
import argparse
from configuracion import data_directory
from registro import RegistroMarcas
from vision import BrandRecognizer


def main():
    p=argparse.ArgumentParser(description='Registrar fotos de logos vía SSH')
    p.add_argument('--nombre',required=True,help='Nombre comercial')
    p.add_argument('--logo-id',required=True,help='ID estable para MQTT/HTTP')
    p.add_argument('fotos',nargs='+',help='Rutas JPG/PNG de la caja o logo')
    args=p.parse_args()
    engine=BrandRecognizer()
    registry=RegistroMarcas(data_directory(),engine)
    for photo in args.fotos:
        registry.add_photo(args.nombre,args.logo_id,photo)
        print('Referencia guardada:',photo)
    print('Logos activos:',len(registry.list()),'referencias:',engine.count())

if __name__=='__main__':main()
