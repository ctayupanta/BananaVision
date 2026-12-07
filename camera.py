"""Captura V4L2 separada de inferencia: solo procesa la imagen mas reciente.

La vista previa y la captura siguen vivas mientras ONNX Runtime infiere en su hilo.
No hay cola de fotogramas, por lo que no acumulamos latencia cuando la inferencia
es mas lenta que la camara. El seguimiento solo recibe resultados nuevos.
"""
from __future__ import annotations

from collections import deque
import threading
import time

import cv2
import numpy as np

from vision import BrandRecognizer, annotate, resize_limit
from cajas import draw_boxes


class CameraWorker:
    def __init__(self, recognizer: BrandRecognizer, index=0, width=1280, height=720,
                 process_width=640, period=0.08, on_detections=None,
                 line_orientation='vertical', line_position=0.62, generate_preview=True,
                 box_vision=None, camera_fps=30):
        self.recognizer = recognizer
        self.box_vision = box_vision
        self.track_snapshots = []
        self.index = index
        self.width, self.height = width, height
        self.camera_fps = camera_fps
        self.process_width = process_width
        self.period = max(0.02, period)
        self.on_detections = on_detections
        self.line_orientation = line_orientation
        self.line_position = line_position
        self.generate_preview = generate_preview
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.frame_event = threading.Event()
        self.thread = None
        self.analysis_thread = None
        self.raw = None
        self.latest_frame = None
        self.frame_seq = 0
        self.jpeg = None
        self.matches = []
        self.roi = None
        self.camera_ok = False
        self.error = 'Conectando camara…'
        self.detect_ms = 0.0
        self.analysis_fps = 0.0
        self.capture_fps = 0.0
        self.capture_width, self.capture_height = 0, 0
        self._analysis_times = deque(maxlen=25)
        self.last_analysis = 0.0

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self.stop_event.clear()
        self.frame_event.clear()
        self.analysis_thread = threading.Thread(target=self._analyze_loop, daemon=True,
                                                name='bananavision-inferencia')
        self.thread = threading.Thread(target=self._run, daemon=True, name='usb-camera')
        self.analysis_thread.start()
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        self.frame_event.set()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=3)
        if self.analysis_thread and self.analysis_thread.is_alive():
            self.analysis_thread.join(timeout=3)

    def get_raw(self):
        with self.lock:
            return self.raw.copy() if self.raw is not None else None

    def get_jpeg(self):
        with self.lock:
            return self.jpeg

    def set_roi(self, roi):
        with self.lock:
            self.roi = roi

    def status(self):
        with self.lock:
            return {
                'camera_ok': self.camera_ok,
                'message': self.error,
                'matches': list(self.matches),
                'tracks': list(self.track_snapshots),
                'roi': self.roi,
                'detect_ms': round(self.detect_ms, 1),
                'analysis_fps': round(self.analysis_fps, 2),
                'capture_fps': round(self.capture_fps, 2),
                'capture_width': self.capture_width,
                'capture_height': self.capture_height,
                'last_analysis': self.last_analysis,
                'references_loaded': self.recognizer.count(),
            }

    def _publish_placeholder(self, message):
        if not self.generate_preview:
            with self.lock:
                self.camera_ok = False
                self.error = message
                self.matches = []
            return
        placeholder = np.zeros((480, 800, 3), dtype=np.uint8)
        placeholder[:] = (24, 36, 25)
        cv2.putText(placeholder, 'BANANAVISION', (215, 200), cv2.FONT_HERSHEY_SIMPLEX,
                    1.35, (55, 200, 100), 3, cv2.LINE_AA)
        cv2.putText(placeholder, message[:62], (55, 270), cv2.FONT_HERSHEY_SIMPLEX,
                    0.65, (240, 245, 240), 2, cv2.LINE_AA)
        ok, buf = cv2.imencode('.jpg', placeholder, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
        with self.lock:
            self.camera_ok = False
            self.error = message
            self.matches = []
            if ok:
                self.jpeg = buf.tobytes()

    def _analyze_loop(self):
        last_seq = -1
        next_start = 0.0
        while not self.stop_event.is_set():
            self.frame_event.wait(timeout=0.25)
            if self.stop_event.is_set():
                break
            delay = next_start - time.monotonic()
            if delay > 0 and self.stop_event.wait(delay):
                break
            with self.lock:
                frame = self.latest_frame
                seq = self.frame_seq
                roi = self.roi
                self.frame_event.clear()
            if frame is None or seq == last_seq:
                continue
            last_seq = seq
            start = time.monotonic()
            next_start = start + self.period  # El periodo empieza al COMENZAR, no al acabar.
            try:
                output = resize_limit(frame, self.process_width)
                matches = (self.box_vision.detect(output, roi, detail_frame=frame) if self.box_vision is not None
                           else self.recognizer.detect(output, roi))
            except Exception as exc:
                matches = []
                with self.lock:
                    self.error = f'Error al analizar: {str(exc)[:120]}'
            elapsed = 1000 * (time.monotonic() - start)
            now = time.monotonic()
            with self.lock:
                self.matches = matches
                self.detect_ms = elapsed
                self.last_analysis = time.time()
                self._analysis_times.append(now)
                times = self._analysis_times
                if len(times) >= 2 and times[-1] - times[0] > 0:
                    self.analysis_fps = (len(times)-1) / (times[-1]-times[0])
            if self.on_detections is not None:
                try:
                    snapshots = self.on_detections(matches, output.shape[1], output.shape[0])
                    if snapshots is not None:
                        if self.box_vision is not None and hasattr(self.box_vision,'set_tracks'):
                            self.box_vision.set_tracks(snapshots)
                        with self.lock:
                            self.track_snapshots = snapshots
                except Exception as exc:
                    with self.lock:
                        self.error = f'Error al contar: {str(exc)[:120]}'

    def _run(self):
        while not self.stop_event.is_set():
            try:
                backend = cv2.CAP_V4L2 if hasattr(cv2, 'CAP_V4L2') else cv2.CAP_ANY
                cap = cv2.VideoCapture(self.index, backend)
                if not cap.isOpened():
                    cap.release()
                    cap = cv2.VideoCapture(self.index)
                if not cap.isOpened():
                    cap.release()
                    self._publish_placeholder(f'No se encuentra la webcam: {self.index}')
                    self.stop_event.wait(2.5)
                    continue
                cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                cap.set(cv2.CAP_PROP_FPS, self.camera_fps)
                next_display = 0.0
                failures = 0
                cap_frames = 0
                cap_since = time.monotonic()
                while not self.stop_event.is_set():
                    ok, frame = cap.read()
                    if not ok or frame is None:
                        failures += 1
                        if failures > 12:
                            break
                        self.stop_event.wait(.06)
                        continue
                    failures = 0
                    now = time.monotonic()
                    cap_frames += 1
                    if now - cap_since >= 1.0:
                        with self.lock:
                            self.capture_fps = cap_frames / max(0.001, now - cap_since)
                        cap_since = now
                        cap_frames = 0
                    # No conservar fotogramas anteriores. La IA toma el mas reciente.
                    with self.lock:
                        self.latest_frame = frame
                        self.frame_seq += 1
                        self.capture_width, self.capture_height = frame.shape[1], frame.shape[0]
                        if self.generate_preview:
                            self.raw = frame
                        roi = self.roi
                        matches = list(self.matches)
                        tracks = list(self.track_snapshots)
                        self.camera_ok = True
                    self.frame_event.set()
                    if not self.generate_preview or now < next_display:
                        continue
                    next_display = now + 0.09  # Limite de la VISTA; la deteccion va por su hilo.
                    output = resize_limit(frame, self.process_width)
                    annotated = (draw_boxes(output, matches, roi, tracks)
                                 if self.box_vision is not None else annotate(output, matches, roi))
                    if self.line_orientation == 'vertical':
                        p = round(annotated.shape[1] * self.line_position)
                        cv2.line(annotated, (p,0), (p,annotated.shape[0]),(0,205,255),2)
                    else:
                        p = round(annotated.shape[0] * self.line_position)
                        cv2.line(annotated, (0,p), (annotated.shape[1],p),(0,205,255),2)
                    ok, encoded = cv2.imencode('.jpg', annotated,
                                               [int(cv2.IMWRITE_JPEG_QUALITY), 70])
                    if ok:
                        with self.lock:
                            self.jpeg = encoded.tobytes()
                cap.release()
                if not self.stop_event.is_set():
                    self._publish_placeholder('Se perdio senal USB; reconectando…')
                    self.stop_event.wait(.7)
            except Exception as exc:
                self._publish_placeholder(f'Problema de camara: {str(exc)[:80]}')
                self.stop_event.wait(2)
