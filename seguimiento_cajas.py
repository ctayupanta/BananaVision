"""Tracking físico de cajas, votación de logo y conteo exactamente una vez POR TRACK.

No equivale a garantía estadística de conteo sin errores si el detector pierde objetos.
"""
from __future__ import annotations
from collections import Counter
from dataclasses import dataclass, field
import math
import time

from cajas import box_iou


@dataclass
class BoxTrack:
    id:int
    bbox:list
    ts:float
    hits:int=1
    first_side:int=0
    counted:bool=False
    vx:float=0.0
    vy:float=0.0
    labels:Counter=field(default_factory=Counter)

    def dominant_label(self):
        return self.labels.most_common(1)[0][0] if self.labels else 'sin_identificar'

    def snapshot(self):
        return {'id':self.id,'bbox':list(self.bbox),'counted':self.counted,
                'brand_id':self.dominant_label(),'hits':self.hits}


def center(bb):
    x,y,w,h=bb
    return (x+w/2,y+h/2)


class BoxLineCounter:
    def __init__(self,orientation='vertical',position=.62,direction='positivo',
                 min_hits=3,deadband=.022,ttl=1.6,count_unknown=True):
        self.orientation=orientation
        self.position=float(position)
        self.direction=direction
        self.min_hits=int(min_hits)
        self.deadband=deadband
        self.ttl=ttl
        self.count_unknown=count_unknown
        self.tracks={}
        self.next_id=1
        self.total=0

    def _side(self,bb,w,h):
        axis=center(bb)[0]/max(1,w) if self.orientation=='vertical' else center(bb)[1]/max(1,h)
        if axis < self.position-self.deadband:return -1
        if axis > self.position+self.deadband:return 1
        return 0

    def update(self, boxes,width,height,now=None):
        now=time.monotonic() if now is None else float(now)
        self.tracks={i:t for i,t in self.tracks.items() if now-t.ts<=self.ttl}
        assigned_tracks=set()
        assigned_dets=set()
        pairs=[]
        # Asociación uno-a-uno: velocidad + tamaño + intersección, NO por marca.
        for j,b in enumerate(boxes):
            bb=b['bbox']; cx,cy=center(bb)
            for tid,t in self.tracks.items():
                oldx,oldy=center(t.bbox)
                dt=max(0.02,min(self.ttl,now-t.ts))
                px=oldx+t.vx*dt
                py=oldy+t.vy*dt
                d=math.hypot((cx-px)/max(40,bb[2],t.bbox[2]),
                             (cy-py)/max(40,bb[3],t.bbox[3]))
                size=max(bb[2]/max(1,t.bbox[2]),t.bbox[2]/max(1,bb[2]),
                         bb[3]/max(1,t.bbox[3]),t.bbox[3]/max(1,bb[3]))
                if d>1.2 or size>2.1:continue
                overlap=box_iou(bb,t.bbox)
                cost=d+max(0,size-1)*.35-.28*overlap
                pairs.append((cost,j,tid))
        pairs.sort(key=lambda p:p[0])
        for cost,j,tid in pairs:
            if j in assigned_dets or tid in assigned_tracks:continue
            if cost>1.30:continue
            assigned_dets.add(j);assigned_tracks.add(tid)
            t=self.tracks[tid]; oldx,oldy=center(t.bbox);cx,cy=center(boxes[j]['bbox'])
            dt=max(.02,now-t.ts)
            t.vx=.5*t.vx+.5*(cx-oldx)/dt
            t.vy=.5*t.vy+.5*(cy-oldy)/dt
            t.bbox=list(boxes[j]['bbox']); t.ts=now;t.hits+=1
            if boxes[j].get('brand_id'):
                t.labels[boxes[j]['brand_id']]+=1
        for j,b in enumerate(boxes):
            if j in assigned_dets:continue
            t=BoxTrack(id=self.next_id,bbox=list(b['bbox']),ts=now)
            if b.get('brand_id'):t.labels[b['brand_id']]+=1
            self.tracks[t.id]=t
            assigned_tracks.add(t.id)
            self.next_id+=1
        results=[]
        for tid in assigned_tracks:
            t=self.tracks[tid]
            side=self._side(t.bbox,width,height)
            # No cuenta apariciones en mitad de línea: exigir lado inicial claro.
            if side and not t.first_side:
                t.first_side=side
            elif (side and t.first_side and side!=t.first_side and
                  t.hits>=self.min_hits and not t.counted):
                wanted=(t.first_side == -1) if self.direction=='positivo' else (t.first_side==1)
                if wanted:
                    label=t.dominant_label()
                    if self.count_unknown or label!='sin_identificar':
                        t.counted=True
                        self.total+=1
                        results.append(label)
        return results

    def snapshots(self):
        return [t.snapshot() for t in self.tracks.values()]

    def reset_tracks(self):
        self.tracks.clear()


