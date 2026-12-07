# BananaVision 2.7 — Motor híbrido ONNX + logos (Raspberry Pi 5)

## Qué hace

- El ONNX existente detecta **cajas físicas** (rectángulo **verde**) aunque no tengan marca.
- Las fotografías de logos registradas en **Logos y referencias** siguen utilizándose (no hay que volver a cargarlas ni entrenarlas). Primero se comparan contra el recorte original de cada caja detectada.
- Además, el motor ORB examina periódicamente la **zona ROI completa**. Si localiza un logo que no está dentro de ninguna caja ONNX, puede crear una **detección de apoyo** (rectángulo **naranja** alrededor del logo). Es una **hipótesis**, no la detección física de los bordes de la caja.
- Si ONNX y ORB encuentran la misma caja, la fusión produce **una única detección física**. El seguidor intenta conservar el mismo ID si alterna caja ONNX → logo → caja ONNX; el conteo sucede una vez por ID cuando cruza la línea.
- Las cajas ONNX sin marca pueden contabilizarse como `sin_identificar` si la casilla correspondiente está activa. El rescate por logo solo devuelve logos reconocidos.

> **Límite técnico fundamental:** con dos cajas pegadas o una caja con el mismo logo en varias caras, el logo por sí solo no garantiza delimitar cada caja. El seguimiento reduce repeticiones, pero **no garantiza ausencia total de dobles conteos o subconteos** si ONNX pierde las cajas. Valida primero con vídeos reales de la banda, en modo LOCAL. Para conteo industrial exigente, conviene detector ONNX especializado y, si se requiere, sensor de paso independiente.

## Cambiar a híbrido

1. Cierra el programa anterior (y el servicio si lo ejecutas mediante systemd).
2. Extrae **todo** el ZIP de BananaVision 2.7 sobre `bananavision_python_pi5`, reemplazando archivos. No elimines `~/.local/share/bananavision_pi5/` (marcas, tokens, SQLite, ajustes).
3. Si ya usabas BananaVision 2.6.1 y su ONNX Runtime funciona, inicia con `./iniciar.sh`; en una instalación nueva ejecuta antes `./instalar_raspberry.sh`.
4. Ve a **Cliente / MQTT / HTTP → Motor de detección**: escoge `hibrido`.
5. **Modelo ONNX de cajas**: conserva la misma ruta `.onnx` utilizada en `cajas_onnx`. El híbrido **no sustituye** al ONNX: lo complementa.
6. **Buscar logos cada N análisis**: comienza con `2` (usar `1` si el logo cambia de posición rápidamente y el FPS lo permite; usar `3` si la CPU está muy cargada).
7. **En híbrido permitir conteo mediante logo si ONNX no encuentra caja**: actívala para permitir rescate por logo; desactívala para visualizar y asociar logos sin producir candidatos independientes.
8. Deja **Contar cajas sin marca como sin_identificar** si quieres registrar cajas ONNX que no tengan logo reconocible.
9. Pon **Canal = local**, guarda y reinicia la cámara.

### Resultado esperado

| Recuadro | Significado | ¿Puede contar? |
|---|---|---|
| Verde `CAJA ONNX / dole` | La IA detectó caja física y se identificó el logo | Sí, si cruza la línea |
| Verde `CAJA ONNX / MARCA NO IDENTIFICADA` | La IA detectó caja pero no la marca | Sí, **solo** con `Contar cajas sin marca` activado |
| Naranja `LOGO APOYO / dole` | Se vio el logo sin caja física ONNX | Sí, **experimental**, si `rescate por logo` activado y cruza con seguimiento |
| No hay recuadro | No hay detección | No |

**IMPORTANTE:** reconocer logos o cajas no basta para contar. Se requieren dos lados de la línea, dirección correcta y suficientes detecciones. **No** cuenta una caja por el simple hecho de estar quieta delante de la cámara.

### Validar sin enviar nada

Con un archivo `banda.mp4` y un ONNX instalado:

```bash
.venv/bin/python evaluar_video.py --video banda.mp4 --modelo /ruta/al/modelo.onnx --hibrido --logo-cada 2 --orientacion vertical --direccion positivo --linea 0.62
```

Puedes ejecutar el mismo comando con `--sin-ventana` para la consola. La evaluación de vídeo no crea eventos ni envía MQTT/HTTP.

Las pruebas sintéticas comprueban fusión, cajas iguales juntas, fallos intermitentes de ONNX, rescate y payload. **No sustituyen** la prueba física de precisión de conteo ni de FPS en Raspberry Pi 5.

### Datos enviados (sin cambios)

```json
{"fecha":"2026-11-15T09:00:00-05:00","logo_id":"dole","cantidad_cajas":1}
```

Solo estos tres campos salen por MQTT/HTTP. No salen fotos, vídeo, recortes, color, geometría, ni archivos ONNX. Las credenciales siguen almacenadas en el archivo local de configuración.

### Diagnóstico

- Si funciona `logos` pero ONNX no detecta esa caja, en híbrido debería salir un recuadro **naranja** (si el logo global encuentra suficiente detalle).
- Si salen cuadros verdes sin marca, toma nuevas referencias nítidas del logo desde la cámara y comprueba ROI, iluminación y posición.
- Si `IA FPS` baja mucho, usa `Buscar logos cada N análisis = 3` o limita la ROI a la banda de salida. El motor híbrido ejecuta más trabajo que ONNX solo.
- Si el mismo cartón parece contarse dos veces, conserva un vídeo de la cámara y prueba a desactivar el rescate por logo; puede haber perdido asociación entre ONNX y ORB.
