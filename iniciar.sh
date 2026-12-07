#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then
  echo 'Falta entorno de BananaVision. Ejecuta primero: ./instalar_raspberry.sh' >&2
  exit 1
fi
exec .venv/bin/python main.py "$@"
