"""Recorte de logo a resolución original; barra de Guardar siempre visible.

BananaVision 2.6.1: adapta tamaño al monitor (Raspberry Pi OS) y permite
Ctrl+S/Enter para guardar, Esc para cancelar. No toca la cámara ni redes.
"""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk, messagebox

import cv2
from PIL import Image, ImageTk
from capturas import recortar_fotograma


class DialogoRecorteLogo:
    """El fotograma se congela solo para recortar una copia, sin detener cámara."""

    def __init__(self, parent, frame):
        if frame is None or frame.ndim != 3 or frame.size == 0:
            raise ValueError('No se recibió una fotografía válida de la webcam.')
        self.frame = frame.copy()
        self.resultado = None
        h, w = frame.shape[:2]
        self.win = tk.Toplevel(parent)
        self.win.title('TAYULABS · Seleccionar y guardar logo')
        self.win.transient(parent)
        self.win.resizable(False, False)

        # Evitar desbordar la pantalla. Reservamos espacio para decoración,
        # título, instrucciones y la barra de acciones superior. Incluso si
        # el monitor es pequeño (por ejemplo 1024x600), Guardar es visible.
        screen_w = self.win.winfo_screenwidth()
        screen_h = self.win.winfo_screenheight()
        max_w = max(180, min(980, screen_w - 85))
        max_h = max(150, min(590, screen_h - 195))
        factor = min(1.0, max_w / w, max_h / h)
        self.ancho = max(1, round(w * factor))
        self.alto = max(1, round(h * factor))
        self.start = None
        self.rect = None
        self.rect_id = None

        outer = ttk.Frame(self.win, padding=10)
        outer.pack(fill='both', expand=True)
        ttk.Label(outer,
            text='1. Marca UN logo con el mouse.  2. Pulsa Guardar logo (o Ctrl+S).',
            wraplength=max_w).pack(anchor='w', pady=(0,6))

        # Los botones se muestran ANTES del fotograma; nunca quedan debajo
        # de la imagen. Guardar se habilita solo tras un recorte válido.
        bar = ttk.Frame(outer)
        bar.pack(fill='x', pady=(0,7))
        self.save_button = ttk.Button(bar, text='Guardar logo seleccionado',
                                      command=self._save, state='disabled')
        self.save_button.pack(side='left')
        ttk.Button(bar, text='Cancelar', command=self._cancel).pack(side='right')
        self.status = tk.StringVar(value='Arrastra para seleccionar la parte del logo que deseas guardar.')
        ttk.Label(outer, textvariable=self.status,
                  wraplength=max_w).pack(anchor='w', pady=(0,6))

        thumb = cv2.resize(frame, (self.ancho, self.alto), interpolation=cv2.INTER_AREA)
        self.pil_image = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(thumb, cv2.COLOR_BGR2RGB)))
        self.canvas = tk.Canvas(outer, width=self.ancho, height=self.alto,
                                highlightthickness=1, highlightbackground='#7c917d', cursor='crosshair')
        self.canvas.pack()
        self.canvas.create_image(0, 0, anchor='nw', image=self.pil_image)
        self.canvas.bind('<ButtonPress-1>', self._press)
        self.canvas.bind('<B1-Motion>', self._drag)
        self.canvas.bind('<ButtonRelease-1>', self._release)
        self.win.bind('<Control-s>', self._save)
        self.win.bind('<Return>', self._save)
        self.win.bind('<Escape>', self._cancel)
        self.win.protocol('WM_DELETE_WINDOW', self._cancel)
        self.win.update_idletasks()
        # Abrir dentro del área visible, no fuera del borde inferior.
        x = max(0, (screen_w - self.win.winfo_width()) // 2)
        y = max(0, (screen_h - self.win.winfo_height()) // 2 - 15)
        self.win.geometry(f'+{x}+{y}')
        self.win.grab_set()
        self.canvas.focus_set()
        self.win.wait_window()

    def _bounded(self, event):
        return max(0, min(self.ancho, event.x)), max(0, min(self.alto, event.y))

    def _press(self, event):
        self.start = self._bounded(event)
        self.rect = None
        self.save_button.configure(state='disabled')
        if self.rect_id is not None:
            self.canvas.delete(self.rect_id)
        self.rect_id = self.canvas.create_rectangle(*self.start, *self.start,
                                                    outline='#5bc12f', width=3)

    def _drag(self, event):
        if self.start is None:
            return
        x, y = self._bounded(event)
        self.canvas.coords(self.rect_id, *self.start, x, y)

    def _release(self, event):
        if self.start is None:
            return
        self._drag(event)  # Actualiza borde antes de limpiar self.start.
        x, y = self._bounded(event)
        self.rect = (*self.start, x, y)
        self.start = None
        try:
            crop = recortar_fotograma(self.frame, self.rect, (self.ancho, self.alto))
            self.save_button.configure(state='normal')
            self.status.set(f'Logo seleccionado: {crop.shape[1]} × {crop.shape[0]} píxeles. Pulsa Guardar logo.')
        except ValueError as exc:
            self.rect = None
            self.save_button.configure(state='disabled')
            self.status.set(str(exc))

    def _save(self, event=None):
        if self.rect is None:
            messagebox.showwarning('Seleccionar logo', 'Primero dibuja un rectángulo alrededor del logo.', parent=self.win)
            return
        try:
            self.resultado = recortar_fotograma(self.frame, self.rect,
                                                (self.ancho, self.alto))
        except ValueError as exc:
            messagebox.showwarning('Recorte no válido', str(exc), parent=self.win)
            return
        self.win.destroy()

    def _cancel(self, event=None):
        self.resultado = None
        self.win.destroy()
