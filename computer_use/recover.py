from __future__ import annotations

from .models import ResolvedTarget, SelectorSpec
from .windows import WindowManager


class RecoveryManager:
    def __init__(self, window_manager: WindowManager | None = None) -> None:
        self.window_manager = window_manager or WindowManager()

    def refocus(self, selector: SelectorSpec) -> bool:
        window = self.window_manager.activate_window(selector)
        return window is not None

    @staticmethod
    def nudge_point(target: ResolvedTarget, attempt: int) -> tuple[int, int]:
        offsets = [
            (0, 0),
            (-4, 0),
            (4, 0),
            (0, -4),
            (0, 4),
            (-6, -6),
            (6, 6),
        ]
        offset = offsets[min(attempt - 1, len(offsets) - 1)]
        return (target.point[0] + offset[0], target.point[1] + offset[1])
