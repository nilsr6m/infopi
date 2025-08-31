# PyMirror MM-Starter (Windows, Linux, Raspberry Pi)

MagicMirror-ähnliches Layout mit FastAPI + WebSocket, Glas-HUD über Vollbild-
Hintergrund-Diashow, Wetter (Open‑Meteo) & iCal-Agenda. Inklusive Logging.

## Start
Linux/Raspberry Pi:
```bash
cd PyMirror-MM-Starter
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 5000
```
Windows (PowerShell):
```powershell
cd .\PyMirror-MM-Starter
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 5000
```

## Konfiguration
- `config.yaml`: Positionen pro Widget (top_left, top_right, middle_center, …).
- Bilder in `static/images/` ablegen.
- iCal-URL in `widgets.ical.url` eintragen.

## Logging
- Datei: `logs/pymirror.log`
- Browser: `/api/logs/tail?n=300`

Viel Spaß!
---

## Raspberry Pi: Auto‑Start + Kiosk

### 1) Voraussetzungen
- Raspberry Pi OS (Lite oder Desktop)
- Python 3.9+
- Internetzugang

### 2) Installation (im Terminal)
```bash
git clone <YOUR_GITHUB_URL>.git
cd PyMirror-MM-Starter2
./setup_rpi.sh
```

### 3) Services verwalten
```bash
# Backend
sudo systemctl status pymirror@$(id -un)
sudo systemctl restart pymirror@$(id -un)

# Browser-Kiosk (nur Desktop)
sudo systemctl status pymirror-browser@$(id -un)
sudo systemctl restart pymirror-browser@$(id -un)
```

### 4) Ohne Desktop
Öffne die Oberfläche im Netzwerk-Browser: `http://<raspi-ip>:5000`

### 5) Optional: LXDE-Autostart (statt systemd-kiosk)
Kopiere `lxde-autostart` nach `~/.config/lxsession/LXDE-pi/autostart` und starte neu.