"""Detección física de cajas (experimental por contornos / ONNX entrenado).

Una caja es una instancia, aunque tenga el mismo logo impreso en varias caras.
No utiliza modelos generales COCO para inventar una clase 'caja de banano'.
"""
from __future__ import annotations

from pathlib import Path
from color_cajas import evaluar_colores
import cv2
import numpy as np


def crop_roi(frame, roi):
    h, w = frame.shape[:2]
    if roi is None:
        return frame, 0, 0
    x0 = max(0, min(w - 1, round(float(roi[0]) * w)))
    y0 = max(0, min(h - 1, round(float(roi[1]) * h)))
    x1 = max(x0+1, min(w, round((float(roi[0])+float(roi[2]))*w)))
    y1 = max(y0+1, min(h, round((float(roi[1])+float(roi[3]))*h)))
    return frame[y0:y1, x0:x1], x0, y0


def box_iou(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    x0, y0 = max(ax,bx), max(ay,by)
    x1, y1 = min(ax+aw,bx+bw), min(ay+ah,by+bh)
    inter = max(0,x1-x0)*max(0,y1-y0)
    return inter/max(1.0, aw*ah+bw*bh-inter)


def nms(detections, iou_threshold=.42, max_boxes=20):
    ordered = sorted(detections, key=lambda d:d.get('confidence',0), reverse=True)
    selected=[]
    for det in ordered:
        if all(box_iou(det['bbox'], s['bbox']) < iou_threshold for s in selected):
            selected.append(det)
        if len(selected)>=max_boxes:
            break
    return selected


class ContourBoxDetector:
    """Solo prueba de laboratorio. Cajas en contacto pueden fusionarse."""
    def __init__(self, min_area_ratio=.012):
        self.min_area_ratio=min_area_ratio

    def detect(self, frame, roi=None):
        part, ox, oy = crop_roi(frame,roi)
        h,w = part.shape[:2]
        if h < 40 or w < 40: return []
        # Contornos cerrados + filtrado geométrico. No sustituye a la red entrenada.
        gray=cv2.cvtColor(part,cv2.COLOR_BGR2GRAY)
        gray=cv2.GaussianBlur(gray,(5,5),0)
        edges=cv2.Canny(gray,45,125)
        edges=cv2.morphologyEx(edges,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8),iterations=2)
        contours,_=cv2.findContours(edges,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
        found=[]
        for cnt in contours:
            area=cv2.contourArea(cnt)
            if area < h*w*self.min_area_ratio:continue
            x,y,bw,bh=cv2.boundingRect(cnt)
            if bw < 45 or bh < 35:continue
            ratio=bw/max(1,bh)
            if not .50<=ratio<=4.2:continue
            fill=area/max(1,bw*bh)
            if fill<.48:continue
            # Descartar una zona casi igual al ROI entero (fondo conectado).
            if bw*bh > .88*h*w:continue
            polygon=cv2.approxPolyDP(cnt,.035*cv2.arcLength(cnt,True),True)
            if len(polygon)>10:continue
            found.append({'bbox':[x+ox,y+oy,bw,bh], 'confidence':round(min(.75,fill),3),
                          'tipo':'caja', 'source':'contornos_experimental'})
        return nms(found,iou_threshold=.35)


class YoloOnnxBoxDetector:
    """Inferencia ONNX Runtime CPU para un YOLOv8/YOLO11 ONNX 1 clase `caja`.

    Detecta cajas con:
    - un ONNX YOLOv8/11 entrenado para UNA clase caja [1,5,N].
    - el modelo de logística de demostración de 20 clases [1,24,N],
      tomando EXCLUSIVAMENTE la clase 2 = 'cardboard box'.
    - salidas post-NMS [N,6] (xyxy,score,class=0).
    NOTA: el modelo logístico genérico NO está validado en una empacadora.
    """
    def __init__(self, model_path, input_size=640, confidence=.48):
        path=Path(model_path).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f'Modelo de cajas inexistente: {path}. Entrena/carga un ONNX de una clase.')
        # OpenCV DNN 4.6 de Raspberry Pi OS no importa ciertos Reshape
        # de YOLOv8; usar ONNX Runtime de forma EXCLUSIVA para este modelo.
        # OpenCV sigue siendo usado para webcam, ORB y preprocesamiento.
        try:
            import onnxruntime as ort
        except ImportError as exc:
            raise RuntimeError(
                'Falta ONNX Runtime en este Python. Instala la actualización con '
                './instalar_raspberry.sh y abre la app con ./iniciar.sh. '
                'Requiere Raspberry Pi OS de 64 bits (aarch64).'
            ) from exc
        try:
            options = ort.SessionOptions()
            options.intra_op_num_threads = 2
            options.inter_op_num_threads = 1
            self.session = ort.InferenceSession(
                str(path), sess_options=options, providers=['CPUExecutionProvider'])
            inp = self.session.get_inputs()
            outputs = self.session.get_outputs()
            if len(inp) != 1 or not outputs:
                raise ValueError('Se esperaba 1 entrada y al menos 1 salida ONNX.')
            self.input_name = inp[0].name
            self.output_name = outputs[0].name
            shape = inp[0].shape
            if len(shape) != 4 or shape[1] != 3:
                raise ValueError(f'Formato ONNX no compatible: entrada {shape}, esperado [1,3,H,W].')
            dims = shape[-2:]
            if all(isinstance(v, int) and v > 0 for v in dims):
                if dims[0] != dims[1]:
                    raise ValueError(f'Modelo ONNX requiere entrada cuadrada, recibió {shape}.')
                input_size = dims[0]
        except Exception as exc:
            raise RuntimeError(
                'No se pudo abrir el ONNX con ONNX Runtime: '
                f'{exc}. Comprueba que el archivo se descargó completo y sea un detector YOLO compatible.'
            ) from exc
        self.net = None  # No cargar este modelo con cv2.dnn.readNetFromONNX.
        self.input_size = int(input_size)
        self.confidence = float(confidence)
        # Identificar el modelo público por hash SHA-256, no únicamente por nombre.
        # Un ONNX de 20 clases distinto podría tener índices incompatibles.
        self.modelo_logistica = False
        try:
            from modelo_logistica import verificar_modelo_logistica
            self.modelo_logistica = verificar_modelo_logistica(path)
        except ImportError:
            pass

    def detect(self, frame, roi=None):
        part, ox, oy=crop_roi(frame,roi)
        hh,ww=part.shape[:2]
        sz=self.input_size
        scale=min(sz/ww,sz/hh)
        neww,newh=round(ww*scale),round(hh*scale)
        resized=cv2.resize(part,(neww,newh))
        padx=(sz-neww)//2
        pady=(sz-newh)//2
        canvas=np.full((sz,sz,3),114,dtype=np.uint8)
        canvas[pady:pady+newh,padx:padx+neww]=resized
        blob=cv2.dnn.blobFromImage(canvas,1/255.0,(sz,sz),swapRB=True,crop=False)
        session = getattr(self, 'session', None)
        if session is not None:
            # float32 NCHW: entrada estándar de YOLOv8/YOLO11.
            out = np.asarray(session.run([self.output_name],
                       {self.input_name: np.ascontiguousarray(blob, dtype=np.float32)})[0]).squeeze()
        else:
            # Compatibilidad con los dobles (FakeNet) de pruebas existentes.
            # En producción el constructor exige ONNX Runtime.
            self.net.setInput(blob)
            out = np.asarray(self.net.forward()).squeeze()
        if out.ndim!=2:
            raise RuntimeError(f'Salida ONNX no compatible {out.shape}. Exporta detector de 1 clase sin NMS.')
        dets=[]
        # Salidas raw YOLOv8/v11: [C,N] o [N,C].
        # 5 = 4 bbox + una clase; 24 = 4 bbox + 20 clases del modelo logístico.
        # No se adivinan arbitrariamente otras clases: podría confundir el conteo.
        if out.shape[0] in (5,24) and out.shape[1] not in (5,24):
            out=out.T
        if out.shape[1]==5:
            for xc,yc,bw,bh,score in out:
                if not np.isfinite(score) or score<self.confidence:continue
                x=(float(xc)-float(bw)/2-padx)/scale+ox
                y=(float(yc)-float(bh)/2-pady)/scale+oy
                bw=float(bw)/scale; bh=float(bh)/scale
                self._append(dets,x,y,bw,bh,float(score),ox,oy,ww,hh)
        elif out.shape[1]==24:
            # MTerryJack/Element-Detect-WarehouseLogistics, orden verificado de
            # class_names.txt: 0 barcode, 1 car, 2 cardboard box, ...
            # Este branch no pretende aceptar cualquier ONNX de 20 clases.
            if not getattr(self,'modelo_logistica', False):
                raise RuntimeError('ONNX multiclase: selecciona el modelo logístico de prueba mediante el instalador. No se adivina la clase caja.')
            for xc,yc,bw,bh,score in out[:,[0,1,2,3,6]]:
                if not np.isfinite(score) or score<self.confidence: continue
                x=(float(xc)-float(bw)/2-padx)/scale+ox
                y=(float(yc)-float(bh)/2-pady)/scale+oy
                self._append(dets,x,y,float(bw)/scale,float(bh)/scale,float(score),ox,oy,ww,hh)
        elif out.shape[1]==6:
            for x1,y1,x2,y2,score,cls in out:
                if not np.isfinite(score) or score<self.confidence or int(cls)!=0:continue
                x=(float(x1)-padx)/scale+ox
                y=(float(y1)-pady)/scale+oy
                bw=(float(x2)-float(x1))/scale
                bh=(float(y2)-float(y1))/scale
                self._append(dets,x,y,bw,bh,float(score),ox,oy,ww,hh)
        else:
            raise RuntimeError(f'Salida ONNX {out.shape} no soportada: detector debe tener UNA clase `caja`.')
        return nms(dets,.42,24)

    @staticmethod
    def _append(result,x,y,w,h,score,ox,oy,rw,rh):
        x0=max(ox,int(round(x))); y0=max(oy,int(round(y)))
        x1=min(ox+rw,int(round(x+w))); y1=min(oy+rh,int(round(y+h)))
        if x1-x0<24 or y1-y0<24:return
        result.append({'bbox':[x0,y0,x1-x0,y1-y0], 'confidence':round(score,3),
                       'tipo':'caja', 'source':'onnx'})


