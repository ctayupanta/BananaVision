# Modelo de cajas listo para descargar — BananaVision 2.2

Esta actualización permite probar la detección de cajas físicas **sin entrenar previamente**. Reconoce las cajas con el modelo general de logística publicado por MTerryJack (YOLOv8n, 20 clases), seleccionando **únicamente la clase 2 `cardboard box`**. Los logos cargados anteriormente siguen identificándose de forma independiente mediante ORB.

**No se incluyen los pesos ONNX en este ZIP.** La conexión de este entorno no permitió descargarlos para empaquetarlos. En la Raspberry, el botón «Descargar detector de cajas de PRUEBA» o el comando `python3 modelo_logistica.py` descarga el archivo exacto desde Hugging Face y valida su SHA256 antes de usarlo.

## Uso

1. Cierra BananaVision. Descomprime este ZIP y reemplaza los archivos de la aplicación anterior; tus logos y el historial permanecen en `~/.local/share/bananavision_pi5/`.
2. Ejecuta `./iniciar.sh`.
3. En **Cliente / MQTT / HTTP → Motor de detección**, haz clic en **Descargar detector de cajas de PRUEBA** (requiere Internet una vez). Si falla, descarga manualmente el archivo indicado abajo y colócalo en `~/.local/share/bananavision_pi5/modelos/cajas_logistica_demo.onnx`.
4. El botón asigna `cajas_onnx` y cambia el canal a `local` como medida preventiva. Pulsa **Guardar configuración**, reinicia la cámara y prueba cajas moviéndolas frente a la línea.
5. Configura ROI para excluir las cajas de la banda aérea y los trabajadores. Prueba varias cajas pegadas, cambios de ángulo y fondos; revisa si hay duplicados u omisiones.
6. Solamente cuando tengas vídeo real validado y buenas métricas de conteo, considera la conexión MQTT/HTTP.

### URL pública del ONNX original (12.3 MB)

https://huggingface.co/MTerryJack/Element-Detect-WarehouseLogistics/resolve/79350e40348ff519513963eb4149f9b1f3fd65da/weights.onnx

El nombre original es `weights.onnx`; se guarda con nombre `cajas_logistica_demo.onnx` para distinguirlo de un modelo entrenado con tus cajas. No lo renombres a `best.onnx` dando a entender que ya fue entrenado en la empacadora.

SHA256 declarado por el repositorio:
`f695550212d2dd2059928f543f3550690527bc0ed7071dca040e5f12c849e432`

### Limitaciones

- Este modelo puede detectar cajas genéricas, no se ha validado con cajas abiertas, cerradas, con marcas Dole ni aglomeradas sobre la cinta.
- **Un modelo preentrenado no garantiza que dos cajas pegadas se separen ni que no haya dobles conteos.** El seguimiento requiere validación contra conteo manual en vídeos tomados desde la cámara definitiva.
- El modelo tiene 20 clases y **no es intercambiable** con el ONNX de una clase `caja` descrito en la guía original. BananaVision 2.2 reconoce únicamente ese modelo público por hash y filtra la clase 2.
- El sitio del modelo no declara de forma clara una licencia de reutilización comercial. Verifica derechos antes de distribuirlo con un producto vendido a clientes.
- Las fotografías de las cajas y los logos no salen de la Raspberry mediante BananaVision. La descarga inicial trae solo los pesos del modelo desde Hugging Face.
- Para un uso industrial de alta fiabilidad sigue siendo necesario entrenar y medir un modelo específico con vídeos y fotos de la línea real.
