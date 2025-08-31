# widgets/bgslideshow.py
from __future__ import annotations
from pathlib import Path
from typing import Optional
import random

from .base import BaseWidget

ALLOWED = {".jpg", ".jpeg", ".png", ".webp", ".gif"}

class Widget(BaseWidget):
    id = "bgslideshow"
    name = "Background"
    default_refresh = 10

    def __init__(self, config=None):
        super().__init__(config or {})
        root = Path(__file__).resolve().parents[1]
        p = Path(self.config.get("dir", "static/images"))
        self._dir = p if p.is_absolute() else (root / p)
        self._files: list[Path] = []
        self._last_idx: int = -1
        self._prev_src: Optional[str] = None

        # Tuning (kannst du in config.yaml setzen)
        self._darken = float(self.config.get("darken", 0.25))  # 0..1
        self._blur = int(self.config.get("blur", 0))           # Vorderbild
        self._fade_in  = float(self.config.get("fade_inner", 0.62))
        self._fade_out = float(self.config.get("fade_outer", 0.88))

    def _scan(self):
        if not self._dir.exists():
            self._files = []
            return
        self._files = sorted(
            [p for p in self._dir.iterdir() if p.is_file() and p.suffix.lower() in ALLOWED]
        )

    def _pick(self) -> Optional[Path]:
        if not self._files:
            return None
        if self.config.get("shuffle", True):
            if len(self._files) == 1:
                return self._files[0]
            while True:
                i = random.randrange(len(self._files))
                if i != self._last_idx:
                    self._last_idx = i
                    return self._files[i]
        else:
            self._last_idx = (self._last_idx + 1) % len(self._files)
            return self._files[self._last_idx]

    def _to_static_url(self, file: Path) -> Optional[str]:
        root = Path(__file__).resolve().parents[1]
        static_root = root / "static"
        try:
            rel = file.relative_to(static_root)
            return f"/static/{rel.as_posix()}"
        except Exception:
            return None

    async def update(self):
        if not self._files:
            self._scan()
        if not self._files:
            self._html_cache = "<div class='layer fullscreen below'></div>"
            return

        pick = self._pick()
        if not pick:
            self._html_cache = "<div class='layer fullscreen below'></div>"
            return

        new_src = self._to_static_url(pick)
        if not new_src:
            self._html_cache = "<div class='layer fullscreen below'></div>"
            return

        prev_src = self._prev_src or new_src
        self._prev_src = new_src

        # Helligkeitseinstellung (HUD bleibt gut lesbar)
        brightness = max(0.0, 1.0 - min(self._darken, 0.95))

        # Backfill braucht *stets* Blur, damit die „Ränder“ schön wirken
        fill_blur = max(20, self._blur + 16)  # weich genug
        fill_brightness = max(0.0, brightness - 0.05)

        # JS: 4:3/3:4 erkennen, Vorderbild einblenden, Backfill wechseln
        onload_js = (
            "this.style.opacity=1;"
            "const p=this.parentNode;"
            "const fillOld=p.querySelector('.bg-fill.old');"
            "const fillNew=p.querySelector('.bg-fill.new');"
            "if(fillNew){fillNew.style.opacity=1;} if(fillOld){fillOld.style.opacity=0; setTimeout(()=>fillOld.remove(),800);}"
            "const w=this.naturalWidth||0,h=this.naturalHeight||0; const r=w&&h?(w/h):0;"
            "const is43 = (r>1.25&&r<1.45)||(r>0.68&&r<0.80);"
            "this.classList.toggle('center-4x3', is43);"
            # Mask-Fade Parameter durchreichen
            f"this.style.setProperty('--fade-in','{self._fade_in}');"
            f"this.style.setProperty('--fade-out','{self._fade_out}');"
        )

        # Markup:
        #  - bg-fill old  -> geblurter Backdrop (vorheriges Bild), fade-out & remove
        #  - bg-fill new  -> geblurter Backdrop (neues Bild), fade-in & bleibt
        #  - img (vorne)  -> scharf, zentriert (bei 4:3), fade-in
        self._html_cache = f"""
        <div class="layer fullscreen below" style="pointer-events:none;">
          <div class="bg-fill old"
               style="opacity:1; background-image:url('{prev_src}');
                      filter:brightness({fill_brightness}) blur({fill_blur}px);"></div>

          <div class="bg-fill new"
               style="opacity:0; background-image:url('{new_src}');
                      filter:brightness({fill_brightness}) blur({fill_blur}px);"></div>

          <img class="bg-img bg-fore"
               src="{new_src}"
               style="opacity:0; filter:brightness({brightness}) blur({self._blur}px);"
               onload="{onload_js}"
          />
        </div>
        """
