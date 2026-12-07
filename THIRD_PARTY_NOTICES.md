# Componentes externos, modelos y marca

La licencia MIT de [`LICENSE`](LICENSE) cubre **solo el código propio cuyos derechos puedan ser licenciados por TAYULABS**. No incorpora derechos de terceros por el mero hecho de estar citados aquí.

## Dependencias instaladas por separado

- Python y Tkinter (bibliotecas de la distribución Python).
- OpenCV (`cv2`) y NumPy.
- ONNX Runtime (CPU) para inferencia de cajas.
- Pillow para imágenes.
- Requests para HTTP.
- Eclipse Paho MQTT para publicación de eventos.

Estas bibliotecas se instalan como dependencias; sus licencias deben respetarse en cada redistribución.

## Detector de logística externo

El script [`modelo_logistica.py`](modelo_logistica.py) permite obtener, bajo acción del usuario, pesos alojados en:

https://huggingface.co/MTerryJack/Element-Detect-WarehouseLogistics

**No se incluye `weights.onnx`, ni ningún otro archivo `.onnx` o `.pt`.** La procedencia y el checksum están en el script. No se identificó una licencia de reutilización suficientemente clara para atribuirle derechos de distribución comercial. Consulta al titular antes de redistribuir el modelo.

Los modelos y herramientas Ultralytics pueden estar sometidos a **AGPL-3.0 o licencia Enterprise**, según origen y versión. Verifica los términos de cualquier peso/preentrenamiento que elijas usar o vender.

- https://docs.ultralytics.com/models/yolov8/
- https://www.ultralytics.com/license

## Identidad TAYULABS

El archivo `assets/tayulabs_logo.png`, el nombre comercial **TAYULABS** y su identidad visual se proporcionan para identificar el proyecto original; **no se ofrecen bajo la licencia MIT del código** y no se autoriza la suplantación, el patrocinio implícito ni la comercialización de productos con la marca sin permiso del titular.

Los archivos `demo/` contienen ejemplos sintéticos de prueba incluidos en esta distribución. No contienen imágenes reales de clientes.

Si vas a publicar un fork, reemplaza el logo y el nombre en la interfaz para evitar confusión con el proyecto original.
