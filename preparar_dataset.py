#!/usr/bin/env python3
"""Prepara dataset YOLO 1 clase, incluyendo negativos, para entrenamiento externo."""
import argparse
from pathlib import Path
import random
import shutil

EXT={'.jpg','.jpeg','.png','.webp'}

def prepare(images,labels,out,seed=123):
    images=Path(images); labels=Path(labels);out=Path(out)
    all_images=[p for p in sorted(images.iterdir()) if p.suffix.lower() in EXT and (labels/(p.stem+'.txt')).exists()]
    if len(all_images)<2:raise ValueError('Se necesitan al menos dos imágenes ya etiquetadas (preferible 200+).')
    random.Random(seed).shuffle(all_images)
    nval=max(1,round(len(all_images)*.2))
    for i,img in enumerate(all_images):
        split='val' if i<nval else 'train'
        (out/'images'/split).mkdir(parents=True,exist_ok=True)
        (out/'labels'/split).mkdir(parents=True,exist_ok=True)
        shutil.copy2(img,out/'images'/split/img.name)
        shutil.copy2(labels/(img.stem+'.txt'),out/'labels'/split/(img.stem+'.txt'))
    # dataset.yaml con rutas absolutas permite entrenar en cualquier carpeta.
    (out/'dataset.yaml').write_text(f'path: "{out.resolve().as_posix()}"\ntrain: images/train\nval: images/val\nnames:\n  0: caja\n',encoding='utf-8')
    return len(all_images)-nval,nval

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--imagenes',default='dataset_entrada')
    ap.add_argument('--etiquetas',default='dataset_etiquetas')
    ap.add_argument('--salida',default='dataset_yolo')
    args=ap.parse_args()
    train,val=prepare(args.imagenes,args.etiquetas,args.salida)
    print('Entrenamiento:',train,'Validación:',val,'Dataset:',Path(args.salida).resolve()/'dataset.yaml')
