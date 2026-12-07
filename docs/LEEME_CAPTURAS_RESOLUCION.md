# BananaVision 2.6 · Fotografías de cajas, referencias de logos y webcam USB

## Actualizar conservando tus datos

1. Cierra la aplicación. Si corre como servicio: `sudo systemctl stop bananavision.service`.
2. Descomprime esta versión **sobre la carpeta del programa anterior**, reemplazando los `.py` y demás archivos del programa. No borres la carpeta `~/.local/share/bananavision_pi5/` (configuración, claves, logos, historial, modelos descargados).
3. Inicia con `./iniciar.sh`. Si es una instalación nueva, ejecuta previamente `chmod +x instalar_raspberry.sh iniciar.sh && ./instalar_raspberry.sh`.
4. Si usas el servicio, vuelve a ejecutar `./instalar_servicio.sh` según tu instalación.

## Hacer fotografías de cajas desde la MISMA webcam

1. Abre **Cámara y conteo**, pulsa **▶ Iniciar cámara**.
2. Coloca una caja sola, varias juntas, cajas a diferentes distancias y condiciones de luz. Pulsa **📷 Tomar foto de caja(s)** tantas veces como quieras. Se guarda el **fotograma original completo, sin recuadros ni línea amarilla**, no la imagen reducida de la vista previa.
3. Las fotos estarán en `~/.local/share/bananavision_pi5/dataset_entrada/` (o `$BANANAVISION_DATA/dataset_entrada/` si configuraste esa variable). Se pueden copiar al PC.
4. La aplicación indica el número de fotos guardadas. Se trata de fotografías de **entrenamiento**, no de nuevos detectores; no modifican automáticamente el archivo `best.onnx`.

**Para mejorar realmente el modelo de cajas**, anota cada caja por separado usando el etiquetador del ZIP:

```bash
cd /ruta/a/bananavision_python_pi5
.venv/bin/python etiquetar_cajas.py --imagenes "$HOME/.local/share/bananavision_pi5/dataset_entrada" --etiquetas "$HOME/.local/share/bananavision_pi5/dataset_etiquetas"
```

Si utilizas `BANANAVISION_DATA`, sustituye el directorio en ambos argumentos. `S` guarda, `N` siguiente, `U` deshacer, `Q` salir. **Dos cajas pegadas deben tener dos rectángulos individuales.** Marca solo las cajas sobre la banda que quieras contabilizar, no las cajas apiladas en segundo plano. Después prepara el dataset con `preparar_dataset.py` y entrena/exporta el modelo en tu PC; finalmente carga el nuevo ONNX en la configuración de BananaVision. Evita entrenar y validar con fotogramas consecutivos del mismo vídeo: reserva grabaciones diferentes para validar el conteo.

## Foto de logo usando el video en vivo

1. Deja iniciada la webcam.
2. Ve a **Logos y referencias**. Escribe nombre comercial e `ID del logo` (p. ej., `dole`) o selecciona una marca existente.
3. Pulsa **📷 Tomar foto desde cámara y recortar logo**.
4. Se congela la imagen actual en una ventana. Arrastra un rectángulo sobre **un único logo**, sin incluir otras cajas o demasiado fondo. Pulsa **Guardar logo seleccionado**.
5. Puedes repetir las tomas con frente, lateral, diferentes tamaños y ángulos. Las fotos de un `logo_id` existente se agregan de inmediato a sus referencias. Sigue el máximo existente de 12 fotos por marca / 80 en total. Para evitar fotos inútiles el sistema rechaza recortes sin suficiente detalle ORB.

A diferencia de las fotos de cajas, **una referencia de logo sí queda disponible inmediatamente para su reconocimiento**. No reentrena el detector ONNX de cajas. Los logos existentes importados desde archivos siguen funcionando.

## Lista de resoluciones USB

1. Ve a **Cámara y conteo → Configurar webcam** (o **Cliente / MQTT / HTTP → Cámara y conteo**).
2. Introduce el **Índice USB** correcto, normalmente `0`.
3. Pulsa **Buscar resoluciones de webcam**. El programa consulta `v4l2-ctl --device=/dev/video0 --list-formats-ext` y muestra en el desplegable las dimensiones que **reporta la webcam real**, por ejemplo `640 × 480`, `1280 × 720`, `1920 × 1080` si las ofrece.
4. Elige un tamaño de la lista, pulsa **Guardar configuración**, detén e inicia la cámara. La barra mostrará la **resolución efectivamente obtenida** y los FPS reales.

Si la cámara no informa formatos discretos, o `v4l2-ctl` no está disponible, la aplicación mostrará solo la resolución que ya estaba guardada y un mensaje; **no inventará una lista de capacidades**. `v4l-utils` viene incluido en `instalar_raspberry.sh`. En algunas cámaras, la combinación resolución/FPS puede ser distinta de la solicitada: por eso es importante comprobar el valor real en la barra de Cámara.

## Privacidad y comunicaciones

Las fotografías de cajas y logos permanecen en los directorios locales. No se adjuntan a MQTT/HTTP. Los eventos de conteo **siguen enviando exactamente**:

```json
{"fecha":"2026-11-14T22:48:00-05:00","logo_id":"dole","cantidad_cajas":1}
```

Las capturas no generan eventos de conteo. Si estás haciendo pruebas, usa `modo_envio=local` antes de contar cajas para no alimentar la plataforma con conteos experimentales.
