#!/usr/bin/env python3
"""Anotador local tipo YOLO para UNA clase: caja terminada sobre la banda.

Uso: python3 etiquetar_cajas.py --imagenes dataset_entrada
Ratón: arrastrar por cada caja, incluidas las tocándose. S guardar, N siguiente,
U deshacer última, Q salir. Cajas de arriba/almacenadas NO son objetivo.
"""
from pathlib import Path
import argparse
import cv2

EXT={'.jpg','.jpeg','.png','.webp'}

class Labeler:
    def __init__(self,images,output):
        self.images=[p for p in sorted(Path(images).iterdir()) if p.suffix.lower() in EXT]
        if not self.images:raise ValueError('No hay imágenes para etiquetar.')
        self.out=Path(output);self.out.mkdir(parents=True,exist_ok=True)
        self.boxes=[];self.start=None;self.end=None
        self.scale=1.0
        self.source=None

    def mouse(self,event,x,y,flags,param):
        ix=min(self.source.shape[1]-1,max(0,round(x/self.scale)))
        iy=min(self.source.shape[0]-1,max(0,round(y/self.scale)))
        if event==cv2.EVENT_LBUTTONDOWN:
            self.start=(ix,iy);self.end=(ix,iy)
        elif event==cv2.EVENT_MOUSEMOVE and self.start:
            self.end=(ix,iy)
        elif event==cv2.EVENT_LBUTTONUP and self.start:
            ax,ay=self.start;bx,by=ix,iy
            if abs(ax-bx)>12 and abs(ay-by)>12:
                self.boxes.append((min(ax,bx),min(ay,by),max(ax,bx),max(ay,by)))
            self.start=self.end=None

    def save(self,img_path):
        h,w=self.source.shape[:2]
        labels=[]
        for x0,y0,x1,y1 in self.boxes:
            labels.append(f'0 {(x0+x1)/2/w:.6f} {(y0+y1)/2/h:.6f} {(x1-x0)/w:.6f} {(y1-y0)/h:.6f}')
        # Aunque no haya cajas, guardar archivo vacío: ejemplo negativo válido.
        path=self.out/(img_path.stem+'.txt')
        path.write_text('\n'.join(labels)+ ('\n' if labels else ''),encoding='utf-8')
        print('Guardadas',len(labels),'cajas →',path)

    def run(self):
        cv2.namedWindow('Etiquetar cajas',cv2.WINDOW_NORMAL)
        cv2.setMouseCallback('Etiquetar cajas',self.mouse)
        print('S guardar, N próxima (guardando), U deshacer, Q salir. Etiqueta UNA región por caja física.')
        for image_path in self.images:
            self.source=cv2.imread(str(image_path))
            if self.source is None:continue
            h,w=self.source.shape[:2]
            self.scale=min(1,1100/w,760/h)
            self.boxes=[];self.start=self.end=None
            label_path=self.out/(image_path.stem+'.txt')
            if label_path.exists():
                for ln in label_path.read_text().splitlines():
                    c,cx,cy,bw,bh=map(float,ln.split())
                    if c!=0:continue
                    self.boxes.append((round((cx-bw/2)*w),round((cy-bh/2)*h),
                                       round((cx+bw/2)*w),round((cy+bh/2)*h)))
            while True:
                canvas=cv2.resize(self.source,(round(w*self.scale),round(h*self.scale)))
                for box in self.boxes + ([(*self.start,*self.end)] if self.start and self.end else []):
                    x0,y0,x1,y1=box
                    cv2.rectangle(canvas,(round(x0*self.scale),round(y0*self.scale)),
                                  (round(x1*self.scale),round(y1*self.scale)),(55,230,65),2)
                cv2.putText(canvas,f'{image_path.name} | cajas: {len(self.boxes)} | S/N/U/Q',
                            (10,25),cv2.FONT_HERSHEY_SIMPLEX,.55,(0,255,255),2)
                cv2.imshow('Etiquetar cajas',canvas)
                key=cv2.waitKey(30)&255
                if key==ord('u') and self.boxes:self.boxes.pop()
                elif key==ord('s'):self.save(image_path)
                elif key==ord('n'):
                    self.save(image_path);break
                elif key in (ord('q'),27):
                    self.save(image_path);cv2.destroyAllWindows();return
        cv2.destroyAllWindows()

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--imagenes',required=True)
    ap.add_argument('--etiquetas',default='dataset_etiquetas')
    args=ap.parse_args()
    Labeler(args.imagenes,args.etiquetas).run()
