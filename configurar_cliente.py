#!/usr/bin/env python3
"""Configuración interactiva vía SSH. Evita dejar tokens en historial de comandos."""
from getpass import getpass
from configuracion import ConfigStore, data_directory


def ask(text, old, sensitive=False):
    hint='[guardado]' if sensitive and old else str(old)
    value = (getpass if sensitive else input)(f'{text} ({hint}): ').strip()
    return old if not value else value


def main():
    store=ConfigStore(data_directory())
    c=store.get()
    print('=== CONFIGURAR BANANAVISION ===')
    print('Pulsa Enter para conservar el valor actual. No escribimos la clave en pantalla.')
    c['cliente_id']=ask('ID de cliente',c['cliente_id'])
    c['modo_envio']=ask('Modo: local/mqtt/http/ambos',c['modo_envio']).lower()
    c['camara_indice']=ask('Índice USB',c['camara_indice'])
    c['modo_vision']=ask('Motor: logos/cajas_experimental/cajas_onnx/hibrido',c['modo_vision']).lower()
    if c['modo_vision'] in ('cajas_onnx','hibrido'):
        c['modelo_cajas']=ask('Ruta ONNX de una clase caja',c['modelo_cajas'])
        c['confianza_cajas']=ask('Confianza mínima',c['confianza_cajas'])
    if c['modo_vision']=='hibrido':
        c['hibrido_logo_cada']=ask('Hibrido: buscar logos cada N análisis (1-4)',c['hibrido_logo_cada'])
        c['hibrido_rescate_logo']=ask('Permitir rescate por logo: s/n',
                                     's' if c['hibrido_rescate_logo'] else 'n').lower()=='s'
    c['linea_orientacion']=ask('Línea: vertical/horizontal',c['linea_orientacion']).lower()
    c['linea_direccion']=ask('Sentido: positivo/negativo',c['linea_direccion']).lower()
    if c['modo_envio'] in ('mqtt','ambos'):
        c['mqtt_host']=ask('Host MQTT',c['mqtt_host'])
        c['mqtt_puerto']=ask('Puerto MQTT',c['mqtt_puerto'])
        c['mqtt_topic']=ask('Topic MQTT',c['mqtt_topic'])
        c['mqtt_usuario']=ask('Usuario MQTT',c['mqtt_usuario'])
        c['mqtt_password']=ask('Clave MQTT',c['mqtt_password'],sensitive=True)
        c['mqtt_tls']=ask('TLS: s/n','s' if c['mqtt_tls'] else 'n').lower() == 's'
    if c['modo_envio'] in ('http','ambos'):
        c['http_url']=ask('URL HTTP endpoint',c['http_url'])
        c['http_token']=ask('Token HTTP Bearer',c['http_token'],sensitive=True)
    if c['modo_vision']=='hibrido' and c['hibrido_rescate_logo'] and c['modo_envio']!='local':
        print('ADVERTENCIA: rescate por logo sin ONNX es experimental. Puede producir errores de conteo.')
        if input('¿Continuar con publicación REAL a MQTT/HTTP? s/N: ').strip().lower()!='s':
            print('Sin cambios. Selecciona Canal=local para pruebas.')
            return
    store.save(c)
    print('Configuración guardada en',store.path)
    print('No hay imágenes en el JSON MQTT/HTTP. Reinicia el servicio para aplicar cambios.')

if __name__=='__main__':main()
