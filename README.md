<p align="center">
  <img src="assets/tayulabs_logo.png" width="190" alt="TAYULABS" />
</p>

<h1 align="center">BananaVision</h1>
<p align="center"><strong>Detección, identificación y conteo de cajas de banano con Raspberry Pi 5</strong></p>
<p align="center">Python · OpenCV · ONNX Runtime · MQTT / HTTP · Interfaz táctil</p>
<p align="center"><strong>Versión de la interfaz: 2.7v · Estado: prototipo / MVP</strong></p>

> Proyecto open source desarrollado por **TAYULABS — Ecuador**. La aplicación se publica para aprendizaje, colaboración y pruebas. **No se garantiza precisión industrial sin calibración y validación en campo.**

![Vista previa ilustrativa de BananaVision](docs/media/vista_previa_demo.png)

*Vista ilustrativa con una escena sintética; el número del contador no representa producción real.*

## ¿Qué hace?

BananaVision analiza una webcam USB en una Raspberry Pi 5, identifica cajas y/o sus logos, sigue los objetos y registra el paso por una línea virtual. El sistema puede enviar solo **fecha, identificador de marca y cantidad** a la plataforma del cliente.

- **Cuatro motores:** `logos`, `cajas_experimental` (diagnóstico), `cajas_onnx` y `hibrido` (ONNX + ORB).
- **Motor híbrido:** combina detección de cajas con referencias fotográficas de logos; puede emplear logos como respaldo cuando el modelo no identifica una caja.
- **Conteo con seguimiento:** identificadores temporales y cruce de línea para reducir dobles conteos.
- **Pantalla táctil:** cámara y contador grande; configuraciones detrás de un PIN de administrador.
- **Referencias desde webcam:** captura de logos recortados y fotografías de cajas para el dataset.
- **Configurable:** ROI, resolución solicitada, sensibilidad, colores de caja, dirección y línea de conteo.
- **Conectividad:** MQTT v5/QoS 1 y/o HTTP POST, con reintentos y almacenamiento SQLite.
- **Sin enviar imágenes:** los eventos externos contienen únicamente tres campos. Las capturas quedan locales.

## Instalación rápida (Raspberry Pi 5)

**Requisitos:** Raspberry Pi OS de 64 bits (`aarch64`) con escritorio, webcam USB y conectividad de red opcional para integración. El primer instalador requiere internet para dependencias.

```bash
git clone https://github.com/TU-USUARIO/BananaVision.git
cd BananaVision
chmod +x instalar_raspberry.sh iniciar.sh
./instalar_raspberry.sh
./iniciar.sh
```

> Sustituye `TU-USUARIO` por tu cuenta después de crear el repositorio. También puedes descargar el código y abrir una terminal dentro de la carpeta sin usar `git clone`.

El instalador usa paquetes del sistema para OpenCV y Tkinter, y un entorno virtual `.venv` para ONNX Runtime. **No requiere entrenar los logos.** El modelo ONNX de cajas **no está incluido** en el repositorio.

[Guía detallada de instalación y resolución de problemas](docs/INSTALACION.md)

## Primeros pasos

1. Inicia BananaVision y crea un **PIN de 6 a 8 dígitos** al abrir **Configuración** por primera vez.
2. Selecciona la cámara y la resolución; delimita la zona de la banda mediante **ROI**.
3. En **Logos y referencias**, crea una marca (`logo_id`) y captura o sube imágenes de su logo.
4. Empieza en motor `logos` para comprobar la cámara y el reconocimiento visual.
5. Para detectar cajas físicas, configura `cajas_onnx` o `hibrido` y selecciona un modelo ONNX compatible.
6. Prueba cruces con una caja sola, varias cajas juntas y cajas sin logo; compara el historial con un conteo manual.
7. Mantén el canal en **`local`** hasta validar los resultados y recién después configura MQTT o HTTP.

