import asyncio
import json
import time
from pathlib import Path
from typing import Dict, Set

import yaml
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from starlette.requests import Request
from starlette.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from pymirror_logging import setup_logging, log_exception
from widgets import load_widgets

ROOT = Path(__file__).parent
CONFIG_FILE = ROOT / "config.yaml"

DEFAULT_CONFIG = {
    "server": {"host": "0.0.0.0", "port": 5000},
    "layout": {"widgets": ["bgslideshow", "clock", "weather", "ical"]},
    "widgets": {
        "bgslideshow": {"dir": "static/images", "refresh": 10, "shuffle": True, "darken": 0.25, "blur": 0, "position": "fullscreen_below"},
        "clock": {"refresh": 1, "position": "top_left"},
        "weather": {"refresh": 600, "lat": 52.52, "lon": 13.405, "days": 4, "position": "top_right"},
        "ical": {"url": "", "tz": "Europe/Berlin", "lookahead_hours": 336, "include_started": True, "max_events": 10, "show_location": False, "position": "middle_center"}
    },
}

def load_config():
    if CONFIG_FILE.exists():
        with CONFIG_FILE.open("r", encoding="utf-8") as f:
            user_cfg = yaml.safe_load(f) or {}
    else:
        user_cfg = {}
    cfg = DEFAULT_CONFIG.copy()
    for k, v in user_cfg.items():
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            merged = cfg[k].copy()
            merged.update(v)
            cfg[k] = merged
        else:
            cfg[k] = v
    return cfg

app = FastAPI()
log = setup_logging()

app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")

cfg = load_config()
WIDGETS = load_widgets(cfg)
CLIENTS: Set[WebSocket] = set()

async def broadcast(message: dict):
    dead = []
    data = json.dumps(message)
    for ws in list(CLIENTS):
        try:
            await ws.send_text(data)
        except Exception:
            dead.append(ws)
    for ws in dead:
        CLIENTS.discard(ws)

@app.middleware("http")
async def log_requests(request: Request, call_next):
    try:
        response = await call_next(request)
        return response
    except Exception:
        log_exception(log, f"Unhandled HTTP error: {request.method} {request.url}")
        raise

async def updater_loop():
    while True:
        now = time.time()
        for w in WIDGETS.values():
            if w.next_update <= now:
                try:
                    await w.update()
                    html = await w.render()
                    await broadcast({"type": "update", "widget": w.id, "html": html})
                except Exception as e:
                    log_exception(log, f"Widget {w.id} update failed")
                    err_html = (
                        f"<div class='card error'><div class='title'>{w.name}</div>"
                        f"<div class='sub'>Fehler: {e}</div></div>"
                    )
                    await broadcast({"type": "update", "widget": w.id, "html": err_html})
                finally:
                    w.schedule_next()
        await asyncio.sleep(0.5)

@app.on_event("startup")
async def on_start():
    log.info("PyMirror startup")
    for w in WIDGETS.values():
        try:
            await w.update()
        except Exception:
            log_exception(log, f"Widget {w.id} initial update failed")
        w.schedule_next(initial=True)
    asyncio.create_task(updater_loop())

@app.get("/")
def index():
    return FileResponse(str(ROOT / "static" / "index.html"))

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.get("/api/logs/tail")
def logs_tail(n: int = 200):
    log_file = ROOT / "logs" / "pymirror.log"
    try:
        txt = log_file.read_text(encoding="utf-8", errors="ignore")
        lines = txt.splitlines()[-max(1, min(int(n), 5000)):]

        return PlainTextResponse("\n".join(lines))
    except FileNotFoundError:
        return PlainTextResponse("(no log yet)")

@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    CLIENTS.add(ws)
    log.info("WS connected from %s", getattr(ws.client, "host", "?"))

    def widget_position(wid: str) -> str:
        return cfg.get("widgets", {}).get(wid, {}).get("position", "middle_center")

    order = cfg.get("layout", {}).get("widgets", list(WIDGETS.keys()))
    positions = {wid: widget_position(wid) for wid in order if wid in WIDGETS}

    initial = []
    for wid in order:
        w = WIDGETS.get(wid)
        if not w:
            continue
        try:
            html = await w.render()
        except Exception as e:
            html = (
                f"<div class='card error'><div class='title'>{w.name}</div>"
                f"<div class='sub'>Fehler: {e}</div></div>"
            )
        initial.append({"widget": wid, "html": html})

    await ws.send_text(json.dumps({
        "type": "init",
        "order": order,
        "widgets": initial,
        "positions": positions,
    }))

    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        log.info("WS disconnected from %s", getattr(ws.client, "host", "?"))
        CLIENTS.discard(ws)
    except Exception:
        log_exception(log, "Unhandled WS error")
        CLIENTS.discard(ws)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host=cfg["server"]["host"], port=cfg["server"]["port"], reload=False)