class BoxVision:
    """Primero caja física; luego marca combinando referencias fotográficas.

    ONNX procesa una imagen reducida, pero el logo se reconoce en la
    resolución ORIGINAL de la webcam para recuperar letras y detalles finos.
    Recuerda las marcas de tracks ya clasificados para reducir uso de CPU.
    """
    def __init__(self, recognizer, detector, max_classify=3,
                 line_orientation="vertical", line_position=.62,
                 colores_cajas=('cafe','blanco','amarillo'), filtrar_por_color=False):
        self.recognizer = recognizer
        self.detector = detector
        self.max_classify = max_classify
        self.line_orientation = line_orientation
        self.line_position = line_position
        self._previous_tracks = []
        self.colores_cajas = tuple(colores_cajas)
        self.filtrar_por_color = bool(filtrar_por_color)

    def set_tracks(self, snapshots):
        self._previous_tracks = list(snapshots or [])

    def _remembered_label(self, box):
        matches = []
        for track in self._previous_tracks:
            label = track.get('brand_id')
            if not label or label == 'sin_identificar':
                continue
            overlap = box_iou(box['bbox'], track['bbox'])
            if overlap > .60:
                matches.append((overlap, track))
        if not matches:
            return None
        matches.sort(key=lambda item:item[0], reverse=True)
        if len(matches) > 1 and matches[1][0] > matches[0][0] - .20:
            return None  # dos tracks posibles: no transferir logo ambiguo
        return matches[0][1]['brand_id']

    @staticmethod
    def _crop_high_res(full_image, bbox, detector_shape):
        """Transforma el bbox del detector al espacio de la webcam original."""
        dh, dw = detector_shape
        hh, ww = full_image.shape[:2]
        x, y, w, h = bbox
        sx, sy = ww / dw, hh / dh
        # Pequeño margen por cajas incompletas; no invadir cajas vecinas.
        pad_x, pad_y = w * .03, h * .03
        x0 = max(0, int((x - pad_x) * sx))
        y0 = max(0, int((y - pad_y) * sy))
        x1 = min(ww, int((x + w + pad_x) * sx))
        y1 = min(hh, int((y + h + pad_y) * sy))
        return full_image[y0:y1, x0:x1]

    def detect(self, frame, roi=None, detail_frame=None):
        boxes = self.detector.detect(frame, roi)
        if not boxes:
            return boxes
        # Colores se calculan SOLO sobre propuestas de ONNX/contornos.
        # Nunca generan cajas por sí solos, y no interfieren con los logos.
        checked = []
        for box in boxes:
            evidence = evaluar_colores(frame, box['bbox'], self.colores_cajas)
            box.update(evidence)
            if not self.filtrar_por_color or evidence['color_coincide']:
                checked.append(box)
        boxes = checked
        if not boxes or self.recognizer.count() == 0:
            return boxes
        H, W = frame.shape[:2]
        # Copiar clases previamente confirmadas de un track, no gastar ORB
        # una y otra vez sobre una marca que ya sabemos qué es.
        for box in boxes:
            label = self._remembered_label(box)
            if label:
                box['brand_id'] = label
        def priority(b):
            x, y, w, h = b['bbox']
            axis = (x+w/2)/W if self.line_orientation == 'vertical' else (y+h/2)/H
            return abs(axis-self.line_position)
        candidates = [b for b in boxes if not b.get('brand_id')]
        source = detail_frame if detail_frame is not None else frame
        for box in sorted(candidates, key=priority)[:self.max_classify]:
            part = self._crop_high_res(source, box['bbox'], (H,W))
            if part.size == 0:
                continue
            # Implementación normal + compatibilidad con pruebas existentes.
            if hasattr(self.recognizer, 'classify_box'):
                best = self.recognizer.classify_box(part)
            else:
                logos = self.recognizer.detect(part)
                best = max(logos,key=lambda v:v.get('inliers',0)) if logos else None
            if best:
                box['brand_id'] = best['brand_id']
                box['brand'] = best.get('brand', best['brand_id'])
        return boxes


