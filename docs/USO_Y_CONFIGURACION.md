# Manual de uso · BananaVision 2.7v

## Vista de operación

La pantalla pública muestra el logo TAYULABS, la cámara, el contador diario, versión `2.7v` y un acceso **Configuración**. El contador se adapta a valores grandes (`3.000`, `12.500`, etc.).

## Administración y PIN

La primera vez se crea un PIN numérico de 6 a 8 dígitos. El PIN permite abrir Cámara y conteo, Logos y referencias, Cliente/MQTT/HTTP e Historial. El archivo de PIN se almacena localmente; no existe PIN predeterminado universal.

## Capturar cajas y registrar logos

1. Abre **Configuración → Logos y referencias**.
2. Para un logo, elige o registra un `logo_id`, captura desde la webcam, encierra el diseño con un rectángulo y guarda.
3. Puedes agregar varias fotos desde ángulos e iluminaciones diferentes para **la misma marca**.
4. Las fotos completas de cajas se guardan como material de entrenamiento; **no entrenan el ONNX automáticamente**.
5. Puedes borrar una foto de referencia o eliminar una marca completa. El historial de conteos queda independiente.

## Motor de visión

- `logos`: reconoce diseños mediante ORB y sigue el centro del logo. No confirma físicamente el contorno completo de la caja.
- `cajas_experimental`: usa contornos para diagnóstico; no enviar como conteo de producción.
- `cajas_onnx`: detector de caja física ONNX, reconocimiento de marcas en los recortes y conteo por seguimiento.
- `hibrido`: ONNX + reconocimiento de logos de respaldo para detección/fusión. Puede generar errores cuando las cajas están juntas.

Activa `Contar cajas sin marca` si deseas registrar `sin_identificar` cuando exista caja física pero no reconocimiento de logo.

## Pruebas antes de producción

1. Inicia en canal `local` (sin envíos externos).
2. Prueba una caja sola, varias cajas pegadas y una caja sin marca.
3. Verifica que la ROI incluya solo la banda contada y no cajas apiladas en segundo plano.
4. Compara los resultados contra **conteo manual en vídeo**; revisa tanto cajas no contadas como duplicadas.
5. Ajusta modelo, sensibilidad, línea, frecuencia y referencias. Solo activa MQTT/HTTP después de validar.

## Mantenimiento básico

Revisa diariamente suciedad de la ventana de la cámara y calidad del enfoque. Establece revisión técnica periódica de cámara, alimentación, temperatura y espacio en disco según condiciones de polvo y humedad de cada planta.
