#!/usr/bin/env bash
# Instala un servicio systemd persistente para el usuario actual.
set -euo pipefail
base="$(cd "$(dirname "$0")" && pwd)"
usuario="$(id -un)"
if [[ "$usuario" == root ]]; then
  echo 'Ejecuta este script como tu usuario normal (no root).' >&2
  exit 1
fi
if ! id -nG "$usuario" | grep -qw video; then
  echo "AVISO: usuario $usuario no pertenece al grupo video. Ejecuta: sudo usermod -aG video '$usuario' y reinicia la sesión."
fi
if [[ ! -x "$base/.venv/bin/python" ]]; then
  echo 'Falta .venv: ejecuta primero ./instalar_raspberry.sh' >&2
  exit 1
fi
sudo tee /etc/systemd/system/bananavision.service >/dev/null <<EOF
[Unit]
Description=BananaVision - Conteo de cajas de banano con Raspberry Pi 5
After=network.target

[Service]
Type=simple
User=$usuario
WorkingDirectory=$base
ExecStart=$base/.venv/bin/python $base/servicio.py
Restart=on-failure
RestartSec=5
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now bananavision.service
echo 'Servicio habilitado; revisa: sudo systemctl status bananavision.service'
echo 'Logs: sudo journalctl -u bananavision -f'
