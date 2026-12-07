"""Configuración por instalación/cliente; las claves NUNCA forman parte del payload."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import threading
from uuid import uuid4

DEFAULTS = {
    'cliente_id': 'cliente_001',
    'dispositivo_id': '',
    'camara_indice': 0,
    'camara_ancho': 1280,
    'camara_alto': 720,
    'camara_fps': 30,
    'analisis_ancho': 640,
    'intervalo_analisis': 0.08,
    'linea_orientacion': 'vertical',
    'linea_posicion': 0.62,
    'linea_direccion': 'positivo',
    'min_confirmaciones': 2,
    'modo_vision': 'logos',  # logos / cajas_experimental / cajas_onnx / hibrido
    'modelo_cajas': '',
    'confianza_cajas': 0.48,
    'hibrido_logo_cada': 2,
    'hibrido_rescate_logo': True,
    'contar_sin_logo': True,
    'colores_cajas': ['cafe', 'blanco', 'amarillo'],
    'filtrar_por_color': False,  # Apagado por defecto: evita descartar cajas reales.
    'roi_habilitada': False,
    'roi_x': 0.0, 'roi_y': 0.0, 'roi_w': 1.0, 'roi_h': 1.0,
    'modo_envio': 'local',
    'mqtt_host': '',
    'mqtt_puerto': 8883,
    'mqtt_usuario': '',
    'mqtt_password': '',
    'mqtt_tls': True,
    'mqtt_ca': '',
    'mqtt_topic': 'clientes/{cliente_id}/banano/conteos',
    'http_url': '',
    'http_token': '',
    'http_timeout': 7,
}


def data_directory() -> Path:
    override = os.environ.get('BANANAVISION_DATA')
    return Path(override).expanduser() if override else Path.home() / '.local' / 'share' / 'bananavision_pi5'


def validate_config(config: dict) -> dict:
    cfg = {**DEFAULTS, **config}
    if not re.fullmatch(r'[a-zA-Z0-9_-]{2,60}', str(cfg['cliente_id'])):
        raise ValueError('El ID de cliente debe tener 2–60 caracteres: letras, números, - o _.')
    if cfg['modo_envio'] not in ('local', 'mqtt', 'http', 'ambos'):
        raise ValueError('Modo de envío inválido.')
    if cfg['modo_vision'] not in ('logos', 'cajas_experimental', 'cajas_onnx', 'hibrido'):
        raise ValueError('Motor: logos, cajas_experimental, cajas_onnx o hibrido.')
    if not .20 <= float(cfg['confianza_cajas']) <= .95:
        raise ValueError('Confianza de cajas entre .20 y .95.')
    cfg['confianza_cajas'] = float(cfg['confianza_cajas'])
    if not 1 <= int(cfg['hibrido_logo_cada']) <= 4:
        raise ValueError('Analizar logos cada 1-4 fotogramas.')
    cfg['hibrido_logo_cada'] = int(cfg['hibrido_logo_cada'])
    cfg['hibrido_rescate_logo'] = cfg['hibrido_rescate_logo'] is True or str(cfg['hibrido_rescate_logo']).lower()=='true'
    cfg['contar_sin_logo'] = bool(cfg['contar_sin_logo'])
    colors = cfg['colores_cajas']
    if isinstance(colors, str):
        colors = [item.strip() for item in colors.split(',') if item.strip()]
    if not isinstance(colors, (list, tuple)) or any(not isinstance(c, str) for c in colors):
        raise ValueError('Selecciona colores válidos para las cajas.')
    colors = list(dict.fromkeys(colors))
    if any(c not in ('cafe', 'blanco', 'amarillo') for c in colors):
        raise ValueError('Colores permitidos: cafe, blanco, amarillo.')
    cfg['colores_cajas'] = colors
    cfg['filtrar_por_color'] = cfg['filtrar_por_color'] is True or str(cfg['filtrar_por_color']).lower() == 'true'
    if cfg['filtrar_por_color'] and not colors:
        raise ValueError('Para filtrar por color selecciona al menos un color.')
    if cfg['linea_orientacion'] not in ('vertical', 'horizontal'):
        raise ValueError('Orientación inválida.')
    if cfg['linea_direccion'] not in ('positivo', 'negativo'):
        raise ValueError('Dirección de conteo inválida.')
    if not 0.15 <= float(cfg['linea_posicion']) <= 0.85:
        raise ValueError('Línea de conteo: posición entre 15% y 85%.')
    if not 0 <= int(cfg['camara_indice']) <= 20:
        raise ValueError('Índice de cámara entre 0 y 20.')
    if not (320 <= int(cfg['camara_ancho']) <= 3840 and 240 <= int(cfg['camara_alto']) <= 2160):
        raise ValueError('Resolucion de camara fuera de rango.')
    if not 5 <= int(cfg['camara_fps']) <= 60:
        raise ValueError('FPS solicitados de webcam entre 5 y 60.')
    if not 0.02 <= float(cfg['intervalo_analisis']) <= 1.0:
        raise ValueError('Intervalo de analisis entre 0.02 y 1 segundo.')
    if int(cfg['analisis_ancho']) not in (640, 800, 960, 1280):
        raise ValueError('Ancho de análisis: 640, 800, 960 o 1280.')
    if not 1 <= int(cfg['min_confirmaciones']) <= 5:
        raise ValueError('Confirmaciones entre 1 y 5.')
    for k in ('roi_x','roi_y','roi_w','roi_h'):
        cfg[k] = float(cfg[k])
    if not (0 <= cfg['roi_x'] < 1 and 0 <= cfg['roi_y'] < 1
            and 0 < cfg['roi_w'] <= 1 and 0 < cfg['roi_h'] <= 1
            and cfg['roi_x'] + cfg['roi_w'] <= 1.001
            and cfg['roi_y'] + cfg['roi_h'] <= 1.001):
        raise ValueError('ROI: x,y,w,h entre 0 y 1, dentro del área de cámara.')
    if cfg['modo_envio'] in ('mqtt', 'ambos'):
        if not str(cfg['mqtt_host']).strip() or '://' in cfg['mqtt_host']:
            raise ValueError('Escribe el hostname MQTT sin mqtt:// ni mqtts://.')
        if not 1 <= int(cfg['mqtt_puerto']) <= 65535:
            raise ValueError('Puerto MQTT inválido.')
        topic = cfg['mqtt_topic'].replace('{cliente_id}', cfg['cliente_id'])
        if not topic or '#' in topic or '+' in topic:
            raise ValueError('Topic MQTT debe ser de publicación, sin comodines + o #.')
    if cfg['modo_envio'] in ('http', 'ambos'):
        if not str(cfg['http_url']).startswith(('http://', 'https://')):
            raise ValueError('La URL HTTP debe empezar con http:// o https://.')
        if not 1 <= int(cfg['http_timeout']) <= 30:
            raise ValueError('Timeout HTTP inválido (1-30 segundos).')
    cfg['camara_indice'] = int(cfg['camara_indice'])
    cfg['camara_ancho'] = int(cfg['camara_ancho'])
    cfg['camara_alto'] = int(cfg['camara_alto'])
    cfg['camara_fps'] = int(cfg['camara_fps'])
    cfg['intervalo_analisis'] = float(cfg['intervalo_analisis'])
    cfg['analisis_ancho'] = int(cfg['analisis_ancho'])
    cfg['linea_posicion'] = float(cfg['linea_posicion'])
    cfg['mqtt_puerto'] = int(cfg['mqtt_puerto'])
    cfg['http_timeout'] = int(cfg['http_timeout'])
    cfg['min_confirmaciones'] = int(cfg['min_confirmaciones'])
    return cfg


class ConfigStore:
    def __init__(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path = directory / 'config.json'
        self.lock = threading.RLock()
        loaded = json.loads(self.path.read_text('utf-8')) if self.path.exists() else {}
        self._config = {**DEFAULTS, **loaded}
        if not self._config['dispositivo_id']:
            self._config['dispositivo_id'] = uuid4().hex[:12]
        self.save(self._config)

    def get(self) -> dict:
        with self.lock:
            return dict(self._config)

    def save(self, settings: dict):
        config = validate_config(settings)
        with self.lock:
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            temp = self.path.with_suffix('.tmp')
            fd = os.open(str(temp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    json.dump(config, f, indent=2, ensure_ascii=False)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(temp, self.path)
                os.chmod(self.path, 0o600)
            finally:
                temp.unlink(missing_ok=True)
            self._config = config
