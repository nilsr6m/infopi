import importlib
from typing import Dict
from .base import BaseWidget

def load_widgets(cfg) -> Dict[str, BaseWidget]:
    order = cfg.get("layout", {}).get("widgets", [])
    result: Dict[str, BaseWidget] = {}
    for wid in order:
        try:
            mod = importlib.import_module(f"widgets.{wid}")
        except ModuleNotFoundError:
            continue
        widget_cls = getattr(mod, "Widget", None)
        if not widget_cls:
            continue
        wcfg = cfg.get("widgets", {}).get(wid, {})
        w = widget_cls(config=wcfg)
        result[w.id] = w
    return result