# BananaVision 2.5 — Fotos combinadas y colores opcionales para cajas

## Qué cambia

1. El detector **ONNX propone cajas físicas**; luego busca el logo DENTRO de cada caja. No se cuentan logos. Si el modelo ONNX no detecta una caja blanca con logo, registrar más fotos del logo por sí solo no la recuperará.
2. Las fotografías que tengan el **mismo `logo_id` se combinan como evidencias**. La búsqueda del logo se realiza en un recorte de la imagen de webcam original (más resolución que la usada para ONNX) y aprovecha vistas frontal/lateral e impresiones reales. Si varias marcas se parecen, el algoritmo puede responder `sin_identificar` en lugar de adivinar.
3. **Cliente / MQTT / HTTP → Colores permitidos**: casillas Café/cartón, Blanco, Amarillo (las tres marcadas inicialmente). Se muestran etiquetas de color para diagnóstico. La casilla **Validar / filtrar candidatos por color** está desactivada por defecto. Activarla elimina propuestas ONNX sin suficiente color seleccionado; ¡también puede descartar cajas reales por sombras e iluminación! **El color no genera nuevas cajas**, por lo que no arregla por sí solo falsos negativos del detector genérico.
4. En **Probar fotografía**, cuando el ONNX no detecta ninguna caja, se realiza una comprobación de logo en toda la foto para distinguir si falló la detección de cajas o la clasificación de marca. La prueba no cuenta ni envía eventos.
5. Se mantienen la cámara desacoplada, los datos del cliente y MQTT/HTTP. **JSON sin cambios**: `{ "fecha": "...", "logo_id": "dole", "cantidad_cajas": 1 }`. Nunca transmite imagen ni color, vídeo o recortes.

## Actualización

Detén primero la aplicación y el servicio, si existe: `sudo systemctl stop bananavision.service`. Copia solo los archivos del ZIP sobre la carpeta anterior. **No borres** `~/.local/share/bananavision_pi5/`: allí viven tus logos, tokens, configuración e historial. Arranca con `./iniciar.sh`. Si cambias de una versión anterior a 2.3, primero ejecuta `./instalar_raspberry.sh`. Si tienes servicio, reinstala su unidad con `./instalar_servicio.sh` y luego inícialo.

### Prueba recomendada para cajas blancas Dole

- En `logos y referencias` añade **3–6 imágenes nítidas del mismo logo_id** (`dole`), con laterales y frente, distintas escalas e iluminación; no cambies el ID al registrar más fotos.
- Configura `cajas_onnx`, ROI solo de banda terminada, marca colores `Blanco` y `Café/cartón` (si ambos pasan por esa línea) y deja **filtro por color desactivado** para la primera prueba.
- En `Probar fotografía`, observa `cajas candidatas` y `logo_id`. Si hay caja pero aparece `sin_identificar`, mejoraremos referencias/iluminación. Si muestra `0 cajas`, el detector ONNX no la está viendo y hay que ajustar modelo/cámara o especializar el ONNX con fotos de cajas blancas.
- No habilites envío MQTT/HTTP hasta validar comparando el historial local contra el conteo manual en vídeo de cajas individuales y juntas.

**Limitaciones:** el detector público logístico no fue entrenado para estas condiciones industriales. Color y ORB son heurísticas; no garantizan detectar cajas pegadas, no duplicar o leer el logo correctamente en movimiento. Un modelo especializado y una cámara bien situada pueden ser necesarios.

---

