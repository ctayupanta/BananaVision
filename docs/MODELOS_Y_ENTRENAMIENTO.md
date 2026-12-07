# Motores de visión y modelos

## ORB: referencias de logos

Las imágenes registradas por usuario se convierten en referencias visuales ORB. Varias imágenes con el mismo `logo_id` ayudan a reconocer el diseño desde diferentes ángulos. El reconocimiento por logo **no equivale a detectar una caja física**.

## ONNX: detección de cajas

El motor `cajas_onnx` necesita un modelo de cajas compatible. Se incluye un mecanismo opcional para descargar desde un repositorio externo un detector YOLOv8n de logística que contiene la clase `cardboard box`. **Los pesos no forman parte de este repositorio ni de su licencia MIT.**

- Fuente externa: https://huggingface.co/MTerryJack/Element-Detect-WarehouseLogistics
- Archivo externo: `weights.onnx`, guardado localmente como `cajas_logistica_demo.onnx`.
- Procedencia y hash SHA256: [`modelo_logistica.py`](../modelo_logistica.py).
- El detector de logística es una **demostración no validada para cajas de banano**.
- Antes de redistribuir o comercializar pesos de terceros, revisa sus derechos de uso, ya que no hemos verificado una licencia explícita para este modelo.

## Motor híbrido

Fusiona propuestas del detector ONNX con referencias ORB de logos. Si ONNX no detecta un objeto, el logo puede actuar como respaldo cuando la configuración lo permite. No elimina todos los riesgos de doble conteo u omisiones, especialmente con cajas pegadas o parcialmente ocultas.

## Cómo especializar el modelo

1. Captura fotos/vídeos con la cámara instalada en su ubicación final.
2. Fotografía cajas separadas, juntas, sin logo, colores café/blanco/amarillo, variaciones de iluminación y bandas vacías.
3. Etiqueta **cada caja física** con un rectángulo independiente; excluye las cajas almacenadas fuera de la ROI.
4. Utiliza `etiquetar_cajas.py` y `preparar_dataset.py` para preparar datos de entrenamiento.
5. Entrena fuera de la Raspberry y exporta a ONNX usando el formato de entrada/salida compatible con `cajas.py`.
6. Valida con un vídeo distinto del entrenamiento. Mide falsos positivos, omisiones, duplicados y rendimiento FPS en la Raspberry Pi 5.

**Licencias:** bibliotecas y pesos de modelos de terceros pueden tener términos independientes, incluidos AGPL o licencias comerciales. Publicar el código MIT no extiende esa licencia al modelo externo. Consulta [THIRD_PARTY_NOTICES](../THIRD_PARTY_NOTICES.md).
