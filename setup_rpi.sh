#!/usr/bin/env bash
set -euo pipefail

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
say() { echo -e "${GREEN}==>${NC} $*"; }
warn() { echo -e "${YELLOW}!!${NC} $*"; }
die() { echo -e "${RED}xx${NC} $*"; exit 1; }

cd "$(dirname "$0")"
REPO_DIR="$(pwd)"
USER_NAME="$(id -un)"
HOME_DIR="$(getent passwd "$USER_NAME" | cut -d: -f6)"

say "Linking repo to $HOME_DIR/PyMirror-MM-Starter2"
ln -snf "$REPO_DIR" "$HOME_DIR/PyMirror-MM-Starter2"

say "Installing system packages (python3-venv, pip, chromium)..."
sudo apt-get update -y
sudo apt-get install -y python3-venv python3-pip git chromium-browser || sudo apt-get install -y python3-venv python3-pip git chromium

say "Creating virtual environment ..."
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
say "Installing Python requirements ..."
pip install -r requirements.txt

say "Installing systemd services ..."
UNIT_DIR="/etc/systemd/system"
sudo install -m 0644 services/pymirror@.service "$UNIT_DIR/pymirror@.service"
sudo install -m 0644 services/pymirror-browser@.service "$UNIT_DIR/pymirror-browser@.service"

sudo systemctl daemon-reload
say "Enabling backend service for user ${USER_NAME}"
sudo systemctl enable "pymirror@${USER_NAME}"
sudo systemctl start "pymirror@${USER_NAME}"

# Enable kiosk if X is present (Desktop)
if systemctl list-units --type=target | grep -q graphical.target; then
  warn "Detected graphical.target. Enabling kiosk browser service."
  sudo systemctl enable "pymirror-browser@${USER_NAME}"
  sudo systemctl start "pymirror-browser@${USER_NAME}"
else
  warn "No desktop session detected. Skipping kiosk. Access via http://<raspi-ip>:5000"
fi

say "All set ✅"
echo "Check status with:"
echo "  sudo systemctl status pymirror@${USER_NAME}"
echo "  sudo systemctl status pymirror-browser@${USER_NAME}   # if enabled"