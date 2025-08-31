# widgets/weather.py
import httpx, datetime as dt, html, re, math
from collections import defaultdict, Counter
from .base import BaseWidget

def _emoji_for(code: int) -> str:
    if code == 800: return "☀️"
    if code == 801: return "🌤️"
    if code in (802, 803): return "⛅"
    if code == 804: return "☁️"
    if 200 <= code <= 232: return "⛈️"
    if 300 <= code <= 321: return "🌦️"
    if 500 <= code <= 531: return "🌧️"
    if 600 <= code <= 622: return "❄️"
    if 700 <= code <= 781: return "🌫️"
    return "❔"

def _weekday_short(d: dt.date) -> str:
    return d.strftime("%a")

class Widget(BaseWidget):
    id = "weather"
    name = "Wetter"
    default_refresh = 600

    def __init__(self, config=None):
        super().__init__(config or {})
        self._geo_done = False
        self._geo_err  = None
        self._lat = None
        self._lon = None
        self._label = None
        self._use_owm_icons = (str(self.config.get("icons", "emoji")).lower() == "owm")

    async def _resolve_location(self, api_key: str):
        """Bestimme Koordinaten aus zip/place (oder nutze lat/lon)."""
        if self._geo_done:
            return

        # 1) explizite lat/lon schlagen alles
        if "lat" in self.config and "lon" in self.config:
            try:
                self._lat = float(self.config["lat"])
                self._lon = float(self.config["lon"])
                self._label = self.config.get("label") or ""
                self._geo_done = True
                return
            except Exception:
                pass

        country = (self.config.get("country") or "DE").upper()
        zip_cfg = (self.config.get("zip") or "").strip()
        place = (self.config.get("place") or "").strip()

        try:
            async with httpx.AsyncClient(timeout=8.0) as c:
                # 2) ZIP Geocoding (zuverlässig für deutsche PLZ)
                if zip_cfg:
                    url = "https://api.openweathermap.org/geo/1.0/zip"
                    params = {"zip": zip_cfg, "appid": api_key}
                    r = await c.get(url, params=params)
                    if r.status_code == 200:
                        res = r.json()
                        self._lat = float(res["lat"]); self._lon = float(res["lon"])
                        name = res.get("name") or zip_cfg
                        self._label = f"{name} ({country})"
                        self._geo_done = True
                        return
                    else:
                        self._geo_err = f"ZIP-Geocoding {r.status_code}"
                # 3) Direct Geocoding (q=stadt,land)
                if place:
                    # Entferne PLZ aus place, falls der Nutzer sie doch mitgeschrieben hat
                    cleaned = re.sub(r"\b\d{4,6}\b", "", place).replace("  ", " ").strip()
                    url = "https://api.openweathermap.org/geo/1.0/direct"
                    params = {"q": cleaned, "limit": 1, "appid": api_key}
                    r = await c.get(url, params=params)
                    if r.status_code == 200 and r.json():
                        it = r.json()[0]
                        self._lat = float(it["lat"]); self._lon = float(it["lon"])
                        city = it.get("name") or cleaned
                        st = it.get("state") or ""
                        cc = it.get("country") or ""
                        self._label = f"{city}" + (f", {st}" if st else "") + (f" ({cc})" if cc else "")
                    else:
                        self._geo_err = "Ort nicht gefunden"
        except Exception as e:
            self._geo_err = str(e)

        # 4) Fallback – wenn nichts ging
        if self._lat is None or self._lon is None:
            try:
                self._lat = float(self.config.get("lat", 52.52))
                self._lon = float(self.config.get("lon", 13.405))
            except Exception:
                self._lat, self._lon = 52.52, 13.405
            self._label = self._label or (self.config.get("label") or "")
        self._geo_done = True

    async def update(self):
        api_key = (self.config.get("api_key") or "").strip()
        if not api_key:
            self._html_cache = f"""
            <div class="card glass error">
              <div class="title">{self.name}</div>
              <div class="sub">Bitte widgets.weather.api_key in der config.yaml setzen.</div>
            </div>"""
            return

        await self._resolve_location(api_key)
        lat, lon = float(self._lat), float(self._lon)
        days = int(self.config.get("days", 6))  # inkl. heute; anzeigen ab morgen

        # ---- Aktuell
        wurl = "https://api.openweathermap.org/data/2.5/weather"
        wparams = {"lat": lat, "lon": lon, "appid": api_key, "units": "metric", "lang": "de"}
        # ---- 5-Tage / 3-Stunden Forecast
        furl = "https://api.openweathermap.org/data/2.5/forecast"
        fparams = {"lat": lat, "lon": lon, "appid": api_key, "units": "metric", "lang": "de"}

        try:
            async with httpx.AsyncClient(timeout=10.0) as c:
                rc = await c.get(wurl, params=wparams)
                rf = await c.get(furl, params=fparams)
                rc.raise_for_status(); rf.raise_for_status()
                cur = rc.json()
                fore = rf.json()
        except Exception as e:
            msg = str(e)
            if "401" in msg or "invalid" in msg.lower() or "key" in msg.lower():
                msg = "API-Fehler (Key/Plan prüfen)"
            self._html_cache = f"""
            <div class="card glass error">
              <div class="title">{self.name}</div>
              <div class="sub">{html.escape(msg)}</div>
              {f"<div class='sub'>Geocoding: {html.escape(self._geo_err)}</div>" if self._geo_err else ""}
            </div>"""
            return

        # Zeitzone der Stadt (Sekundenoffset zu UTC)
        tz_off = int(fore.get("city", {}).get("timezone", 0))

        # ---- Aktuelle Werte
        temp_txt = "—"; desc = "—"; now_icon_html = ""
        t = cur.get("main", {}).get("temp")
        if isinstance(t, (int, float)): temp_txt = f"{round(t)}°C"
        w0 = (cur.get("weather") or [{}])[0]
        code_now = int(w0.get("id", -1)) if w0.get("id") is not None else -1
        desc = w0.get("description") or desc
        if self._use_owm_icons and w0.get("icon"):
            now_icon_html = f"<img class='owm-icon' alt='' src='https://openweathermap.org/img/wn/{w0['icon']}@2x.png'/>"
        else:
            now_icon_html = f"<span class='wicon-now'>{_emoji_for(code_now)}</span>"

        # ---- Forecast je Tag aggregieren (ab morgen)
        by_day = defaultdict(lambda: {"tmin": math.inf, "tmax": -math.inf, "codes": [], "icon": None})
        for it in (fore.get("list") or []):
            ts = int(it.get("dt", 0))
            local = dt.datetime.utcfromtimestamp(ts + tz_off)
            day = local.date()
            # min/max
            main = it.get("main", {}) or {}
            tmin = main.get("temp_min"); tmax = main.get("temp_max")
            if isinstance(tmin, (int, float)):
                by_day[day]["tmin"] = min(by_day[day]["tmin"], tmin)
            if isinstance(tmax, (int, float)):
                by_day[day]["tmax"] = max(by_day[day]["tmax"], tmax)
            # codes
            w = (it.get("weather") or [{}])[0]
            code = int(w.get("id", -1)) if w.get("id") is not None else -1
            by_day[day]["codes"].append(code)
            # merke Icon um die Mittagszeit (12:00 ± 3h) als repräsentativ
            hour = local.hour
            if 9 <= hour <= 15 and self._use_owm_icons and not by_day[day]["icon"]:
                ic = w.get("icon")
                if ic: by_day[day]["icon"] = ic

        # sortiere Tage, filtere: ab morgen
        today = dt.datetime.utcfromtimestamp(dt.datetime.utcnow().timestamp() + tz_off).date()
        days_sorted = [d for d in sorted(by_day.keys()) if d > today]
        days_sorted = days_sorted[:max(0, days - 1)]

        if not days_sorted:
            forecast_html = "<div class='sub'>Keine Daten</div>"
        else:
            th = []
            icons = []
            temps = []
            for d in days_sorted:
                agg = by_day[d]
                tmin = agg["tmin"]; tmax = agg["tmax"]
                # repräsentativer Code = häufigster
                if agg["codes"]:
                    rep = Counter(agg["codes"]).most_common(1)[0][0]
                else:
                    rep = -1
                th.append(f"<th>{_weekday_short(d)}</th>")
                if self._use_owm_icons and agg.get("icon"):
                    icons.append(f"<td class='icon'><img class='owm-icon' alt='' src='https://openweathermap.org/img/wn/{agg['icon']}@2x.png'/></td>")
                else:
                    icons.append(f"<td class='icon'>{_emoji_for(rep)}</td>")
                if tmin is math.inf or tmax is -math.inf:
                    temps.append("<td class='temp'>—</td>")
                else:
                    temps.append(f"<td class='temp'>{round(tmin)}°C / {round(tmax)}°C</td>")
            forecast_html = f"""
            <table class="forecast-table">
              <thead><tr>{''.join(th)}</tr></thead>
              <tbody>
                <tr class="icons">{''.join(icons)}</tr>
                <tr class="temps">{''.join(temps)}</tr>
              </tbody>
            </table>
            """

        loc = html.escape(self._label or f"{lat:.4f}, {lon:.4f}")
        self._html_cache = f"""
        <div class="card glass">
          <div class="title">{self.name}</div>
          <div class="value">{temp_txt} {now_icon_html}</div>
          <div class="sub">{html.escape(desc)}</div>
          <div class="sub loc">für {loc}</div>
          {forecast_html}
        </div>
        """
