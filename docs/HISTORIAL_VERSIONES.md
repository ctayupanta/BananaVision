# Actualización de interfaz táctil — TAYULABS 2.7v

Esta versión conserva el motor híbrido de BananaVision 2.7 y agrega pantalla principal simplificada, PIN táctil de administrador, borrado individual de referencias y captura de cajas/logos en la sección **Logos y referencias**. **Consulta [LEEME_INTERFAZ_TACTIL_2_7v.md](LEEME_INTERFAZ_TACTIL_2_7v.md) antes de actualizar.**

No borres `~/.local/share/bananavision_pi5/`, donde se guardan las referencias, la configuración y los conteos. El inicio automático al encender la Raspberry Pi queda para una fase futura; al abrir la aplicación sí se inicia la cámara automáticamente.

---

# BananaVision 2.7 — NUEVO motor `hibrido`

**Descubre cajas con ONNX y combina logos ORB de la cámara para clasificar y, opcionalmente, rescatar objetos no detectados físicamente.** El modo se selecciona en **Cliente / MQTT / HTTP → Motor de detección → hibrido**. Reutiliza el mismo ONNX y las fotos de logos ya registrados.

- **Verde** = caja ONNX física; **naranja** = logo de respaldo, **no caja física confirmada**.
- ONNX y ORB se fusionan cuando corresponden a la misma caja y comparten seguimiento. Se cuenta solo por cruce de línea.
- Nuevos ajustes: `Buscar logos cada N análisis` (1 a 4; iniciar con 2) y `Permitir conteo mediante logo si ONNX no encuentra caja (experimental)`.
- `Contar cajas sin marca como sin_identificar` sigue registrando cajas físicas detectadas por ONNX aunque no reconozca el logo.
- **Modo local recomendado** hasta validar contra conteo manual de un vídeo de cajas juntas. No se garantiza precisión industrial ni cero dobles conteos sin un modelo adaptado a la banda.
- Los mensajes MQTT/HTTP siguen conteniendo **solo fecha, logo_id, cantidad_cajas**.

[Guía completa de BananaVision 2.7](LEEME_HIBRIDO.md).

---

> **Corrección 2.6.1:** en el recorte de logos el botón **Guardar logo seleccionado** se muestra arriba, con tamaño de ventana adaptable al monitor y atajos Ctrl+S / Enter. Ver `LEEME_BOTON_GUARDAR_LOGO.md`.

# BananaVision 2.6 — Capturar cajas y logos desde la cámara USB + resolución seleccionable

**NOVEDAD:** botones **Tomar foto de caja(s)** y **Tomar foto de logo (recortar)** usando la misma webcam activa. El selector de resolución consulta los tamaños V4L2 disponibles, y permite seleccionar sin escribir ancho/alto. Todos los detalles y pasos de uso están en [LEEME_CAPTURAS_RESOLUCION.md](LEEME_CAPTURAS_RESOLUCION.md).

- Fotografías de cajas → dataset local `~/.local/share/bananavision_pi5/dataset_entrada/`, listo para etiquetar y entrenar; **no modifican** el ONNX automáticamente.
- Fotografías de logos → se agrega el recorte al `logo_id` indicado y queda inmediatamente como referencia.
- Resoluciones → lista declarada por la webcam, no opciones inventadas; comprueba la resolución real que muestra la cámara tras aplicar el cambio.
- **Los payload MQTT/HTTP no cambian**: solo `fecha`, `logo_id` y `cantidad_cajas`. Nunca se transmiten capturas.

---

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

# BananaVision 2.4 — Captura desacoplada / mayor fluidez

**Novedad:** la webcam USB y el análisis ONNX se ejecutan en hilos distintos. Mientras una inferencia está ocupada, la cámara sigue actualizando el fotograma más reciente; los fotogramas obsoletos se descartan (no existe cola que añada latencia). La GUI muestra *Cam FPS*, *IA FPS* y *ms* de inferencia+logo. Esos números deben medirse en la Raspberry Pi 5 real, porque el rendimiento depende del modelo y los logos.

## Configuración inicial sugerida para 1 caja cada 2 segundos

