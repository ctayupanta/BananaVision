# Mejoras de rendimiento

- Dos hilos: V4L2 captura y ONNX/ORB análisis. No hay cola de frames ni retardo acumulado.
- Vista previa limitada a ~11 FPS, independiente de inferencia.
- Métricas de FPS de cámara, FPS de análisis y milisegundos por análisis.
- Ajustes de resolución, FPS, tamaño de procesamiento e intervalo en la GUI.
- MQTT/HTTP y esquema de 3 campos sin cambios.
- El modelo de logística genérico todavía requiere validación en una banda real.
- Al instalar, los parámetros anteriores quedan guardados; cámbialos en el panel manualmente.
