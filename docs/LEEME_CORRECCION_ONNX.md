# BananaVision 2.3 — Solución error OpenCV 4.6.0 ONNX Reshape

**Qué ocurrió:** OpenCV 4.6.0 del sistema no es capaz de interpretar algunas capas `Reshape` de ciertos ONNX YOLOv8. Ocurre durante la carga de pesos, antes de detectar cajas. La webcam ni tus logos son el problema.

## Pasos para corregirlo en la Raspberry Pi 5

1. Cierra BananaVision y detén el servicio si lo usas: `sudo systemctl stop bananavision.service`.
2. Descomprime la versión 2.3 reemplazando los archivos de la instalación anterior (sin borrar la carpeta de datos del usuario).
3. Desde la carpeta de la aplicación:

   ```bash
   chmod +x instalar_raspberry.sh iniciar.sh instalar_servicio.sh
   ./instalar_raspberry.sh
   ./iniciar.sh
   ```

   El instalador prepara `.venv/` con ONNX Runtime y reutiliza OpenCV del sistema; **requiere Raspberry Pi OS 64 bits (aarch64)** y acceso inicial a internet para paquetes Python.

4. Comprueba que `cajas_onnx` siga seleccionado y que la ruta del modelo descargado se conserve. En **Cliente / MQTT / HTTP**, usa **Canal = local** para las pruebas iniciales.
5. Detén/inicia la cámara. La carga del modelo ya usa ONNX Runtime y **no** `cv2.dnn.readNetFromONNX`.

### Verificar ONNX sin encender la cámara

Desde la carpeta de BananaVision:

```bash
.venv/bin/python verificar_modelo.py
```

O escribe la ruta del modelo:

```bash
.venv/bin/python verificar_modelo.py "$HOME/.local/share/bananavision_pi5/modelos/cajas_logistica_demo.onnx"
```

Debe indicar `Inferencia correcta`. El script no transmite conteos ni abre la cámara.

Si usas el modo servicio, actualiza el servicio ejecutando **otra vez** `./instalar_servicio.sh` (instalará el ejecutable Python del `.venv`); no ejecutes servicio e interfaz a la vez.

### Qué se conserva

Las marcas, configuraciones y eventos quedan en `~/.local/share/bananavision_pi5/`. El update no modifica esa carpeta ni cambia el JSON MQTT/HTTP (`fecha`, `logo_id`, `cantidad_cajas`).

### Límites y diagnóstico

- Si `uname -m` muestra `armv7l` / 32 bits, las ruedas oficiales de ONNX Runtime de este método no son compatibles: instala Raspberry Pi OS de 64 bits o adapta un runtime compilado para tu arquitectura.
- Este parche ha sido probado con sesiones ONNX Runtime simuladas y pruebas automatizadas. No se ha probado todavía con el archivo de pesos `weights.onnx` real en una Raspberry Pi 5; la precisión del detector requiere validación en vivo.
- Si sigue fallando, comparte el error de `.venv/bin/python verificar_modelo.py`, y los resultados de `uname -m` y `.venv/bin/python -c 'import cv2, onnxruntime; print(cv2.__version__,onnxruntime.__version__)'`.
