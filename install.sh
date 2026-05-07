#!/usr/bin/env bash
# Installs the power-monitor service on a Raspberry Pi running systemd.
# Must be run as root (or via sudo).
set -euo pipefail

INSTALL_DIR="/opt/power-monitor"
CONFIG_DIR="/etc/power-monitor"
STATE_DIR="/var/lib/power-monitor"
SERVICE_NAME="power-monitor"

if [[ $EUID -ne 0 ]]; then
    echo "ERROR: run this script as root (sudo ./install.sh)"
    exit 1
fi

echo "Creating directories..."
mkdir -p "$INSTALL_DIR" "$CONFIG_DIR" "$STATE_DIR"

echo "Copying power_monitor.py..."
cp power_monitor.py "$INSTALL_DIR/"
chmod 755 "$INSTALL_DIR/power_monitor.py"

if [[ ! -f "$CONFIG_DIR/config.json" ]]; then
    echo "Copying example config to $CONFIG_DIR/config.json"
    cp config.example.json "$CONFIG_DIR/config.json"
    echo ""
    echo "ACTION REQUIRED: edit $CONFIG_DIR/config.json with your SMTP credentials"
    echo "before starting the service."
    echo ""
else
    echo "Config already exists at $CONFIG_DIR/config.json — not overwriting."
fi

echo "Installing systemd unit..."
cp power-monitor.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable "$SERVICE_NAME"

echo ""
echo "Installation complete."
echo "  Start the service : sudo systemctl start $SERVICE_NAME"
echo "  Check status      : sudo systemctl status $SERVICE_NAME"
echo "  Follow logs       : sudo journalctl -fu $SERVICE_NAME"
