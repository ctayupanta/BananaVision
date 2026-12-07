#!/usr/bin/env python3
"""Entrada de la aplicación. Use --ejemplo-json para revisar integración sin GUI."""
from __future__ import annotations
import argparse
import json
from configuracion import data_directory
from contador_exclusivo import ContadorExclusivo
from eventos import payload_evento


def main():
    p = argparse.ArgumentParser(description='BananaVision: conteo de cajas de banano por logo')
    p.add_argument('--ejemplo-json',action='store_true',help='Mostrar únicamente el JSON que sale a la plataforma')
    args = p.parse_args()
    if args.ejemplo_json:
        print(json.dumps(payload_evento({'fecha':'2026-11-13T21:19:00-05:00','logo_id':'oro_verde','cantidad_cajas':1}),indent=2,ensure_ascii=False))
        return
    import tkinter as tk
    from app_escritorio import BananaVisionDesktop
    directory=data_directory()
    # Mismo usuario, misma carpeta de datos: impedir conteos dobles.
    with ContadorExclusivo(directory):
        root = tk.Tk()
        BananaVisionDesktop(root,directory)
        root.mainloop()

if __name__=='__main__':
    main()