def draw_boxes(frame,matches,roi=None,tracks=None):
    canvas=frame.copy()
    h,w=canvas.shape[:2]
    if roi is not None:
        x,y,rw,rh=roi
        cv2.rectangle(canvas,(round(x*w),round(y*h)),(round((x+rw)*w),round((y+rh)*h)),(20,215,235),2)
    for m in matches:
        x,y,bw,bh=m['bbox']
        brand=m.get('brand_id','MARCA NO IDENTIFICADA')
        fallback=m.get('source')=='logo_respaldo'
        ink=(0,160,255) if fallback else (50,195,65)
        cv2.rectangle(canvas,(x,y),(x+bw,y+bh),ink,2)
        if fallback:
            label=f'LOGO APOYO | {brand} (NO caja fisica)'
        elif m.get('source')=='contornos_experimental':
            label=f'CONTORNO PRUEBA | {brand} (SIN CONTEO)'
        else:
            label=f"CAJA ONNX | {brand} | {m.get('color_caja','?')}"
        cv2.putText(canvas,label,(max(0,x),max(18,y-7)),cv2.FONT_HERSHEY_SIMPLEX,.43,ink,2,cv2.LINE_AA)
    if tracks:
        for t in tracks:
            x,y,bw,bh=t['bbox']
            txt=f"ID {t['id']} {'CONTADA' if t['counted'] else 'EN SEGUIMIENTO'}"
            cv2.putText(canvas,txt,(max(0,x), min(h-8,y+bh+17)),cv2.FONT_HERSHEY_SIMPLEX,.5,(0,230,255),2,cv2.LINE_AA)
    return canvas
