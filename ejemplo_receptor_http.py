#!/usr/bin/env python3
"""Servidor de PRUEBA HTTP en localhost:9090. NO usar como backend de producción."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            if self.path != '/conteo':
                self.send_error(404)
                return
            size=int(self.headers.get('Content-Length','0'))
            if size < 2 or size > 2048:
                self.send_error(400)
                return
            payload=json.loads(self.rfile.read(size))
            if set(payload) != {'fecha','logo_id','cantidad_cajas'}:
                self.send_error(422,'Esquema inesperado')
                return
            print('CLIENTE:',self.headers.get('X-Cliente-ID'))
            print('EVENTO:',self.headers.get('Idempotency-Key'))
            print('DATOS:',json.dumps(payload,ensure_ascii=False))
            self.send_response(201)
            self.end_headers()
            self.wfile.write(b'{"ok":true}')
        except (ValueError,TypeError,json.JSONDecodeError):
            self.send_error(400)

if __name__=='__main__':
    print('PRUEBAS: http://127.0.0.1:9090/conteo')
    ThreadingHTTPServer(('127.0.0.1',9090),Handler).serve_forever()
