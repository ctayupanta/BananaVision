# Integración MQTT / HTTP

BananaVision envía **solo tres campos por evento**. No transmite imágenes ni vídeos de las cajas.

```json
{
  "fecha": "2026-11-15T10:30:00-05:00",
  "logo_id": "dole",
  "cantidad_cajas": 1
}
```

`logo_id="sin_identificar"` representa una caja contada sin marca identificada, cuando esta opción está habilitada.

## MQTT

- Configuración en **Cliente / MQTT / HTTP**.
- MQTT v5, publicación QoS 1, `retain=False`.
- Topic de ejemplo: `clientes/{cliente_id}/banano/conteos`.
- El ID del evento se publica como propiedad MQTT `evento_id`; **no se añade al JSON**.
- Configura TLS, CA personalizada si procede y credenciales diferentes por cliente.

## HTTP

```http
POST /v1/banano/conteos HTTP/1.1
Content-Type: application/json
X-Cliente-ID: cliente_001
Idempotency-Key: <id-unico-del-evento>
Authorization: Bearer <token>
```

El cuerpo es el JSON de tres campos del inicio. Se recomienda `https://` y que el servidor aplique idempotencia usando `Idempotency-Key` para evitar duplicaciones en los reintentos.

## Conectividad intermitente

Los registros se guardan en SQLite, con marca de entrega por canal y reintentos. Un mensaje marcado como enviado no garantiza por sí solo que el consumidor remoto lo haya contabilizado correctamente: valida la respuesta y la deduplicación en el servidor.

## Datos del cliente

Las credenciales y parámetros se guardan en el equipo local, no en este repositorio. Nunca copies `~/.local/share/bananavision_pi5/` a un repositorio público.

Ejemplo mínimo de receptor HTTP local para pruebas: [`ejemplo_receptor_http.py`](../ejemplo_receptor_http.py).