[Motor de visión y modelos externos](docs/MODELOS_Y_ENTRENAMIENTO.md) · [Manual de uso](docs/USO_Y_CONFIGURACION.md)

## Arquitectura

```mermaid
flowchart TD
    A[Webcam USB] --> B[Captura y ROI]
    B --> C{Motor seleccionado}
    C -->|logos| D[Referencias ORB]
    C -->|cajas_onnx| E[Detector de cajas ONNX]
    C -->|hibrido| F[ONNX + rescate por logo]
    C -->|experimental| G[Contornos: solo diagnóstico]
    D --> H[Seguimiento temporal]
    E --> H
    F --> H
    H --> I[Conteo por cruce de línea]
    I --> J[(SQLite local)]
    J --> K[MQTT / HTTP]
```

## Formato de envío

La estructura enviada por MQTT/HTTP es **solo**:

```json
{
  "fecha": "2026-11-15T10:30:00-05:00",
  "logo_id": "dole",
  "cantidad_cajas": 1
}
```

En MQTT el `cliente_id` puede figurar en el *topic*; en HTTP se usa la cabecera `X-Cliente-ID`. El identificador de evento para deduplicación se transmite como cabecera o propiedad MQTT y **no como parte del JSON**.

Una caja detectada sin marca podrá enviarse como `logo_id: "sin_identificar"` cuando esté activada la opción correspondiente.

[Documentación MQTT y HTTP](docs/INTEGRACIONES.md)

## Estructura del repositorio

| Ruta | Descripción |
|---|---|
| `app_escritorio.py` / `main.py` | Interfaz de operación y arranque |
| `camera.py`, `vision.py`, `cajas.py`, `hibrido.py` | Captura, logos y detección de cajas |
| `seguimiento_cajas.py`, `conteo.py` | Seguimiento temporal y conteo |
| `registro.py`, `capturas.py` | Marcas, referencias y fotografías |
| `configuracion.py`, `acceso_admin.py` | Configuración y PIN |
| `eventos.py`, `envios.py` | SQLite, MQTT y HTTP |
| `servicio.py`, `instalar_servicio.sh` | Ejecución opcional sin ventana (systemd) |
| `tests/` | Pruebas automatizadas |
| `demo/` | Imágenes sintéticas de prueba |
| `docs/` | Guías de instalación, modelos, seguridad y versiones |

## Pruebas

En Raspberry Pi OS Desktop, con las dependencias instaladas:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Algunas pruebas de la interfaz necesitan una pantalla gráfica o `xvfb`. El rendimiento FPS y el conteo real **deben validarse en hardware**, con vídeo de la banda y conteo manual.

## Seguridad y privacidad

- **No publiques** `~/.local/share/bananavision_pi5/`: contiene PIN cifrado mediante derivación de clave, referencias de marcas, historiales y potenciales credenciales MQTT/HTTP.
- El PIN impide el acceso casual a configuración **pero no sustituye la seguridad del sistema operativo**.
- Usa TLS y credenciales únicas por cliente para MQTT/HTTP; no subas tokens ni modelos privados.
- Antes de distribuir con clientes, verifica los derechos del modelo ONNX externo y la seguridad de la instalación.

Lee [SECURITY.md](SECURITY.md) y [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Contribuir

Se aceptan incidencias y propuestas de mejora, especialmente en separación de cajas pegadas, rendimiento en ARM64, métricas de precisión y pruebas con cámaras USB. Lee [CONTRIBUTING.md](CONTRIBUTING.md).

## Licencia

El **código original de este repositorio** se publica bajo la [licencia MIT](LICENSE), sujeto a los derechos de sus autores. El **nombre y el logo TAYULABS** se conservan como identidad de la empresa y **no quedan licenciados para uso comercial como marca** por la licencia del código. Los pesos/modelos de terceros tienen condiciones propias y no se incluyen.

**Desarrollado por TAYULABS — Ecuador.**
