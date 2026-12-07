"""Registro persistente y cola de entrega. Nunca almacena imágenes de cámara."""
from __future__ import annotations
from datetime import datetime
import sqlite3
import threading
import time
from pathlib import Path
from uuid import uuid4


def payload_evento(event: dict) -> dict:
    # Contrato ESTRICTO: solamente las 3 propiedades acordadas.
    return {
        'fecha': event['fecha'],
        'logo_id': event['logo_id'],
        'cantidad_cajas': int(event['cantidad_cajas']),
    }


def nuevo_evento(logo_id, cantidad=1):
    return {
        'id': uuid4().hex,
        'fecha': datetime.now().astimezone().isoformat(timespec='seconds'),
        'logo_id': logo_id,
        'cantidad_cajas': int(cantidad),
    }


class EventStore:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        with self.lock, self.conn:
            self.conn.execute('PRAGMA journal_mode=WAL')
            self.conn.execute('''CREATE TABLE IF NOT EXISTS eventos (
                id TEXT PRIMARY KEY, fecha TEXT NOT NULL, logo_id TEXT NOT NULL,
                cantidad_cajas INTEGER NOT NULL, mqtt_requerido INTEGER NOT NULL,
                http_requerido INTEGER NOT NULL, mqtt_enviado INTEGER NOT NULL DEFAULT 0,
                http_enviado INTEGER NOT NULL DEFAULT 0, creado REAL NOT NULL
            )''')
            self.conn.execute('CREATE INDEX IF NOT EXISTS ix_eventos_fecha ON eventos(fecha)')

    def insert(self, logo_id, modo='local', cantidad=1):
        evento = nuevo_evento(logo_id, cantidad)
        mqtt_needed = int(modo in ('mqtt', 'ambos'))
        http_needed = int(modo in ('http', 'ambos'))
        with self.lock, self.conn:
            self.conn.execute('''INSERT INTO eventos
                 (id,fecha,logo_id,cantidad_cajas,mqtt_requerido,http_requerido,creado)
                 VALUES (?,?,?,?,?,?,?)''',
                 (evento['id'],evento['fecha'],logo_id,cantidad,mqtt_needed,http_needed,time.time()))
        return evento

    def pending(self, channel, limit=15):
        if channel not in ('mqtt','http'):
            raise ValueError('Canal inválido')
        with self.lock:
            rows = self.conn.execute(f'''SELECT id,fecha,logo_id,cantidad_cajas FROM eventos
                 WHERE {channel}_requerido=1 AND {channel}_enviado=0
                 ORDER BY creado,id LIMIT ?''', (limit,)).fetchall()
            return [dict(row) for row in rows]

    def delivered(self, channel, event_id):
        if channel not in ('mqtt','http'):
            raise ValueError('Canal inválido')
        with self.lock, self.conn:
            self.conn.execute(f'UPDATE eventos SET {channel}_enviado=1 WHERE id=?', (event_id,))

    def summary(self):
        today = datetime.now().astimezone().date().isoformat()
        with self.lock:
            row = self.conn.execute('''SELECT COALESCE(SUM(cantidad_cajas),0) cajas
                FROM eventos WHERE substr(fecha,1,10)=?''',(today,)).fetchone()
            pending = self.conn.execute('''SELECT
                COALESCE(SUM(mqtt_requerido-mqtt_enviado),0) mqtt,
                COALESCE(SUM(http_requerido-http_enviado),0) http FROM eventos''').fetchone()
            by_logo = self.conn.execute('''SELECT logo_id, SUM(cantidad_cajas) cantidad
                FROM eventos WHERE substr(fecha,1,10)=? GROUP BY logo_id ORDER BY cantidad DESC''', (today,)).fetchall()
            return {'hoy':row['cajas'], 'pendientes_mqtt':pending['mqtt'],
                    'pendientes_http':pending['http'], 'por_logo':[dict(r) for r in by_logo]}

    def history(self, limit=150):
        with self.lock:
            return [dict(r) for r in self.conn.execute('''SELECT fecha,logo_id,cantidad_cajas,
                 mqtt_requerido,mqtt_enviado,http_requerido,http_enviado FROM eventos
                 ORDER BY creado DESC, id DESC LIMIT ?''',(limit,)).fetchall()]

    def close(self):
        with self.lock:
            self.conn.close()
