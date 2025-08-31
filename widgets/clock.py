# widgets/clock.py
import datetime as _dt
from .base import BaseWidget

def _css_size(v, fallback):
    # Erlaube Zahl (px) oder freie CSS-Größe (z.B. "6vw", "clamp(28px,6vw,72px)")
    if v is None:
        return fallback
    if isinstance(v, (int, float)):
        return f"{int(v)}px"
    return str(v)

def _to_strftime(fmt: str) -> str:
    # Akzeptiert auch Moment-Style ("HH:mm:ss") und mappt auf strftime
    if "%" in fmt:
        return fmt
    m = fmt
    repl = {
        "HH": "%H", "hh": "%I",
        "mm": "%M", "ss": "%S",
        "A": "%p",  "a": "%p",
        "dddd": "%A", "ddd": "%a",
        "DD": "%d", "MM": "%m", "YYYY": "%Y"
    }
    for k, v in repl.items():
        m = m.replace(k, v)
    return m

class Widget(BaseWidget):
    id = "clock"
    name = "Uhrzeit"
    default_refresh = 1

    def __init__(self, config=None):
        super().__init__(config or {})
        # Refresh automatisch an Sekunden-Anzeige koppeln (falls gesetzt)
        if "show_seconds" in self.config:
            self.refresh = 1 if self.config.get("show_seconds", True) else 5

    async def update(self):
        cfg = self.config

        # ---- Zeitformat ----
        hour12 = bool(cfg.get("hour12", False))
        show_seconds = bool(cfg.get("show_seconds", True))
        tfmt = cfg.get("time_format")  # z.B. "%H:%M:%S" oder "HH:mm"
        if not tfmt:
            tfmt = "%I:%M:%S %p" if hour12 else "%H:%M:%S"
            if not show_seconds:
                tfmt = tfmt.replace(":%S", "")
        tfmt = _to_strftime(tfmt)

        # ---- Datum ----
        date_fmt = cfg.get("date_format", "%A, %d.%m.%Y")  # "" oder None -> kein Datum
        show_date = bool(date_fmt)
        if show_date:
            date_fmt = _to_strftime(date_fmt)
        uppercase_date = bool(cfg.get("uppercase_date", False))

        # ---- Darstellung ----
        align = (cfg.get("align", "left") or "left").lower()
        if align not in ("left", "center", "right"):
            align = "left"

        title = cfg.get("title", self.name)
        show_title = title not in (None, "")

        time_size = _css_size(cfg.get("time_size"), "clamp(32px, 6vw, 72px)")
        date_size = _css_size(cfg.get("date_size"), "14px")
        bold_time = bool(cfg.get("bold_time", True))
        shadow = bool(cfg.get("shadow", True))

        # ---- Werte erzeugen ----
        now = _dt.datetime.now()
        t = now.strftime(tfmt)
        d = now.strftime(date_fmt) if show_date else ""
        if uppercase_date and d:
            d = d.upper()

        # ---- Styles ----
        sh_time = "text-shadow: 0 3px 12px rgba(0,0,0,.6);" if shadow else ""
        sh_date = "text-shadow: 0 2px 8px rgba(0,0,0,.6);" if shadow else ""
        fw = "800" if bold_time else "600"

        self._html_cache = f"""
        <div class="card glass" style="text-align:{align};">
          {f'<div class="title">{title}</div>' if show_title else ''}
          <div class="value" style="font-size:{time_size}; font-weight:{fw}; line-height:1.1; {sh_time}">{t}</div>
          {f'<div class="sub" style="font-size:{date_size}; margin-top:6px; {sh_date}">{d}</div>' if show_date else ''}
        </div>
        """
