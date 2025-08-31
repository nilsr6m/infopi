import platform, time
import psutil
from .base import BaseWidget

def _uptime_hours() -> int:
    bt = psutil.boot_time()
    return int((time.time() - bt) // 3600)

def _temperature_c():
    try:
        temps = psutil.sensors_temperatures()
        for key in ("cpu-thermal", "cpu_thermal", "coretemp"):
            if key in temps and temps[key]:
                return round(temps[key][0].current)
    except Exception:
        pass
    return None

class Widget(BaseWidget):
    id = "sysinfo"
    name = "System"
    default_refresh = 3

    async def update(self):
        cpu = int(psutil.cpu_percent(interval=0.0))
        ram = int(psutil.virtual_memory().percent)
        info = f"{platform.system()} {platform.release()} • {platform.machine()} • Uptime {_uptime_hours()}h"
        temp = _temperature_c()
        temp_html = f" • CPU {temp}C" if temp is not None else ""
        self._html_cache = f"""
        <div class="card glass">
          <div class="title">{self.name}</div>
          <div class="row"><div>CPU:</div><div class="value">{cpu}%</div></div>
          <div class="row"><div>RAM:</div><div class="value">{ram}%</div></div>
          <div class="sub">{info}{temp_html}</div>
        </div>
        """