En **Cliente / MQTT / HTTP → Cámara y conteo** usar:
- Cámara 1280 × 720, solicitar 30 FPS (el valor real puede ser inferior).
- Ancho de procesamiento 640. **Nota:** un ONNX exportado con entrada fija 640 × 640 seguirá ejecutando la red a 640 independientemente del tamaño de procesamiento.
- Intervalo análisis 0.08 s. La IA analizará tan rápido como permita la CPU, sin sumar una espera artificial después de cada inferencia.
- ROI activada, recortando solo la banda de salida; evitar cajas apiladas del fondo.
- Confirmaciones mínimas: 2 inicialmente. No reducir a 1 para producción sin validación.
- Modo de envío: `local` hasta verificar conteos sobre al menos 100 cajas físicas.

Si se observan menos de ~5 FPS de IA o latencia elevada con múltiples cajas/logos, la limitación probablemente sea el tiempo de inferencia del modelo y/o búsqueda ORB. Un modelo YOLO exportado nativamente a 320 píxeles, NCNN o acelerador externo pueden ayudar, pero **no se obtiene un modelo 320 real cambiando solo una casilla**.

**Conservación de datos:** sobrescribe únicamente los archivos del programa. NO borres `~/.local/share/bananavision_pi5/` (config, logos e historial). La configuración anterior ya guardada conserva antiguos valores 1080p/0.23s hasta que los modifiques en la interfaz.

> **Actualización 2.3:** el detector ONNX utiliza ONNX Runtime CPU para evitar el error `Reshape` de OpenCV 4.6.0. Consulta [LEEME_CORRECCION_ONNX.md](LEEME_CORRECCION_ONNX.md) e instala con `./instalar_raspberry.sh` antes de iniciar.

# BananaVision 2.2 — Detección de cajas genéricas para PRUEBA

