import time
from typing import Any, Dict

class BaseWidget:
    id: str = "base"
    name: str = "Base"
    default_refresh: int = 60

    def __init__(self, config: Dict[str, Any] | None = None) -> None:
        self.config = config or {}
        self.refresh = int(self.config.get("refresh", self.default_refresh))
        self.next_update = 0.0
        self._html_cache = ""

    async def update(self):
        self._html_cache = f"<div class='card'><div class='title'>{self.name}</div><div>not implemented</div></div>"

    async def render(self) -> str:
        return self._html_cache

    def schedule_next(self, initial: bool = False):
        now = time.time()
        if initial and self.next_update <= 0:
            self.next_update = now + 0.1
        else:
            self.next_update = now + max(1, self.refresh)