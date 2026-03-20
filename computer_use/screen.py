from __future__ import annotations

from pathlib import Path

import numpy as np
from mss import mss
from PIL import Image
from screeninfo import get_monitors

from .models import MonitorInfo, Rect


class ScreenCapture:
    def __init__(self) -> None:
        self._sct = mss()

    def list_monitors(self) -> list[MonitorInfo]:
        monitors: list[MonitorInfo] = []
        discovered = list(get_monitors())
        primary = next((item for item in discovered if getattr(item, "is_primary", False)), None)
        for index, monitor in enumerate(discovered):
            rect = Rect.from_xywh(monitor.x, monitor.y, monitor.width, monitor.height)
            is_primary = bool(primary and monitor.x == primary.x and monitor.y == primary.y)
            monitors.append(MonitorInfo(index=index, rect=rect, is_primary=is_primary))
        return monitors

    def primary_monitor(self) -> MonitorInfo:
        monitors = self.list_monitors()
        for monitor in monitors:
            if monitor.is_primary:
                return monitor
        return monitors[0]

    def capture(self, region: Rect | tuple[int, int, int, int] | None = None, path: str | Path | None = None) -> Image.Image:
        rect = self._coerce_region(region) if region is not None else self.primary_monitor().rect
        raw = self._sct.grab(
            {
                "left": rect.left,
                "top": rect.top,
                "width": rect.width,
                "height": rect.height,
            }
        )
        image = Image.frombytes("RGB", raw.size, raw.rgb)
        if path is not None:
            out_path = Path(path)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            image.save(out_path)
        return image

    def capture_array(self, region: Rect | tuple[int, int, int, int] | None = None) -> np.ndarray:
        return np.array(self.capture(region=region))

    @staticmethod
    def _coerce_region(region: Rect | tuple[int, int, int, int]) -> Rect:
        if isinstance(region, Rect):
            return region
        left, top, width, height = region
        return Rect.from_xywh(left, top, width, height)