**Novedad:** el botón **Descargar detector de cajas de PRUEBA** en **Cliente / MQTT / HTTP** obtiene el ONNX público del proyecto [MTerryJack/Element-Detect-WarehouseLogistics](https://huggingface.co/MTerryJack/Element-Detect-WarehouseLogistics). Este detector YOLOv8n incluye 20 clases; BananaVision filtra SOLO la clase **2 = cardboard box**. No necesitas entrenar para empezar a probar, aunque el resultado **no está validado para cajas de banano**. Los logos previamente cargados siguen funcionando.

El ZIP no contiene pesos debido a limitaciones para descargar binarios externos en este entorno; el botón descarga el ONNX directamente en tu Raspberry. Consulta **LEEME_MODELO_LISTO.md** para instrucciones, fuente, derechos y limitaciones. El canal se ajusta a `local` al pulsar el botón para evitar envíos de resultados sin validar.

---

# BananaVision 2 — Raspberry Pi 5 · detector de cajas + marca + MQTT/HTTP

**Arquitectura de BananaVision.** La diferencia fundamental es que en el modo `cajas_onnx` **primero detectamos cada caja física**, le asignamos seguimiento temporal individual y **después** buscamos un logo dentro de *esa caja*. Si una caja tiene el mismo logo impreso dos veces, es una sola unidad. Si dos cajas iguales están juntas, el detector entrenado debe devolver dos cajas diferentes y el seguidor conserva dos IDs distintos. El conteo ocurre una vez por ID confirmado cuando su centro atraviesa la línea en la dirección seleccionada.

> **Estado importante**: el motor puede descargar un modelo genérico YA ENTRENADO para cajas de cartón (es opcional), **PERO NO SE INCLUYE UN MODELO ENTRENADO específicamente para este tipo de cajas de banano**. Las dos fotografías compartidas no bastan para entrenar un modelo fiable. El modo de contornos funciona solo para **diagnóstico visual**, puede marcar bandas, estructuras u objetos unidos, y **por seguridad NO guarda ni transmite conteos**. Para contar en producción usa `cajas_onnx` después de crear un modelo de **una sola clase `caja`** y validarlo con vídeo real. Las pruebas automatizadas **no demuestran** precisión en empacadora, ausencia absoluta de dobles conteos ni FPS en Pi 5.

## Instalación / actualización sin perder clientes, marcas ni historial

Si ya tenías BananaVision instalada, detén el servicio y la interfaz antes de actualizar (no abras dos instancias que compitan por la webcam):

```bash
sudo systemctl stop bananavision.service 2>/dev/null || true
```

Extrae el ZIP actualizado sobre la carpeta anterior `bananavision_python_pi5` o copia los archivos nuevos. **No borres** `~/.local/share/bananavision_pi5/`: contiene configuración, logos y SQLite. Después:

```bash
chmod +x instalar_raspberry.sh iniciar.sh
./instalar_raspberry.sh
./iniciar.sh
```

Para comprobar las pruebas:

```bash
python3 -m unittest discover -s tests -v
```

La versión 2.4 conserva ONNX Runtime para la inferencia de cajas y OpenCV para cámara y logos. Ejecuta `./instalar_raspberry.sh` si actualizas desde una versión antigua.

## Configuración gráfica

En **Cliente / MQTT / HTTP → Motor de detección · cajas y logos**, al inicio de la pestaña, verás el selector. Desde **Cámara y conteo** también puedes pulsar **Configurar motor**. En versiones anteriores había una superposición visual con **Índice USB**, corregida en la versión 2.1:

| Campo | Qué elegir |
|---|---|
| **Motor de detección** | `logos` (motor anterior), `cajas_experimental` (diagnóstico, no envía), `cajas_onnx` (conteo por cada caja física) |
| **Modelo ONNX de cajas** | Ruta de archivo `.onnx` entrenado para detectar *cajas terminadas* en tu banda, p. ej. `/home/pi/modelos/banano_cajas.onnx` |
| **Confianza de caja** | Comienza en `0.48`, ajustar con videos anotados |
| **Contar cajas sin marca** | Sí: `logo_id="sin_identificar"` si no se logra leer la marca. No: se descarta el conteo de cajas no identificadas |
| **Línea** | `vertical` para banda izquierda → derecha o viceversa |
| **Sentido** | `positivo` para izquierda → derecha; `negativo` para derecha → izquierda |
| **Posición** | Empieza en `0.62`; ajusta dentro del campo de visión para que ambas caras de la línea sean visibles |
| **Detecciones mínimas** | `3` recomendado para seguimiento físico |
| **ROI** | Delimita únicamente la **banda de salida**; EXCLUYE las cajas apiladas arriba, personas y otras bandas |

**Importante para las fotografías de la empacadora:** la segunda muestra cajas blancas Dole cerradas sobre la banda de rodillos inferior, cajas apiladas arriba y una estructura de fondo. Si la cámara mira todo el espacio, un detector mal calibrado confundirá cajas en tránsito con cajas estacionarias. Instala una cámara fija con buena visibilidad de la parte frontal y superior de las cajas en el tramo de salida, limita la ROI a esa banda y ubica la línea de conteo en una zona donde ya esté visible cada caja completa. La primera imagen contiene cajas abiertas (todavía sin cierre); hay que definir si esas se consideran parte del conteo. El ejemplo presupone **cajas cerradas en la salida**.

**Flujo de 1 evento en producción:**

```text
Webcam USB 1080p
  │
  ▼
ROI de banda de salida
  │
  ▼
Modelo ONNX propio de 1 clase: "caja"
  ├─ caja A → bbox A → ID 1
  └─ caja B → bbox B → ID 2 (aunque toque la caja A)
  │
  ▼
ORB: busca marcas dentro de CADA caja por separado
  │
  ▼
Seguimiento de ID y votación temporal de logo
  │
  ▼
Centro de caja cruza línea, ID aún no contado → +1
  │
  ▼
SQLite local → MQTT / HTTP (solo 3 campos)
```

### No hacer dobles conteos

La clase `BoxLineCounter` usa asociación temporal uno a uno, posición, velocidad aproximada, similitud de tamaño e intersección, histéresis alrededor de la línea, confirmaciones sucesivas, memoria temporal cuando desaparece una caja y una bandera `counted` persistente por ID. **No cuenta una caja al encontrar varios logos**. Tampoco cuenta por simple aparición; exige haber visto el mismo objeto antes y después de la línea en el sentido correcto. El valor retornado es la **marca más repetida durante su seguimiento**, no necesariamente la detectada en el último fotograma.

Esto disminuye los conteos dobles, **pero NO los elimina matemáticamente**: si dos cajas pegadas se detectan como una sola, si la cámara pierde un objeto, si hay oclusiones o si el track cambia de ID, puede haber errores. Para una garantía industrial más fuerte se puede agregar un sensor fotoeléctrico o encoder de banda que confirme paso, o una segunda cámara, además de evaluar un video real con conteo manual.

## Preparar un detector real de cajas (no entrenar dentro de la Raspberry)

Un detector COCO genérico no tiene por qué entender una caja de exportación de banano: **necesita imágenes y etiquetas de este entorno**. Es muy importante que el dataset contenga *varias cajas pegadas*, diferentes marcas y tamaños, cajas cortadas por bordes, personas, bandas vacías, reflejos, y cajas apiladas en el fondo como negativos. Etiqueta únicamente las cajas que desees contar en la **banda objetivo**, no las apiladas arriba.

### 1. Capturar fotografías para dataset

En la Raspberry Pi, con la aplicación y servicio detenidos:

```bash
python3 capturar_muestras.py --camara 0 --salida dataset_entrada
```

- `ESPACIO`: guardar una imagen **local**.
- `Q`: salir.
- Captura preferentemente **varios cientos** de imágenes representativas. Evita que todos los fotogramas sean casi iguales. Si puedes, captura secuencias reales para evaluar el tracking.

Si ya tienes fotos, cópialas a `dataset_entrada`.

### 2. Dibujar una etiqueta por caja, incluso cuando toquen sus bordes

```bash
python3 etiquetar_cajas.py --imagenes dataset_entrada --etiquetas dataset_etiquetas
```

- Arrastra un rectángulo sobre **cada caja cerrada en la banda**, nunca alrededor de dos cajas juntas.
- `S`: guardar, `N`: siguiente, `U`: deshacer, `Q`: salir.
- Una foto sin cajas debe tener una etiqueta vacía; sirve como negativo.
- Las etiquetas YOLO son texto clase `0` y coordenadas normalizadas; **no se transmiten por MQTT/HTTP**.

### 3. Preparar directorios para entrenar

```bash
python3 preparar_dataset.py --imagenes dataset_entrada --etiquetas dataset_etiquetas --salida dataset_yolo
```

Esta herramienta divide ~80/20 (entrenamiento/validación) y crea `dataset_yolo/dataset.yaml` con `names: {0: caja}`. Para una medición fiable, reserva además un **conjunto de videos independientes** de los usados para entrenar. Si tus imágenes vienen de video, separa por secuencia/turno para no mezclar fotogramas casi idénticos entre entrenamiento y validación.

### 4. Entrenar en un PC adecuado (con GPU recomendada)

**Ejemplo técnico opcional con Ultralytics YOLO11n:**

```bash
# En el PC de entrenamiento, no en la Pi (entorno virtual recomendado)
pip install ultralytics
python - <<'PY'
from ultralytics import YOLO
net = YOLO('yolo11n.pt')
net.train(data='dataset_yolo/dataset.yaml', imgsz=640, epochs=100, batch=16)
trained = YOLO('runs/detect/train/weights/best.pt')
trained.export(format='onnx', imgsz=640, opset=12, nms=False)
PY
```

Copia el `best.onnx` generado a la Raspberry, selecciónalo en la interfaz y elige `cajas_onnx`. **Esta aplicación ejecuta el modelo con ONNX Runtime CPU, sin PyTorch ni Ultralytics en la Pi**. Si el ONNX no es compatible con ONNX Runtime o su salida no coincide con el adaptador, habrá que usar un formato/modelo compatible. El analizador actual soporta salidas para **una clase** tipo YOLOv8/YOLO11 `[1,5,N]` y `[1,N,5]` o detecciones listas `[N,6]` (xyxy+conf+clase); otras arquitecturas requieren adaptador.

**Licencias:** Ultralytics distribuye herramientas y modelos bajo AGPL-3.0 o acuerdo Enterprise. Si TAYULABS lo vende como producto propietario, revisa las condiciones y consigue autorización comercial o utiliza herramientas/modelos con licencia compatible. No se incluye Ultralytics ni ningún peso suyo en este ZIP. Fuente: https://www.ultralytics.com/license

## Validar con un video antes de ponerlo a producir

La actualización trae `evaluar_video.py`: reproduce un video local, muestra cajas e IDs y un conteo simulado, **sin almacenar conteos ni enviar por MQTT/HTTP**. Al disponer del ONNX entrenado:

```bash
python3 evaluar_video.py --video banda_real.mp4 --modelo /ruta/best.onnx --linea 0.62 --direccion positivo
```

Si las cajas superiores se ven en el mismo video, delimita la zona con `--roi X Y W H` (cada valor normalizado entre 0 y 1), por ejemplo `--roi 0.15 0.45 0.75 0.45`, calibrado en el sitio. Puedes ejecutar solo contornos para diagnóstico con `--diagnostico`, pero sus resultados son provisionales. Para producción, contrasta con conteos manuales de cientos de cajas y revisa específicamente cajas juntas, perdidas, cambios de marca y frenadas de la banda. **No se ha realizado todavía esta validación.**

## Contrato de datos — MQTT y HTTP sin imágenes

El JSON **no ha cambiado**:

```json
{
  "fecha": "2026-11-14T20:42:00-05:00",
  "logo_id": "dole",
  "cantidad_cajas": 1
}
```

Una caja sin marca, si habilitas ese modo:

```json
{
  "fecha": "2026-11-14T20:42:02-05:00",
  "logo_id": "sin_identificar",
  "cantidad_cajas": 1
}
```

**Exactamente tres campos**. No se transmiten JPG, vídeo, recortes de cajas, cuadros delimitadores, IDs de seguimiento, configuraciones ni imágenes en base64. El `cliente_id` sigue fuera del payload: topic MQTT o cabecera `X-Cliente-ID` de HTTP.

- **MQTT v5**: topic configurable `clientes/{cliente_id}/banano/conteos`, QoS 1, `retain=false`. ID estable del evento en User Property `evento_id` para deduplicación en backend.
- **HTTP POST**: endpoint configurable con Bearer token; `X-Cliente-ID` e `Idempotency-Key` en cabeceras. Debes deduplicar por esta clave en backend.
- **Offline**: los eventos se mantienen en `~/.local/share/bananavision_pi5/eventos.sqlite3` hasta que sea posible enviarlos.
- Las imágenes de entrenamiento y referencia quedan **en almacenamiento local**. `cajas_experimental` **nunca genera eventos persistentes ni publica a MQTT/HTTP**, solo muestra candidatos e IDs y registra diagnósticos en pantalla/log.

## Modo servicio automático

Después de configurar, cerrar la interfaz y validar el detector:

```bash
python3 servicio.py
# o, si ya instalaste el servicio:
sudo systemctl restart bananavision.service
sudo journalctl -u bananavision -f
```

**No ejecutes la interfaz y el servicio a la vez**: abrirían la cámara dos veces y podrían generar conteos duplicados entre procesos.

## Archivos añadidos a esta versión

- `cajas.py`: detector experimental de contornos, lector ONNX de 1 clase y clasificador ORB por caja.
- `seguimiento_cajas.py`: IDs temporales de cajas, votación de marca y cruce de línea una sola vez por ID.
- `capturar_muestras.py`: captura local de fotogramas para entrenamiento.
- `etiquetar_cajas.py`: anotador visual manual de cajas pegadas para dataset YOLO.
- `preparar_dataset.py`: genera estructura `dataset_yolo`.
- `evaluar_video.py`: simula conteos con video local sin guardar ni enviar eventos.
- `tests/test_cajas.py`: tests de conteo de cajas próximas, doble logo, direcciones, pérdida temporal y metadatos.

El resto de archivos (interfaz, cámara, configuración, SQLite, envíos, pruebas anteriores) sigue incluido y actualizado. No incluye pesos entrenados ni fotografías reales de la empacadora.

## Estado real de calidad

1. Probado por software: motor ORB anterior y nuevo tracker con cajas simultáneas de igual marca en movimiento sintético, sin doble conteo por múltiples logos; contrato JSON estricto y envíos HTTP simulados/reales a receptor local.
2. Probado con tus imágenes estáticas: **el contorno geométrico produce falsos positivos** sobre zonas de banda; por tanto el modo experimental está restringido a diagnóstico.
3. **Pendiente**: entrenar/importar y medir modelo ONNX con un dataset representativo, evaluar el cruce con videos reales de varias cajas juntas y medir velocidad en Raspberry Pi 5.
4. El reconocimiento ORB por marca depende de las referencias cargadas y de la visibilidad real del logo. Marcas visualmente parecidas y logos parcialmente tapados pueden caer en `sin_identificar`.
