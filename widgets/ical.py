# widgets/ical.py
from __future__ import annotations
import datetime as dt, time, math, html
from zoneinfo import ZoneInfo
from typing import List, Optional
import httpx
from dateutil.rrule import rrulestr, rruleset
from icalendar import Calendar, Event
from .base import BaseWidget

WEEKDAY_SHORT = ["Mo","Di","Mi","Do","Fr","Sa","So"]

def _to_aware(x, tz: ZoneInfo) -> dt.datetime:
    if isinstance(x, dt.date) and not isinstance(x, dt.datetime):
        return dt.datetime.combine(x, dt.time(0, 0), tzinfo=tz)
    if isinstance(x, dt.datetime):
        return x.replace(tzinfo=tz) if x.tzinfo is None else x.astimezone(tz)
    return dt.datetime.now(tz)

def _chip_day(d: dt.date) -> str:
    return f"{WEEKDAY_SHORT[d.weekday()]} {d:%d.%m.}"

def _time_label(start: dt.datetime, end: Optional[dt.datetime], all_day: bool) -> str:
    if all_day: return "ganztägig"
    if end and start.date() == end.date(): return f"{start:%H:%M}–{end:%H:%M}"
    if end: return f"{start:%d.%m. %H:%M} → {end:%d.%m. %H:%M}"
    return f"{start:%H:%M}"

class Widget(BaseWidget):
    id = "ical"
    name = "Kalender"
    default_refresh = 8  # wird von rotate_seconds ggf. überschrieben

    def __init__(self, config=None):
        super().__init__(config or {})
        self._last_fetch = 0.0
        self._flat: List[tuple] = []  # (start, end, title, location, all_day)
        self._page = 0

    async def _fetch_flat(self):
        cfg = self.config
        url = (cfg.get("url") or "").strip()
        tz = ZoneInfo(cfg.get("tz", "Europe/Berlin"))
        lookahead_hours = int(cfg.get("lookahead_hours", 336))
        include_started = bool(cfg.get("include_started", True))
        max_events = int(cfg.get("max_events", 300))
        if not url:
            self._flat = []
            self._last_fetch = time.time()
            return

        now = dt.datetime.now(tz)
        win_start = now - dt.timedelta(days=1) if include_started else now
        win_end = now + dt.timedelta(hours=lookahead_hours)

        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(url)
            r.raise_for_status()
            raw = r.content

        cal = Calendar.from_ical(raw)
        items: List[tuple] = []

        for comp in cal.walk("VEVENT"):
            assert isinstance(comp, Event)
            ds = comp.get("dtstart")
            if not ds: continue
            start_raw = ds.dt
            end_raw = (comp.get("dtend").dt if comp.get("dtend") else None)

            all_day = isinstance(start_raw, dt.date) and not isinstance(start_raw, dt.datetime)
            start = _to_aware(start_raw, tz)
            if end_raw is not None:
                end = _to_aware(end_raw, tz)
                if all_day: end = end - dt.timedelta(seconds=1)
            else:
                end = start + (dt.timedelta(days=1) if all_day else dt.timedelta(hours=1))

            rrule_prop = comp.get("rrule"); rdate_prop = comp.get("rdate"); exdate_prop = comp.get("exdate")

            if rrule_prop or rdate_prop:
                rs = rruleset()
                if rrule_prop: rs.rrule(rrulestr(rrule_prop.to_ical().decode("utf-8"), dtstart=start))
                if rdate_prop:
                    rdates = []
                    if isinstance(rdate_prop, list):
                        for rd in rdate_prop: rdates.extend([d.dt for d in getattr(rd,"dts",[])])
                    else:
                        rdates.extend([d.dt for d in getattr(rdate_prop,"dts",[])])
                    for rd in rdates: rs.rdate(_to_aware(rd, tz))
                if exdate_prop:
                    exdates = []
                    if isinstance(exdate_prop, list):
                        for ex in exdate_prop: exdates.extend([d.dt for d in getattr(ex,"dts",[])])
                    else:
                        exdates.extend([d.dt for d in getattr(exdate_prop,"dts",[])])
                    for ex in exdates: rs.exdate(_to_aware(ex, tz))
                occs = rs.between(win_start, win_end, inc=True)
                duration = end - start
                for occ_start in occs:
                    occ_end = occ_start + duration
                    if occ_end < win_start: continue
                    items.append((occ_start, occ_end, str(comp.get("summary","")), str(comp.get("location","")), all_day))
            else:
                if end < win_start or start > win_end: continue
                items.append((start, end, str(comp.get("summary","")), str(comp.get("location","")), all_day))

        items.sort(key=lambda x: (x[0], x[1] or x[0]))
        self._flat = items[:max_events]
        self._last_fetch = time.time()

    async def update(self):
        cfg = self.config
        rotate_seconds = int(cfg.get("rotate_seconds", 8))       # Seitenwechsel
        fetch_interval = int(cfg.get("fetch_interval", 300))     # ICS neu laden
        items_per_page = max(10, int(cfg.get("items_per_page", 10)))  # mind. 10!
        show_location = bool(cfg.get("show_location", False))

        self.refresh = max(2, rotate_seconds)

        if time.time() - self._last_fetch > max(30, fetch_interval):
            try:
                await self._fetch_flat()
            except Exception as e:
                self._html_cache = (
                    f"<div class='card glass error'><div class='title'>{self.name}</div>"
                    f"<div class='sub'>Fehler: {html.escape(str(e))}</div></div>"
                )
                return

        if not self._flat:
            self._html_cache = f"<div class='card glass k-compact'><div class='title'>{self.name}</div><div class='sub'>Keine Termine.</div></div>"
            return

        total_pages = max(1, math.ceil(len(self._flat)/items_per_page))
        page = self._page % total_pages
        start = page*items_per_page
        part = self._flat[start:start+items_per_page]
        self._page = (page + 1) % total_pages

        rows = []
        for s, e, title, loc, all_day in part:
            chip = _chip_day(s.date())
            when = _time_label(s, e, all_day)
            t = html.escape(title or "(ohne Titel)")
            loc_html = f"<span class='loc'> · {html.escape(loc)}</span>" if (show_location and loc) else ""
            rows.append(f"<div class='k-row'><span class='k-daychip'>{chip}</span><span class='k-time'>{when}</span><span class='k-title'>{t}{loc_html}</span></div>")

        dots = "".join("<span class='dot on'></span>" if i==page else "<span class='dot'></span>" for i in range(total_pages))
        pager = f"<div class='k-pager'>{dots}</div>" if total_pages>1 else ""

        self._html_cache = f"""
        <div class="card glass k-compact" data-id="ical">
          <div class="title">{self.name}</div>
          <div class="k-list">{''.join(rows)}</div>
          {pager}
        </div>
        """
