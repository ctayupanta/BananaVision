# Instalación en Raspberry Pi 5

## Requisitos

- Raspberry Pi 5, Raspberry Pi OS Desktop de 64 bits (`uname -m` debe indicar `aarch64`).
- Cámara USB UVC y, para pantalla táctil, escritorio gráfico operativo.
- Conexión a internet durante la instalación inicial de paquetes.
- Recomendado: fuente estable, almacenamiento suficiente, gabinete ventilado y protección de cámara contra polvo.

## Instalación limpia

```bash
sudo apt update
# En la carpeta del repositorio
chmod +x instalar_raspberry.sh iniciar.sh
./instalar_raspberry.sh
./iniciar.sh
```

`./instalar_raspberry.sh` instala OpenCV, Pillow, Tkinter, Requests, Paho MQTT, V4L2 y ONNX Runtime. Crea `.venv/` local sin modificar tu Python global.

## Actualización desde versiones 2.7v

1. Detén el programa y, si estuviera activo, el servicio: `sudo systemctl stop bananavision.service`.
2. Guarda una copia de seguridad de `~/.local/share/bananavision_pi5/` **solo fuera del repositorio público**.
3. Actualiza el código y ejecuta `./iniciar.sh`. Si cambia el entorno, ejecuta antes `./instalar_raspberry.sh`.
4. No inicies simultáneamente `servicio.py` y la aplicación: compiten por la misma cámara y el mismo conteo.

La configuración y el historial permanecen en `~/.local/share/bananavision_pi5/` (o en la ruta indicada por `BANANAVISION_DATA`). Esta carpeta **nunca debe subirse a GitHub**.

## Probar sin cámara

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Algunas pruebas de la interfaz requieren una sesión gráfica (o `xvfb-run`).

## Ejecutar al iniciar la Raspberry (opcional y avanzado)

El repositorio incluye un servicio `systemd` de **conteo en segundo plano**, independiente de la interfaz táctil:

```bash
./instalar_servicio.sh
sudo systemctl status bananavision.service
```

Esto **no configura el inicio automático de la pantalla táctil**. Evita tener ambos procesos activos a la vez. Para detenerlo:

```bash
sudo systemctl disable --now bananavision.service
```

## Solución de problemas

- **El instalador rechaza el sistema:** verifica `uname -m`. Se requiere `aarch64`.
- **No abre la cámara:** revisa que otra aplicación no la esté usando; comprueba `/dev/video*` y la pertenencia del usuario al grupo `video`.
- **Fallo ONNX:** usa la comprobación `./.venv/bin/python verificar_modelo.py`. Los modelos externos varían en formato y salida.
- **Pocos FPS:** reduce la zona ROI, selecciona 1280×720 y mide FPS de análisis, no solo FPS de pantalla. El modelo ONNX puede dominar el tiempo.
- **Error de ventana:** ejecuta desde Raspberry Pi OS con escritorio, no desde una sesión SSH sin pantalla configurada.

Ver además [historial de versiones](HISTORIAL_VERSIONES.md).
