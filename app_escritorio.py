"""Aplicación gráfica nativa de Raspberry Pi OS Desktop; no necesita navegador."""
from __future__ import annotations
from io import BytesIO
import queue
import re
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from PIL import Image, ImageTk
from contador_ui import ContadorAdaptativo
import cv2
import numpy as np
from vision import annotate, resize_limit

from camera import CameraWorker
from configuracion import ConfigStore
from conteo import LineCounter
from seguimiento_cajas import BoxLineCounter, HybridLineCounter
from hibrido import HybridVision
from cajas import BoxVision, ContourBoxDetector, YoloOnnxBoxDetector, draw_boxes
from envios import DeliveryWorker
from eventos import EventStore
from registro import RegistroMarcas
from vision import BrandRecognizer
from capturas import guardar_foto_cajas, leer_resoluciones_v4l2
from dialogo_foto_logo import DialogoRecorteLogo
from acceso_admin import AccesoAdmin, validar_pin
from teclado_pin import TecladoPIN

GREEN = '#3aa12b'
DARK = '#142d1c'
PALE = '#eaf3e8'


class BananaVisionDesktop:
    def __init__(self, root: tk.Tk, directory):
        self.root = root
        self.root.title('TAYULABS · 2.7v')
        self.root.geometry(f'{self.root.winfo_screenwidth()}x{self.root.winfo_screenheight()}+0+0')
        self.root.configure(background='#ffffff')
        # Ajustable para desarrollo; en Raspberry usar pantalla completa.
        self.root.attributes('-fullscreen', __import__('os').environ.get('BANANAVISION_WINDOWED') != '1')
        self.directory = directory
        self.cfg_store = ConfigStore(directory)
        self.admin_access = AccesoAdmin(directory)
        self.cfg = self.cfg_store.get()
        self.engine = BrandRecognizer()
        self.registry = RegistroMarcas(directory, self.engine)
        self.events = EventStore(directory/'eventos.sqlite3')
        self.notifications = queue.Queue()
        self.network = DeliveryWorker(self.events, self.cfg_store, self.notifications.put)
        self.network.start()
        self.camera = None
        self.counter = None
        self.preview_image = None
        self.last_jpeg = None
        self.last_camera_update = 0
        self.brand_rows = []
        self.status_text = tk.StringVar(value='Preparado · Registra marcas y configura la cámara.')
        self.camera_text = tk.StringVar(value='Cámara detenida')
        self.motor_text = tk.StringVar(value='Motor: ' + self.cfg.get('modo_vision', 'logos'))
        self.today_text = tk.StringVar(value='0 cajas')
        self.pending_text = tk.StringVar(value='0 envíos pendientes')
        self.last_brand_text = tk.StringVar(value='Última marca: —')
        self._style()
        self._build()
        self._refresh_brands()
        self._refresh_history()
        # Una sola webcam; inicia automáticamente al abrir la aplicación.
        self.root.after(850, lambda: self._start_camera(automatic=True))
        self.root.protocol('WM_DELETE_WINDOW', self._close)
        self.root.after(100, self._poll)
        self.root.after(250, self._refresh_camera_modes)

    def _style(self):
        s = ttk.Style(self.root)
        if 'clam' in s.theme_names():
            s.theme_use('clam')
        s.configure('TFrame', background='#ffffff')
        s.configure('TLabel', background='#ffffff', foreground=DARK, font=('DejaVu Sans', 10))
        s.configure('Title.TLabel', font=('DejaVu Sans', 20, 'bold'), foreground=DARK)
        s.configure('Sub.TLabel', font=('DejaVu Sans', 10), foreground='#4b6554')
        s.configure('Value.TLabel', font=('DejaVu Sans', 17, 'bold'), foreground=DARK)
        s.configure('TButton', padding=7, font=('DejaVu Sans', 10))
        s.configure('Green.TButton', background=GREEN, foreground='white')
        s.configure('TNotebook', background='#ffffff')
        s.configure('TNotebook.Tab', padding=(18,10), font=('DejaVu Sans',10,'bold'))
        s.configure('TLabelframe', background='#ffffff', padding=12)
        s.configure('TLabelframe.Label', background='#ffffff', foreground=DARK, font=('DejaVu Sans',10,'bold'))
        s.configure('Treeview', rowheight=27)

    def _logo_png(self, max_w: int, max_h: int):
        """Conserva el logotipo oficial completo con su relación de aspecto."""
        from pathlib import Path
        file = Path(__file__).parent / 'assets' / 'tayulabs_logo.png'
        if not file.is_file():
            return None
        with Image.open(file) as source:
            raw = source.convert('RGBA')
            bbox = raw.getchannel('A').getbbox()
            if bbox:
                raw = raw.crop(bbox)
            raw.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
            # Fondo blanco para que el logotipo negro no desaparezca.
            white = Image.new('RGBA', raw.size, (255, 255, 255, 255))
            white.alpha_composite(raw)
            return ImageTk.PhotoImage(white.convert('RGB'))

    def _build(self):
        """Pantalla pública minimalista y panel administrativo bloqueado con PIN."""
        WHITE = '#ffffff'
        self.kiosk = tk.Frame(self.root, bg=WHITE)
        self.kiosk.pack(fill='both', expand=True)

        header = tk.Frame(self.kiosk, bg=WHITE, padx=20, pady=9)
        header.pack(fill='x')
        self.logo_image = self._logo_png(250, 108)
        if self.logo_image:
            tk.Label(header, image=self.logo_image, bg=WHITE, bd=0).pack(side='left', anchor='center')
        else:
            tk.Label(header, text='TAYULABS', font=('DejaVu Sans', 22, 'bold'),
                     fg='#142d1c', bg=WHITE).pack(side='left')
        tk.Button(header, text='⚙  CONFIGURACIÓN', command=self._open_admin,
                  bg='#f2f8f0', activebackground='#dcefd7', fg='#142d1c',
                  activeforeground='#142d1c', relief='solid', bd=1,
                  highlightthickness=0, font=('DejaVu Sans', 11, 'bold'),
                  padx=15, pady=12).pack(side='right')
        tk.Label(header, text='2.7v', bg=WHITE, fg='#637469',
                 font=('DejaVu Sans', 12, 'bold')).pack(side='right', padx=(0, 22))
        tk.Frame(self.kiosk, bg='#dbe5da', height=1).pack(fill='x')

        content = tk.Frame(self.kiosk, bg=WHITE, padx=12, pady=12)
        content.pack(fill='both', expand=True)
        content.grid_rowconfigure(0, weight=1)
        content.grid_columnconfigure(0, weight=7, minsize=250)
        content.grid_columnconfigure(1, weight=3, minsize=250)

        self.preview_label = tk.Label(content, text='Conectando cámara…',
            bg='#0b130c', fg='#d2e2ce', font=('DejaVu Sans', 15), justify='center')
        self.preview_label.grid(row=0, column=0, sticky='nsew', padx=(0, 12))

        counter_panel = tk.Frame(content, bg='#f7fbf5',
                                 highlightbackground='#dde9da', highlightthickness=1)
        counter_panel.grid(row=0, column=1, sticky='nsew')
        self.counter_widget = ContadorAdaptativo(counter_panel, background='#f7fbf5',
                                                 foreground='#48b925')
        self.counter_widget.pack(fill='both', expand=True, padx=10, pady=(10, 0))
        tk.Label(counter_panel, text='CAJAS', bg='#f7fbf5', fg='#1e3425',
                 font=('DejaVu Sans', 18, 'bold'), pady=20).pack(fill='x', side='bottom')

        self.admin_window = tk.Toplevel(self.root)
        self.admin_window.withdraw()
        self.admin_window.title('TAYULABS · Configuración')
        self.admin_window.transient(self.root)
        self.admin_window.configure(bg=WHITE)
        self.admin_window.geometry('1060x720')
        self.admin_window.protocol('WM_DELETE_WINDOW', self._hide_admin)
        self.admin_window.bind('<Escape>', lambda event: self._hide_admin())
        top = ttk.Frame(self.admin_window, padding=(12, 7))
        top.pack(fill='x')
        self.admin_logo_image = self._logo_png(132, 63)
        if self.admin_logo_image:
            ttk.Label(top, image=self.admin_logo_image).pack(side='left', padx=(0, 18))
        ttk.Label(top, text='CONFIGURACIÓN', style='Value.TLabel').pack(side='left')
        ttk.Button(top, text='Cerrar y bloquear', command=self._hide_admin).pack(side='right', padx=(6,0))
        ttk.Button(top, text='Cambiar PIN', command=self._change_pin).pack(side='right')
        ttk.Button(top, text='Salir de la aplicación', command=self._confirm_exit).pack(side='right', padx=8)
        self.tabs = ttk.Notebook(self.admin_window)
        self.tabs.pack(fill='both', expand=True, padx=8, pady=(0,5))
        self.tab_cam = ttk.Frame(self.tabs, padding=11)
        self.tab_marcas = ttk.Frame(self.tabs, padding=11)
        self.tab_red = ttk.Frame(self.tabs, padding=11)
        self.tab_hist = ttk.Frame(self.tabs, padding=11)
        self.tabs.add(self.tab_cam, text='Cámara y conteo')
        self.tabs.add(self.tab_marcas, text='Logos y referencias')
        self.tabs.add(self.tab_red, text='Cliente / MQTT / HTTP')
        self.tabs.add(self.tab_hist, text='Historial')
        self._camera_tab()
        self._brands_tab()
        self._settings_tab()
        self._history_tab()
        bar = ttk.Frame(self.admin_window, padding=(12,5))
        bar.pack(fill='x')
        ttk.Label(bar, textvariable=self.status_text, style='Sub.TLabel', wraplength=990).pack(side='left')

    def _camera_tab(self):
        controls=ttk.Frame(self.tab_cam)
        controls.pack(fill='x',pady=(0,12))
        ttk.Button(controls,text='▶ Iniciar cámara',style='Green.TButton',command=self._start_camera).pack(side='left')
        ttk.Button(controls,text='■ Detener',command=self._stop_camera).pack(side='left',padx=8)
        ttk.Button(controls,text='Probar fotografía',command=self._test_photo).pack(side='left',padx=8)
        ttk.Button(controls,text='Configurar motor',command=self._go_to_motor).pack(side='right')
        ttk.Label(controls,textvariable=self.motor_text,style='Sub.TLabel').pack(side='right',padx=8)
        info=ttk.Frame(self.tab_cam)
        info.pack(fill='x',pady=(0,8))
        ttk.Label(info,textvariable=self.camera_text,style='Sub.TLabel',wraplength=850).pack(anchor='w',pady=(0,8))
        ttk.Label(info,textvariable=self.pending_text).pack(side='left')
        ttk.Label(info,textvariable=self.last_brand_text).pack(side='right')
        self.admin_preview=tk.Label(self.tab_cam,bg='#0c160d',fg='white',
            text='La cámara también se muestra en la pantalla principal.',
            font=('DejaVu Sans',12))
        self.admin_preview.pack(fill='both',expand=True)
        ttk.Label(self.tab_cam,
            text='Verde = caja ONNX · Naranja = logo de respaldo. Verifica cajas juntas antes de producción.',
            style='Sub.TLabel').pack(anchor='w',pady=(7,0))

    def _brands_tab(self):
        ttk.Label(self.tab_marcas,text='Logos, fotografías y referencias de cajas',style='Value.TLabel').pack(anchor='w')
        ttk.Label(self.tab_marcas,text='Las capturas se toman con la misma webcam. Las fotos de cajas son material para entrenar, no actualizan ONNX.',
                  style='Sub.TLabel',wraplength=900).pack(anchor='w',pady=(3,9))
        form=ttk.LabelFrame(self.tab_marcas,text='Marca seleccionada / registrar nueva')
        form.pack(fill='x')
        self.brand_name=tk.StringVar()
        self.brand_id=tk.StringVar()
        ttk.Label(form,text='Nombre comercial').grid(row=0,column=0,sticky='w',pady=3)
        ttk.Entry(form,textvariable=self.brand_name,width=28).grid(row=0,column=1,sticky='ew',padx=8,pady=3)
        ttk.Label(form,text='Logo ID').grid(row=1,column=0,sticky='w',pady=3)
        ttk.Entry(form,textvariable=self.brand_id,width=28).grid(row=1,column=1,sticky='ew',padx=8,pady=3)
        ttk.Label(form,text='Se envía como logo_id en MQTT/HTTP.',style='Sub.TLabel').grid(row=1,column=2,sticky='w')
        ttk.Button(form,text='Subir fotografías',command=self._add_photos).grid(row=0,column=2,sticky='w',padx=6)
        buttons=ttk.Frame(form)
        buttons.grid(row=2,column=0,columnspan=3,sticky='ew',pady=8)
        ttk.Button(buttons,text='📷 Tomar foto de logo y recortar',command=self._capture_logo).pack(side='left',padx=(0,9))
        ttk.Button(buttons,text='📷 Tomar foto de caja(s)',command=self._capture_boxes).pack(side='left',padx=(0,9))
        self.captures_text=tk.StringVar(value='Fotos de cajas: 0')
        ttk.Label(buttons,textvariable=self.captures_text,style='Sub.TLabel').pack(side='left')
        form.columnconfigure(1,weight=1)
        self._update_capture_count()
        lists=ttk.Frame(self.tab_marcas)
        lists.pack(fill='both',expand=True,pady=(9,0))
        lists.columnconfigure(0,weight=1)
        lists.columnconfigure(1,weight=1)
        lists.rowconfigure(1,weight=1)
        ttk.Label(lists,text='Marcas registradas').grid(row=0,column=0,sticky='w')
        ttk.Label(lists,text='Fotografías de esta marca').grid(row=0,column=1,sticky='w',padx=(12,0))
        self.brand_list=tk.Listbox(lists,font=('DejaVu Sans',11),selectmode='browse',height=6,exportselection=False)
        self.brand_list.grid(row=1,column=0,sticky='nsew',pady=4)
        self.brand_list.bind('<<ListboxSelect>>',self._select_brand)
        self.reference_list=tk.Listbox(lists,font=('DejaVu Sans',10),selectmode='browse',height=6,exportselection=False)
        self.reference_list.grid(row=1,column=1,sticky='nsew',pady=4,padx=(12,0))
        actions=ttk.Frame(self.tab_marcas)
        actions.pack(fill='x',pady=(7,0))
        ttk.Button(actions,text='Eliminar foto seleccionada',command=self._delete_reference).pack(side='left')
        ttk.Button(actions,text='Eliminar marca y todas sus fotos',command=self._delete_brand).pack(side='right')

    def _open_admin(self):
        """Nunca muestra las pestañas hasta validar el PIN local."""
        if not self.admin_access.configurado:
            first=TecladoPIN(self.root,'Crear PIN administrador','Primera configuración: elige de 6 a 8 dígitos.\nNo existe un PIN predeterminado.',validar=self._validate_new_pin)
            if first.resultado is None:
                return
            confirmed=TecladoPIN(self.root,'Confirmar PIN','Vuelve a escribir el mismo PIN para confirmarlo.')
            if confirmed.resultado is None or confirmed.resultado!=first.resultado:
                messagebox.showwarning('PIN no guardado','Los PIN no coincidieron o se canceló. Inténtalo nuevamente.',parent=self.root)
                return
            try:
                self.admin_access.establecer(first.resultado)
            except Exception as exc:
                messagebox.showerror('PIN no guardado',str(exc),parent=self.root)
                return
        else:
            if self.admin_access.segundos_bloqueo():
                messagebox.showwarning('Acceso bloqueado',
                    f'Espera {self.admin_access.segundos_bloqueo()} segundos tras los intentos incorrectos.',parent=self.root)
                return
            def validate(candidate):
                if self.admin_access.verificar(candidate):
                    return True
                seconds=self.admin_access.segundos_bloqueo()
                return (f'Demasiados intentos. Espera {seconds} s.' if seconds else 'PIN incorrecto.')
            attempt=TecladoPIN(self.root,'Acceso administrador','Introduce tu PIN de 6 a 8 dígitos.',validar=validate)
            if attempt.resultado is None:
                return
        self.admin_window.deiconify()
        self.admin_window.geometry(f'{min(1180,self.root.winfo_screenwidth())}x{min(800,self.root.winfo_screenheight())}+0+0')
        self.admin_window.lift(self.root)
        self.admin_window.focus_force()

    @staticmethod
    def _validate_new_pin(pin):
        validar_pin(pin)
        return True

    def _hide_admin(self):
        self.admin_window.withdraw()

    def _confirm_exit(self):
        if messagebox.askyesno('Cerrar aplicación',
            '¿Salir de la aplicación y detener la cámara? Esta acción detiene el conteo de esta ventana.',
            parent=self.admin_window):
            self._close()

    def _change_pin(self):
        current=TecladoPIN(self.admin_window,'Cambiar PIN','Introduce el PIN actual.',
            validar=lambda pin: True if self.admin_access.verificar(pin) else 'PIN actual incorrecto.')
        if current.resultado is None:
            return
        new=TecladoPIN(self.admin_window,'Nuevo PIN','Elige un PIN nuevo de 6 a 8 dígitos.',validar=self._validate_new_pin)
        if new.resultado is None:
            return
        confirm=TecladoPIN(self.admin_window,'Confirmar nuevo PIN','Repite el PIN nuevo.')
        if confirm.resultado is None or confirm.resultado != new.resultado:
            messagebox.showwarning('Sin cambios','Los nuevos PIN no coincidieron.',parent=self.admin_window)
            return
        self.admin_access.establecer(new.resultado,reemplazar=True)
        messagebox.showinfo('PIN actualizado','Nuevo PIN guardado.',parent=self.admin_window)

    def _settings_tab(self):
        outer = tk.Canvas(self.tab_red, bg='#ffffff', highlightthickness=0)
        self.settings_canvas = outer
        scroll = ttk.Scrollbar(self.tab_red, orient='vertical',command=outer.yview)
        outer.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y')
        outer.pack(side='left',fill='both',expand=True)
        wrap = ttk.Frame(outer, padding=(4,4,16,8))
        win = outer.create_window((0,0),window=wrap,anchor='nw')
        wrap.bind('<Configure>',lambda ev: outer.configure(scrollregion=outer.bbox('all')))
        outer.bind('<Configure>',lambda ev: outer.itemconfigure(win,width=ev.width))
        self.variables = {}
        self.colores_boxes = {}
        c = self.cfg
        def group(title):
            frame = ttk.LabelFrame(wrap,text=title)
            frame.pack(fill='x',pady=(0,12))
            frame.columnconfigure(1,weight=1)
            return frame
        def field(parent, name, label, row, width=50, secret=False):
            var = tk.StringVar(value=str(c.get(name,'')))
            self.variables[name] = var
            ttk.Label(parent,text=label).grid(row=row,column=0,sticky='w',pady=4,padx=(0,12))
            ent = ttk.Entry(parent,textvariable=var,width=width,show='*' if secret else '')
            ent.grid(row=row,column=1,sticky='ew',pady=4)
            return ent
        def choice(parent, name, label, row, values):
            var = tk.StringVar(value=str(c[name]))
            self.variables[name] = var
            ttk.Label(parent,text=label).grid(row=row,column=0,sticky='w',pady=4,padx=(0,12))
            ttk.Combobox(parent,textvariable=var,values=values,state='readonly',width=24).grid(row=row,column=1,sticky='w',pady=4)
        # El motor tiene su propio contenedor; antes compartía grid(row=0)
        # con Índice USB, de modo que ambos controles se tapaban.
        g = group('Motor de detección · cajas y logos')
        choice(g,'modo_vision','Motor de detección',0,('logos','cajas_experimental','cajas_onnx','hibrido'))
        field(g,'modelo_cajas','Modelo ONNX de cajas (propio o logístico de prueba)',1)
        ttk.Button(g,text='Buscar modelo',command=self._select_model).grid(row=1,column=2,padx=6)
        ttk.Button(g,text='Descargar detector de cajas de PRUEBA',command=self._download_demo_model).grid(row=2,column=2,padx=6,pady=5)
        field(g,'confianza_cajas','Confianza de caja (0.2-0.95)',2)
        self.variables['contar_sin_logo'] = tk.BooleanVar(value=bool(c['contar_sin_logo']))
        ttk.Checkbutton(g,text='Contar cajas sin marca como sin_identificar',variable=self.variables['contar_sin_logo']).grid(row=3,column=1,sticky='w')
        ttk.Label(g,text='HÍBRIDO: ONNX localiza cajas; ORB busca marcas en toda la banda y puede rescatar logos sin ONNX. Validar SIN ENVÍOS antes de producción.',style='Sub.TLabel',wraplength=860).grid(row=4,column=0,columnspan=3,sticky='w',pady=5)
        choice(g,'hibrido_logo_cada','Buscar logos cada N análisis',5,('1','2','3','4'))
        self.variables['hibrido_rescate_logo'] = tk.BooleanVar(value=bool(c.get('hibrido_rescate_logo',True)))
        ttk.Checkbutton(g,text='En híbrido permitir conteo mediante logo si ONNX no encuentra caja (experimental)',
                        variable=self.variables['hibrido_rescate_logo']).grid(row=6,column=1,columnspan=2,sticky='w',pady=4)
        ttk.Label(g,text='N=1 reconoce logos más seguido pero reduce FPS.  N=2 recomendado para iniciar.\n'
                  'Un logo de respaldo no confirma los límites físicos de cajas pegadas.',
                  style='Sub.TLabel',wraplength=860).grid(row=7,column=0,columnspan=3,sticky='w',pady=5)
        g = group('Colores permitidos para cajas · apoyo visual OPCIONAL')
        ttk.Label(g,text='Marcar los colores de las cajas en esta banda:',style='Sub.TLabel').grid(row=0,column=0,sticky='w',pady=5)
        colors_row = ttk.Frame(g)
        colors_row.grid(row=0,column=1,sticky='w',pady=5)
        for key, label in (('cafe','Café / cartón'),('blanco','Blanco'),('amarillo','Amarillo')):
            var=tk.BooleanVar(value=key in c.get('colores_cajas', ['cafe','blanco','amarillo']))
            self.colores_boxes[key]=var
            ttk.Checkbutton(colors_row,text=label,variable=var).pack(side='left',padx=(0,16))
        self.variables['filtrar_por_color']=tk.BooleanVar(value=bool(c.get('filtrar_por_color',False)))
        ttk.Checkbutton(g,text='Validar / filtrar candidatos por estos colores (experimental)',
                        variable=self.variables['filtrar_por_color']).grid(row=1,column=1,sticky='w',pady=5)
        ttk.Label(g,text=('DESACTIVADO por defecto: no descarta cajas por iluminación o sombras. '
                          'Activar solo tras probar fotos y vídeo real; el color NO recupera cajas '
                          'que el detector ONNX no proponga.'),style='Sub.TLabel',wraplength=820).grid(row=2,column=0,columnspan=3,sticky='w',pady=6)
        g = group('Identificación del cliente y forma de envío')
        field(g,'cliente_id','Identificador del cliente',0)
        choice(g,'modo_envio','Canal',1,('local','mqtt','http','ambos'))
        ttk.Label(g,text='El ID se utiliza en topic o cabecera: el JSON tiene solo fecha, logo_id y cantidad_cajas.',style='Sub.TLabel').grid(row=2,column=0,columnspan=2,sticky='w',pady=5)
        g = group('Cámara y conteo')
        self.camera_settings_group = g
        field(g,'camara_indice','Índice USB (0, 1, 2...)',0)
        # Mantener ancho y alto por separado en config.json para compatibilidad
        # con servicio.py y versiones anteriores, pero mostrar UN desplegable.
        self.variables['camara_ancho'] = tk.StringVar(value=str(c['camara_ancho']))
        self.variables['camara_alto'] = tk.StringVar(value=str(c['camara_alto']))
        self.resolution_var = tk.StringVar(value=f"{c['camara_ancho']} × {c['camara_alto']}")
        ttk.Label(g,text='Resolución webcam USB').grid(row=1,column=0,sticky='w',pady=4,padx=(0,12))
        self.resolution_combo = ttk.Combobox(g,textvariable=self.resolution_var,
            values=(self.resolution_var.get(),),state='readonly',width=23)
        self.resolution_combo.grid(row=1,column=1,sticky='w',pady=4)
        self.resolution_combo.bind('<<ComboboxSelected>>',self._resolution_selected)
        ttk.Button(g,text='Buscar resoluciones de webcam',command=self._refresh_camera_modes).grid(row=1,column=2,padx=6)
        self.camera_mode_text=tk.StringVar(value='Consultando modos de /dev/video...')
        ttk.Label(g,textvariable=self.camera_mode_text,style='Sub.TLabel',wraplength=820).grid(row=2,column=0,columnspan=3,sticky='w',pady=3)
        choice(g,'camara_fps','FPS solicitados a la cámara',3,('15','20','30'))
        choice(g,'analisis_ancho','Ancho de procesamiento',4,('640','800','960','1280'))
        choice(g,'intervalo_analisis','Intervalo análisis (s)',5,('0.05','0.08','0.12','0.23'))
        ttk.Label(g,text='FPS reales y ms de IA aparecen en Cámara y conteo. Reducir tamaño NO cambia entrada fija del ONNX.',style='Sub.TLabel',wraplength=860).grid(row=6,column=0,columnspan=3,sticky='w',pady=5)
        choice(g,'linea_orientacion','Línea',7,('vertical','horizontal'))
        choice(g,'linea_direccion','Sentido de cruce',8,('positivo','negativo'))
        field(g,'linea_posicion','Posición (0.15 a 0.85)',9)
        field(g,'min_confirmaciones','Detecciones mínimas',10)
        self.variables['roi_habilitada'] = tk.BooleanVar(value=bool(c['roi_habilitada']))
        ttk.Checkbutton(g,text='Limitar reconocimiento a zona ROI',variable=self.variables['roi_habilitada']).grid(row=11,column=1,sticky='w',pady=5)
        for ix,(key,label) in enumerate((('roi_x','ROI X (0–1)'),('roi_y','ROI Y (0–1)'),
                                          ('roi_w','ROI Ancho (0–1)'),('roi_h','ROI Alto (0–1)'))):
            field(g,key,label,12+ix)
        ttk.Label(g,text='Positivo: izquierda→derecha o arriba→abajo. ROI: x,y desde esquina superior izquierda.',style='Sub.TLabel').grid(row=16,column=0,columnspan=2,sticky='w',pady=5)
        g = group('MQTT v5 / QoS 1')
        field(g,'mqtt_host','Broker / hostname',0)
        field(g,'mqtt_puerto','Puerto',1)
        field(g,'mqtt_topic','Topic de publicación',2)
        field(g,'mqtt_usuario','Usuario MQTT',3)
        field(g,'mqtt_password','Contraseña MQTT',4,secret=True)
        self.variables['mqtt_tls'] = tk.BooleanVar(value=bool(c['mqtt_tls']))
        ttk.Checkbutton(g,text='MQTT por TLS (recomendado)',variable=self.variables['mqtt_tls']).grid(row=5,column=1,sticky='w',pady=6)
        field(g,'mqtt_ca','Certificado CA (opcional)',6)
        ttk.Button(g,text='Seleccionar CA',command=self._select_ca).grid(row=6,column=2,padx=8)
        g = group('HTTP POST / JSON')
        field(g,'http_url','Endpoint (https://...)',0)
        field(g,'http_token','Bearer token',1,secret=True)
        field(g,'http_timeout','Timeout (segundos)',2)
        ttk.Label(g,text='HTTP incluye Idempotency-Key y X-Cliente-ID en cabeceras; se valida TLS por defecto.',style='Sub.TLabel').grid(row=3,column=0,columnspan=2,sticky='w',pady=6)
        bar = ttk.Frame(wrap)
        bar.pack(fill='x',pady=6)
        ttk.Button(bar,text='Guardar configuración',style='Green.TButton',command=self._save_settings).pack(side='left')
        ttk.Button(bar,text='Probar MQTT (0 cajas)',command=lambda:self._test_channel('mqtt')).pack(side='left',padx=8)
        ttk.Button(bar,text='Probar HTTP (0 cajas)',command=lambda:self._test_channel('http')).pack(side='left')

    def _history_tab(self):
        ttk.Label(self.tab_hist,text='Conteos locales y estado de entrega',style='Value.TLabel').pack(anchor='w',pady=(0,12))
        cols = ('fecha','logo','cantidad','mqtt','http')
        self.history = ttk.Treeview(self.tab_hist,columns=cols,show='headings')
        names = ('Fecha / hora local','Logo ID','Cajas','MQTT','HTTP')
        widths = (220,250,90,120,120)
        for col,label,width in zip(cols,names,widths):
            self.history.heading(col,text=label)
            self.history.column(col,width=width,anchor='w')
        self.history.pack(fill='both', expand=True)
        ttk.Button(self.tab_hist,text='Actualizar historial',command=self._refresh_history).pack(anchor='e',pady=9)
        ttk.Label(self.tab_hist,text='Pendiente: guardado en SQLite y se reenviará al recuperar la conexión. No se almacenan fotogramas.',style='Sub.TLabel').pack(anchor='w')

    def _test_photo(self):
        file = filedialog.askopenfilename(title='Escoge una foto de una caja para probar',
                 filetypes=[('Imágenes','*.jpg *.jpeg *.png *.webp')])
        if not file:
            return
        try:
            raw = np.fromfile(file,dtype=np.uint8)
            frame = cv2.imdecode(raw,cv2.IMREAD_COLOR)
            if frame is None:
                raise ValueError('No se pudo leer la foto.')
            frame = resize_limit(frame,1100)
            cfg = self.cfg_store.get()
            if cfg['modo_vision'] != 'logos':
                detector = self._make_box_detector(cfg)
                # Analizar caja a resolución de IA, pero logo en imagen original.
                low = resize_limit(frame,cfg['analisis_ancho'])
                processor = (HybridVision(self.engine, detector,logo_every=1,
                        rescue_enabled=cfg.get('hibrido_rescate_logo',True),
                        line_orientation=cfg['linea_orientacion'],line_position=cfg['linea_posicion'],
                        colores_cajas=cfg['colores_cajas'],filtrar_por_color=cfg['filtrar_por_color'])
                        if cfg['modo_vision']=='hibrido' else
                        BoxVision(self.engine, detector, line_orientation=cfg['linea_orientacion'],line_position=cfg['linea_posicion'],
                        colores_cajas=cfg['colores_cajas'],filtrar_por_color=cfg['filtrar_por_color']))
                matches = processor.detect(low, detail_frame=frame)
                frame = low
                annotated = draw_boxes(frame,matches)
            else:
                matches = self.engine.detect(frame)
                annotated = annotate(frame,matches)
            result = cv2.cvtColor(annotated,cv2.COLOR_BGR2RGB)
            img = Image.fromarray(result)
            img.thumbnail((990,620))
            dialog = tk.Toplevel(self.root)
            dialog.title('Prueba de reconocimiento · no cuenta ni envía datos')
            dialog.geometry('1020x720')
            names = (f"{len(matches)} caja(s) candidatas: " + ', '.join(dict.fromkeys(m.get('brand_id','sin_identificar') for m in matches))
                     if cfg['modo_vision'] != 'logos' else
                     ', '.join(dict.fromkeys(m['brand'] for m in matches))) if matches else 'Sin detecciones confiables'
            if cfg['modo_vision'] != 'logos' and not matches and hasattr(self.engine,'classify_box'):
                direct = self.engine.classify_box(frame)
                if direct:
                    names += ' | Logo visible: '+direct['brand_id']+'; ONNX NO detectó la caja.'
            ttk.Label(dialog,text='Resultado: '+names,style='Value.TLabel',wraplength=980).pack(pady=12)
            photo = ImageTk.PhotoImage(img)
            view = tk.Label(dialog,image=photo,bg='#16291c')
            view.image = photo
            view.pack(fill='both',expand=True,padx=12,pady=12)
        except Exception as exc:
            messagebox.showerror('Error al analizar foto',str(exc))

    def _refresh_brands(self):
        self.brand_rows = self.registry.list()
        self.brand_list.delete(0,'end')
        for b in self.brand_rows:
            self.brand_list.insert('end',f"{b['nombre']}    ·    ID: {b['logo_id']}    ·    {len(b['fotos'])} referencias")
        self.status_text.set(f'{len(self.brand_rows)} marcas registradas · {self.engine.count()} fotos útiles')
        self.reference_list.delete(0,'end')

    def _select_brand(self, _event=None):
        selected = self.brand_list.curselection()
        if selected:
            b = self.brand_rows[selected[0]]
            self.brand_name.set(b['nombre'])
            self.brand_id.set(b['logo_id'])
            self.reference_list.delete(0,'end')
            for ix, photo in enumerate(b['fotos'], 1):
                self.reference_list.insert('end', f'{ix:02d} · {photo.get("archivo_original", "foto")[:38]}')

    def _add_photos(self):
        nombre, code = self.brand_name.get().strip(), self.brand_id.get().strip().lower()
        if not nombre or not code:
            messagebox.showwarning('Datos incompletos','Escribe el nombre comercial y el ID del logo.')
            return
        files = filedialog.askopenfilenames(title='Elegir fotos del logo o caja',filetypes=[('Imágenes','*.jpg *.jpeg *.png *.webp')])
        if not files:
            return
        good, failures = 0, []
        for path in files:
            try:
                self.registry.add_photo(nombre,code,path)
                good += 1
            except Exception as exc:
                failures.append(f'{path}: {exc}')
        self._refresh_brands()
        summary = f'{good} fotografías registradas.'
        if failures:
            summary += '\n\nNo registradas:\n'+'\n'.join(failures[:5])
        messagebox.showinfo('Registro de logos',summary)

    def _delete_brand(self):
        selected = self.brand_list.curselection()
        if not selected:
            return
        code = self.brand_rows[selected[0]]['logo_id']
        if messagebox.askyesno('Eliminar marca',f'¿Borrar todas las fotos de {code}? Los eventos históricos se conservarán.'):
            self.registry.delete_brand(code)
            self._refresh_brands()

    def _delete_reference(self):
        selected=self.brand_list.curselection()
        ref_index=self.reference_list.curselection()
        if not selected or not ref_index:
            messagebox.showwarning('Seleccionar fotografía',
                'Selecciona una marca y una fotografía de su lista.',parent=self.admin_window)
            return
        brand=self.brand_rows[selected[0]]
        photo=brand['fotos'][ref_index[0]]
        if not messagebox.askyesno('Eliminar referencia',
            f'¿Borrar solo la foto #{ref_index[0]+1} de «{brand["nombre"]}»?\nLa marca y sus otras fotos se conservarán.',
            parent=self.admin_window):
            return
        try:
            self.registry.delete_photo(brand['logo_id'],photo['id'])
            self._refresh_brands()
            for ix,b in enumerate(self.brand_rows):
                if b['logo_id']==brand['logo_id']:
                    self.brand_list.selection_set(ix)
                    self._select_brand()
                    break
        except Exception as exc:
            messagebox.showerror('Eliminar referencia',str(exc),parent=self.admin_window)

    def _update_capture_count(self):
        target = self.directory / 'dataset_entrada'
        total = len(list(target.glob('cajas_*.jpg'))) if target.is_dir() else 0
        if hasattr(self, 'captures_text'):
            self.captures_text.set(f'Fotos de cajas: {total} · Guardadas localmente para etiquetar y entrenar')

    def _frame_from_camera(self):
        if self.camera is None or not self.camera.status()['camera_ok']:
            messagebox.showwarning('Cámara no iniciada',
                'Primero entra en Cámara y conteo y pulsa ▶ Iniciar cámara.\n'
                'La fotografía se toma de esa MISMA webcam; no se abre otra.')
            return None
        frame = self.camera.get_raw()
        if frame is None:
            messagebox.showwarning('Sin imagen','La cámara aún no entregó un fotograma.')
        return frame

    def _capture_boxes(self):
        frame = self._frame_from_camera()
        if frame is None:
            return
        try:
            target = guardar_foto_cajas(self.directory, frame)
            self._update_capture_count()
            self.status_text.set('Fotografía de caja(s) guardada: '+str(target))
        except Exception as exc:
            messagebox.showerror('Error al tomar foto de cajas',str(exc))

    def _capture_logo(self):
        nombre = self.brand_name.get().strip()
        logo_id = self.brand_id.get().strip().lower()
        if not nombre or not logo_id:
            self.tabs.select(self.tab_marcas)
            messagebox.showwarning('Indica la marca',
                'Escribe Nombre comercial e ID del logo, o selecciona una marca registrada.\n'
                'Luego pulsa «Tomar foto desde cámara y recortar logo».')
            return
        frame = self._frame_from_camera()
        if frame is None:
            return
        try:
            dialog = DialogoRecorteLogo(self.root, frame)
            if dialog.resultado is None:
                return
            self.registry.add_frame(nombre, logo_id, dialog.resultado,
                                    fuente='webcam_recorte.jpg')
            self._refresh_brands()
            self.status_text.set('Nueva foto de logo guardada en referencias: '+logo_id)
            messagebox.showinfo('Referencia registrada',
                f'Se agregó la fotografía a «{logo_id}». Ya forma parte de las referencias, '
                'sin reentrenar ONNX.\nSi el logo no tiene suficiente textura, prueba otro ángulo.')
        except Exception as exc:
            messagebox.showerror('No se pudo registrar el logo',str(exc))

    def _resolution_selected(self, _event=None):
        match = re.fullmatch(r'\s*(\d+)\s*[x×]\s*(\d+)\s*',self.resolution_var.get())
        if match:
            self.variables['camara_ancho'].set(match.group(1))
            self.variables['camara_alto'].set(match.group(2))

    def _refresh_camera_modes(self):
        try:
            indice=int(self.variables['camara_indice'].get())
        except (ValueError,AttributeError):
            self.camera_mode_text.set('Escribe un índice de cámara válido (por ejemplo 0).')
            return
        self.camera_mode_text.set(f'Consultando resoluciones de /dev/video{indice}...')
        def run():
            modes, status = leer_resoluciones_v4l2(indice)
            def finish():
                # La webcam puede cambiar de índice durante la consulta.
                try:
                    if int(self.variables['camara_indice'].get()) != indice:
                        self.camera_mode_text.set('Cambió el índice USB; pulsa Buscar resoluciones de webcam.')
                        return
                except ValueError:
                    return
                current=self.resolution_var.get()
                if modes:
                    values=[f'{w} × {h}' for w,h in modes]
                    if current not in values:
                        values.insert(0,current)
                        self.camera_mode_text.set(status+' · Resolución actual no reportada; selecciona otra.')
                    else:
                        self.camera_mode_text.set(status+' · Reinicia la cámara tras guardar.')
                else:
                    # Si v4l2-ctl no responde, no inventar compatibilidad.
                    values=[current]
                    self.camera_mode_text.set(status+' · Solo se muestra la resolución guardada; instala v4l-utils.')
                self.resolution_combo.configure(values=values)
            try:
                self.root.after(0,finish)
            except RuntimeError:
                pass
        threading.Thread(target=run,daemon=True,name='modos-camara-usb').start()

    def _select_model(self):
        file = filedialog.askopenfilename(title='Seleccionar modelo ONNX de cajas',
                                          filetypes=[('Modelo ONNX','*.onnx')])
        if file:
            self.variables['modelo_cajas'].set(file)

    def _download_demo_model(self):
        if not messagebox.askyesno('Modelo logístico experimental',
            'Descargarás un modelo ONNX público de logística (12.3 MB). '
            'Reconoce cajas de cartón pero NO está entrenado específicamente en la banda de banano.\n\n'
            'Utiliza Canal = local para validar, sin MQTT/HTTP. ¿Descargar?'):
            return
        self.status_text.set('Descargando modelo logístico de prueba...')
        def run():
            try:
                from modelo_logistica import descargar_modelo
                model_path = descargar_modelo(self.directory / 'modelos')
                def ok():
                    self.variables['modelo_cajas'].set(str(model_path))
                    self.variables['modo_vision'].set('cajas_onnx')
                    self.variables['modo_envio'].set('local')
                    self.status_text.set('Modelo de prueba descargado y verificado. Guardar configuración y reiniciar cámara.')
                    messagebox.showinfo('Modelo listo para PROBAR',
                        'Descargado y verificado: '+str(model_path)+'\n\n'
                        'Se seleccionó cajas_onnx y Canal=local PARA NO ENVIAR conteos de prueba.\n'
                        'Pulsa GUARDAR CONFIGURACIÓN y reinicia cámara. '
                        'Valida detección con vídeo antes de activar MQTT/HTTP.')
                self.root.after(0,ok)
            except Exception as exc:
                error = str(exc)
                def fail():
                    self.status_text.set('No se pudo descargar el modelo público')
                    messagebox.showerror('Error de descarga', error)
                self.root.after(0,fail)
        threading.Thread(target=run,daemon=True,name='descargar-modelo-cajas').start()

    def _select_ca(self):
        file = filedialog.askopenfilename(title='Certificado de CA',filetypes=[('Certificados','*.pem *.crt *.cer'),('Todos','*')])
        if file:
            self.variables['mqtt_ca'].set(file)

    def _go_to_motor(self):
        self.tabs.select(self.tab_red)
        self.settings_canvas.yview_moveto(0.0)

    def _go_to_camera_settings(self):
        self.tabs.select(self.tab_red)
        self.root.update_idletasks()
        bbox = self.settings_canvas.bbox('all')
        height = (bbox[3] - bbox[1]) if bbox else 1
        target = self.camera_settings_group.winfo_y()
        self.settings_canvas.yview_moveto(min(1.0,max(0.0,target/max(1,height))))


    def _save_settings(self):
        self._resolution_selected()
        new = self.cfg_store.get()
        for key, var in self.variables.items():
            new[key] = var.get()
        new['colores_cajas'] = [key for key, var in self.colores_boxes.items() if var.get()]
        if (new.get('modo_vision')=='hibrido' and bool(new.get('hibrido_rescate_logo'))
                and new.get('modo_envio')!='local'):
            if not messagebox.askyesno('Conteos híbridos sin validar',
                'El rescate por logo sin ONNX es experimental y puede contar mal cajas pegadas.\n\n'
                'El canal de envío seleccionado publicará eventos REALES en MQTT/HTTP.\n\n'
                'Recomendamos Canal=local hasta validar contra un vídeo de producción. '
                '¿Guardar y permitir envíos reales de todas formas?'):
                return False
        try:
            self.cfg_store.save(new)
        except Exception as exc:
            messagebox.showerror('Configuración inválida',str(exc))
            return False
        self.cfg = self.cfg_store.get()
        self.motor_text.set('Motor: ' + self.cfg.get('modo_vision', 'logos'))
        self.network.notify()
        self.status_text.set('Configuración guardada. Reinicia la cámara si modificaste sus parámetros.')
        return True

    def _test_channel(self, channel):
        if not self._save_settings():
            return
        cfg = self.cfg_store.get()
        if channel == 'http' and not cfg.get('http_url'):
            messagebox.showwarning('HTTP','Configura la URL del endpoint primero.')
            return
        if channel == 'mqtt' and not cfg.get('mqtt_host'):
            messagebox.showwarning('MQTT','Configura el broker primero.')
            return
        logos = self.registry.list()
        if not logos:
            messagebox.showwarning('Registrar marca','Registra al menos un logo antes de enviar un evento de prueba.')
            return
        logo_id = logos[0]['logo_id']
        if not messagebox.askyesno('Probar integración',f'Se enviará un evento REAL de prueba con cantidad_cajas=0 y logo_id={logo_id}. ¿Continuar?'):
            return
        def task():
            try:
                self.network.test(channel, logo_id)
                self.notifications.put(f'Prueba {channel.upper()} correcta: 0 cajas')
            except Exception as exc:
                self.notifications.put(f'Prueba {channel.upper()} fallida: {str(exc)[:150]}')
        threading.Thread(target=task,daemon=True,name='prueba-conexion').start()

    @staticmethod
    def _make_box_detector(cfg):
        if cfg['modo_vision'] in ('cajas_onnx','hibrido'):
            return YoloOnnxBoxDetector(cfg['modelo_cajas'], confidence=cfg['confianza_cajas'])
        if cfg['modo_vision'] == 'cajas_experimental':
            return ContourBoxDetector()
        return None

    def _on_detections(self, matches, width, height):
        if self.counter is None:
            return
        counted = self.counter.update(matches,width,height)
        for code in counted:
            config = self.cfg_store.get()
            if config['modo_vision'] == 'cajas_experimental':
                self.notifications.put('DIAGNÓSTICO · cruce simulado: '+code+' (NO enviado)')
                continue
            event = self.events.insert(code,config['modo_envio'])
            self.network.notify()
            self.notifications.put('Caja contada: '+code+' · '+event['fecha'])
        if hasattr(self.counter,'snapshots'):
            return self.counter.snapshots()
        return []

    def _start_camera(self, automatic=False):
        if self.camera is not None:
            self._stop_camera()
        cfg = self.cfg_store.get()
        # La webcam debe poder abrirse aun si todavía no hay logos registrados.
        try:
            detector = self._make_box_detector(cfg)
        except Exception as exc:
            self.status_text.set(f'Modelo de cajas: {exc}')
            self.preview_label.configure(image='',text='Modelo no disponible. Abre CONFIGURACIÓN.',fg='#efc59a')
            if not automatic:
                messagebox.showerror('Modelo de cajas',str(exc),parent=self.admin_window)
            return
        vision_cls = HybridVision if cfg['modo_vision']=='hibrido' else BoxVision
        vision_args = {'logo_every':cfg['hibrido_logo_cada'], 'rescue_enabled':cfg['hibrido_rescate_logo']} if cfg['modo_vision']=='hibrido' else {}
        box_vision = vision_cls(self.engine,detector,line_orientation=cfg['linea_orientacion'],line_position=cfg['linea_posicion'],
            colores_cajas=cfg['colores_cajas'],filtrar_por_color=cfg['filtrar_por_color'],**vision_args) if detector else None
        counter_type = HybridLineCounter if cfg['modo_vision']=='hibrido' else (BoxLineCounter if box_vision else LineCounter)
        self.counter = counter_type(cfg['linea_orientacion'],cfg['linea_posicion'],
                                   cfg['linea_direccion'],cfg['min_confirmaciones'])
        if box_vision:
            self.counter.count_unknown = cfg['contar_sin_logo']
        self.camera = CameraWorker(self.engine,index=cfg['camara_indice'],
            width=cfg['camara_ancho'],height=cfg['camara_alto'],
            process_width=cfg['analisis_ancho'],period=cfg['intervalo_analisis'],
            on_detections=self._on_detections,box_vision=box_vision,line_orientation=cfg['linea_orientacion'],
            line_position=cfg['linea_posicion'],camera_fps=cfg['camara_fps'])
        if cfg['roi_habilitada']:
            self.camera.set_roi([cfg['roi_x'],cfg['roi_y'],cfg['roi_w'],cfg['roi_h']])
        self.camera.start()
        self.camera_text.set('Conectando webcam USB…')
        mode = cfg['modo_vision']
        self.status_text.set(('ATENCIÓN: contornos experimentales; pueden fusionar cajas pegadas.'
                if mode=='cajas_experimental' else 'Cámara iniciada · motor: '+mode))

    def _stop_camera(self):
        if self.camera:
            self.camera.stop()
            self.camera = None
        self.counter = None
        self.last_jpeg = None
        self.camera_text.set('Cámara detenida')
        self.preview_label.configure(image='',text='Cámara detenida',bg='#1a2520',fg='white')

    def _refresh_history(self):
        for item in self.history.get_children():
            self.history.delete(item)
        for e in self.events.history():
            def flag(need, sent):
                return 'No aplica' if not need else ('Enviado' if sent else 'Pendiente')
            self.history.insert('', 'end', values=(e['fecha'],e['logo_id'],e['cantidad_cajas'],
                flag(e['mqtt_requerido'],e['mqtt_enviado']),flag(e['http_requerido'],e['http_enviado'])))

    def _poll(self):
        try:
            while True:
                msg = self.notifications.get_nowait()
                self.status_text.set(msg)
                if msg.startswith('Caja contada: '):
                    self.last_brand_text.set('Última marca: '+msg.split(' · ')[0].split(': ')[1])
                    self._refresh_history()
        except queue.Empty:
            pass
        summary = self.events.summary()
        self.today_text.set(f"{summary['hoy']} cajas")
        self.counter_widget.set_count(summary['hoy'])
        total_pending = summary['pendientes_mqtt']+summary['pendientes_http']
        self.pending_text.set(f'{total_pending} entregas pendientes')
        if self.camera:
            data = self.camera.get_jpeg()
            if data is not None and data is not self.last_jpeg:
                self.last_jpeg = data
                try:
                    image = Image.open(BytesIO(data)).convert('RGB')
                    target_w = max(480, self.preview_label.winfo_width())
                    target_h = max(280, self.preview_label.winfo_height())
                    image.thumbnail((target_w,target_h))
                    self.preview_image = ImageTk.PhotoImage(image)
                    self.preview_label.configure(image=self.preview_image,text='')
                    if self.admin_window.winfo_viewable():
                        self.admin_preview.configure(image=self.preview_image,text='')
                except Exception:
                    pass
            info = self.camera.status()
            self.camera_text.set((f"Cam {info['capture_width']}×{info['capture_height']} · {info['capture_fps']:.1f} FPS | IA {info['analysis_fps']:.1f} FPS | {info['detect_ms']:.0f} ms | ONNX {sum(m.get('source')!='logo_respaldo' for m in info['matches'])} | Logos apoyo {sum(m.get('source')=='logo_respaldo' for m in info['matches'])}"
                                  if info['camera_ok'] else info['message']))
        self.root.after(130,self._poll)

    def _close(self):
        if self.camera:
            self.camera.stop()
        self.network.stop()
        self.events.close()
        self.admin_window.destroy()
        self.root.destroy()
