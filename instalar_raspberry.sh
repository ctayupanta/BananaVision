#!/usr/bin/env bash
set -euo pipefail
if [[ "$(uname -s)" != "Linux" ]]; then
  echo 'Usa Raspberry Pi OS Desktop/Linux para la instalación.' >&2
  exit 1
fi
if [[ "$(uname -m)" != "aarch64" ]]; then
  echo "ONNX Runtime para este instalador requiere Raspberry Pi OS 64 bits (aarch64). Arquitectura actual: $(uname -m)" >&2
  exit 1
fi
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip python3-tk python3-opencv python3-numpy python3-pil python3-pil.imagetk python3-requests python3-paho-mqtt v4l-utils
# El sistema Raspberry Pi OS protege sus paquetes Python (PEP 668).
# Un venv con acceso a OpenCV del sistema evita reemplazar cv2 con pip.
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install 'numpy<2' 'onnxruntime>=1.20,<2'
.venv/bin/python - <<'PY'
import cv2, tkinter, numpy, PIL.ImageTk, requests, onnxruntime
try:
 import paho.mqtt.client as mqtt
 print('MQTT:',mqtt.__file__)
except Exception as exc:
 print('ATENCIÓN: falta paho-mqtt:',exc)
 raise
print('OpenCV:',cv2.__version__)
print('ONNX Runtime:',onnxruntime.__version__)
print('ONNX CPU:',onnxruntime.get_available_providers())
print('Instalado. Ejecuta: ./iniciar.sh')
PY
