"""Conteos grandes no cambian el total registrado ni se recortan en pantalla."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from contador_ui import formatear_cantidad, ContadorAdaptativo


class CounterDisplayTests(unittest.TestCase):
    def test_spanish_thousands(self):
        samples={0:'0',23:'23',999:'999',1000:'1.000',3000:'3.000',12500:'12.500',
                 1234567:'1.234.567'}
        for value, expected in samples.items():
            self.assertEqual(formatear_cantidad(value), expected)

    def test_canvas_never_crops_big_counters(self):
        import tkinter as tk
        root=tk.Tk()
        root.geometry('320x500')
        canvas=ContadorAdaptativo(root)
        canvas.pack(fill='both',expand=True)
        root.update()
        for n in (0,23,3000,12500,999999,10000000):
            canvas.set_count(n)
            root.update()
            bbox=canvas.bbox(canvas._txt)
            self.assertIsNotNone(bbox)
            self.assertGreaterEqual(bbox[0], 0, str(n))
            self.assertLessEqual(bbox[2], canvas.winfo_width(), str(n))
        root.destroy()

if __name__=='__main__':
    unittest.main()
