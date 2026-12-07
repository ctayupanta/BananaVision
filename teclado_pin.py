"""Teclado numérico táctil; modal y sin depender del teclado del sistema."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk


class TecladoPIN:
    def __init__(self, parent, titulo='Acceso de administrador', mensaje='Introduce tu PIN', validar=None):
        self.parent = parent
        self.validar = validar
        self.resultado = None
        self.valor = ''
        self.win = tk.Toplevel(parent)
        self.win.title(titulo)
        self.win.configure(bg='#101810')
        self.win.resizable(False, False)
        self.win.transient(parent)
        self.win.protocol('WM_DELETE_WINDOW', self._cancelar)
        self.win.bind('<Escape>', lambda e: self._cancelar())
        self.win.bind('<Return>', lambda e: self._aceptar())
        for number in '0123456789':
            self.win.bind(number, lambda e, n=number: self._digit(n))
        self.win.bind('<BackSpace>', lambda e: self._borrar())
        self.win.bind('<Delete>', lambda e: self._limpiar())
        panel = tk.Frame(self.win, bg='#101810', padx=22, pady=18)
        panel.pack(fill='both', expand=True)
        tk.Label(panel, text=titulo, font=('DejaVu Sans', 17, 'bold'),
                 fg='#eaf6e9', bg='#101810').pack(pady=(0,7))
        tk.Label(panel, text=mensaje, font=('DejaVu Sans', 10), fg='#b1c8af',
                 bg='#101810', wraplength=340).pack(pady=(0,8))
        self.entry_var = tk.StringVar(value='')
        tk.Label(panel, textvariable=self.entry_var, bg='#1b2a1c', fg='white',
                 font=('DejaVu Sans', 26, 'bold'), width=11, height=1).pack(pady=(5,12))
        self.feedback = tk.StringVar(value='PIN de 6 a 8 dígitos')
        tk.Label(panel, textvariable=self.feedback, bg='#101810', fg='#f0c78b',
                 wraplength=330, font=('DejaVu Sans', 10)).pack(pady=(0,8))
        self.compact = self.win.winfo_screenheight() < 680
        grid = tk.Frame(panel, bg='#101810')
        grid.pack()
        keys = [('1', 0, 0), ('2', 0, 1), ('3', 0, 2),
                ('4', 1, 0), ('5', 1, 1), ('6', 1, 2),
                ('7', 2, 0), ('8', 2, 1), ('9', 2, 2)]
        for n, r, c in keys:
            self._key(grid, n, r, c, lambda digit=n: self._digit(digit), compact=self.compact)
        self._key(grid, '⌫', 3, 0, self._borrar, compact=self.compact)
        self._key(grid, '0', 3, 1, lambda: self._digit('0'), compact=self.compact)
        self._key(grid, 'Borrar', 3, 2, self._limpiar, size=11, compact=self.compact)
        actions = tk.Frame(panel, bg='#101810')
        actions.pack(fill='x', pady=(14,0))
        tk.Button(actions, text='Cancelar', command=self._cancelar, font=('DejaVu Sans',11),
                  bg='#334337', fg='#ffffff', bd=0, height=2).pack(side='left',fill='x',expand=True,padx=(0,5))
        tk.Button(actions, text='Aceptar', command=self._aceptar, font=('DejaVu Sans',11,'bold'),
                  bg='#5bc12f', fg='#0e1909', bd=0, height=2).pack(side='left',fill='x',expand=True,padx=(5,0))
        self.win.update_idletasks()
        sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        self.win.geometry(f'+{max(0, (sw-self.win.winfo_width())//2)}+{max(0,(sh-self.win.winfo_height())//2)}')
        self.win.grab_set()
        self.win.focus_force()
        self.win.wait_window()

    @staticmethod
    def _key(parent, label, r, c, action, size=18, compact=False):
        tk.Button(parent, text=label, command=action, font=('DejaVu Sans',size,'bold'),
                  bg='#273a29', fg='white', activebackground='#5bc12f',
                  activeforeground='#101810', bd=0, width=5, height=1 if compact else 2,
                  relief='flat').grid(row=r,column=c,padx=5,pady=4)

    def _refresh(self):
        self.entry_var.set('●' * len(self.valor))

    def _digit(self, n):
        if len(self.valor) < 8:
            self.valor += n
            self._refresh()

    def _borrar(self):
        self.valor = self.valor[:-1]
        self._refresh()

    def _limpiar(self):
        self.valor = ''
        self._refresh()

    def _aceptar(self):
        if not 6 <= len(self.valor) <= 8:
            self.feedback.set('Introduce entre 6 y 8 dígitos.')
            return
        if self.validar is not None:
            try:
                result = self.validar(self.valor)
            except (ValueError, PermissionError) as exc:
                self.feedback.set(str(exc))
                self._limpiar()
                return
            if result is not True:
                self.feedback.set(str(result) if result else 'PIN incorrecto.')
                self._limpiar()
                return
        self.resultado = self.valor
        self.win.destroy()

    def _cancelar(self):
        self.resultado = None
        self.win.destroy()