class HybridLineCounter(BoxLineCounter):
    """Un solo identificador por trayectoria aunque cambie ONNX ↔ logo.

    Asociación mixta conservadora: si ONNX aparece o desaparece, puede
    continuar el ID si la localización previa del logo queda dentro de su
    caja física. No puede garantizar separación de dos cajas completamente
    superpuestas cuando no existe detección ONNX.
    """
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.sources = {}
        self.logo_boxes = {}

    @staticmethod
    def _contains(rect, point, margin=.10):
        x,y,w,h=rect
        px,py=point
        return x-margin*w <= px <= x+w*(1+margin) and y-margin*h <= py <= y+h*(1+margin)

    def _cost(self, t, det, now):
        bb=det['bbox'];cx,cy=center(bb)
        oldx,oldy=center(t.bbox)
        dt=max(.02,min(self.ttl,now-t.ts))
        px=oldx+t.vx*dt;py=oldy+t.vy*dt
        source=det.get('source','onnx')
        previous=self.sources.get(t.id,'onnx')
        logo=det.get('brand_id')
        current=t.dominant_label()
        # Solo asociar dos logos por la misma marca si ya tenemos etiqueta.
        if previous=='logo_respaldo' and source=='logo_respaldo' and logo!=current:
            return None
        if logo and current!='sin_identificar' and current!=logo:
            return None
        d=math.hypot((cx-px)/max(40,bb[2],t.bbox[2]),
                     (cy-py)/max(40,bb[3],t.bbox[3]))
        size=max(bb[2]/max(1,t.bbox[2]),t.bbox[2]/max(1,bb[2]),
                 bb[3]/max(1,t.bbox[3]),t.bbox[3]/max(1,bb[3]))
        if source!=previous:
            # Evita dos tracks por alternancia del modelo: logo detectado
            # contenido en caja física o último logo contenido en caja nueva.
            if source=='logo_respaldo' and previous!='logo_respaldo':
                if self._contains(t.bbox, (cx,cy)):
                    return .20 + .50 * math.hypot((cx-oldx)/max(40,t.bbox[2]),
                                                  (cy-oldy)/max(40,t.bbox[3]))
            elif previous=='logo_respaldo' and source!='logo_respaldo':
                old_logo=self.logo_boxes.get(t.id,t.bbox)
                if self._contains(bb,center(old_logo)):
                    return .20 + .50 * math.hypot((oldx-cx)/max(40,bb[2]),
                                                  (oldy-cy)/max(40,bb[3]))
            # Sin relación espacial clara, no fusionar solo por igual marca.
            return None
        if d>1.2 or size>2.1:
            return None
        from cajas import box_iou
        cost=d + max(0,size-1)*.35 - .28*box_iou(bb,t.bbox)
        return cost if cost <=1.30 else None

    def update(self,boxes,width,height,now=None):
        now=time.monotonic() if now is None else float(now)
        self.tracks={i:t for i,t in self.tracks.items() if now-t.ts<=self.ttl}
        self.sources={i:v for i,v in self.sources.items() if i in self.tracks}
        self.logo_boxes={i:v for i,v in self.logo_boxes.items() if i in self.tracks}
        assigned_tracks=set(); assigned_dets=set(); pairs=[]
        for j,b in enumerate(boxes):
            for tid,t in self.tracks.items():
                cost=self._cost(t,b,now)
                if cost is not None:
                    pairs.append((cost,j,tid))
        pairs.sort()
        for cost,j,tid in pairs:
            if j in assigned_dets or tid in assigned_tracks:continue
            assigned_dets.add(j);assigned_tracks.add(tid)
            t=self.tracks[tid]
            oldx,oldy=center(t.bbox)
            cx,cy=center(boxes[j]['bbox'])
            dt=max(.02,now-t.ts)
            # No extrapolar la velocidad desde centros de fuentes distintas.
            if self.sources.get(tid,'onnx')==boxes[j].get('source','onnx'):
                t.vx=.5*t.vx+.5*(cx-oldx)/dt
                t.vy=.5*t.vy+.5*(cy-oldy)/dt
            else:
                t.vx=0;t.vy=0
            t.bbox=list(boxes[j]['bbox']);t.ts=now;t.hits+=1
            if boxes[j].get('brand_id'):
                t.labels[boxes[j]['brand_id']]+=1
            self.sources[tid]=boxes[j].get('source','onnx')
            if boxes[j].get('logo_bbox'):
                self.logo_boxes[tid]=list(boxes[j]['logo_bbox'])
        for j,b in enumerate(boxes):
            if j in assigned_dets:continue
            t=BoxTrack(id=self.next_id,bbox=list(b['bbox']),ts=now)
            if b.get('brand_id'):t.labels[b['brand_id']]+=1
            self.tracks[t.id]=t;assigned_tracks.add(t.id)
            self.sources[t.id]=b.get('source','onnx')
            if b.get('logo_bbox'):
                self.logo_boxes[t.id]=list(b['logo_bbox'])
            self.next_id+=1
        results=[]
        for tid in assigned_tracks:
            t=self.tracks[tid]
            side=self._side(t.bbox,width,height)
            if side and not t.first_side:
                t.first_side=side
            elif (side and t.first_side and side!=t.first_side and
                  t.hits>=self.min_hits and not t.counted):
                wanted=(t.first_side==-1) if self.direction=='positivo' else (t.first_side==1)
                if wanted:
                    label=t.dominant_label()
                    if self.count_unknown or label!='sin_identificar':
                        t.counted=True;self.total+=1;results.append(label)
        return results

    def snapshots(self):
        return [{**t.snapshot(),'source':self.sources.get(t.id,'onnx')} for t in self.tracks.values()]

    def reset_tracks(self):
        super().reset_tracks()
        self.sources.clear()
        self.logo_boxes.clear()
