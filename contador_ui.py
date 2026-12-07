"""Contador adaptable para pantallas táctiles; nunca pierde dígitos."""
from __future__ import annotations
import tkinter as tk
from tkinter import font as tkfont


def formatear_cantidad(value: int) -> str:
    """Agrupación española: 3000 -> 3.000, 12500 -> 12.500."""
    return f"{int(value):,}".replace(',', '.')


class ContadorAdaptativo(tk.Canvas):
    """Dibuja números usando las dimensiones reales del lienzo.

    Canvas no expande su columna para intentar acomodar el tamaño de letra:
    el texto se reduce *antes* de pintarse cuando crece el número de cajas.
    """
    def __init__(self, parent, *, background='#ffffff', foreground='#48b925'):
        super().__init__(parent, bg=background, highlightthickness=0,
                         bd=0, relief='flat', width=240, height=180)
        self.foreground = foreground
        self.valor = 0
        self._txt = None
        self._font = tkfont.Font(family='DejaVu Sans', size=32, weight='bold')
        self.bind('<Configure>', self._redibujar)

    def set_count(self, value: int):
        value = max(0, int(value))
        if value != self.valor:
            self.valor = value
            self._redibujar()

    def _redibujar(self, event=None):
        width = self.winfo_width()
        height = self.winfo_height()
        if width <= 2 or height <= 2:
            return
        label = formatear_cantidad(self.valor)
        max_width = max(20, width - 24)
        max_height = max(20, height - 30)
        low, high = 8, 220
        # Búsqueda binaria: fuente más grande que cabe sin recorte.
        while low < high:
            size = (low + high + 1) // 2
            self._font.configure(size=size)
            if self._font.measure(label) <= max_width and self._font.metrics('linespace') <= max_height:
                low = size
            else:
                high = size - 1
        self._font.configure(size=low)
        if self._txt is None:
            self._txt = self.create_text(width//2, height//2, text=label,
                                         font=self._font, fill=self.foreground,
                                         anchor='center')
        else:
            self.coords(self._txt, width//2, height//2)
            self.itemconfigure(self._txt, text=label, font=self._font)
