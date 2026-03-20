from __future__ import annotations

import time
from typing import Any, Callable

import numpy as np
import pyperclip
import uiautomation

from .models import ResolvedTarget, VerificationPlan
from .windows import WindowManager


class Verifier:
    def __init__(self, window_manager: WindowManager | None = None) -> None:
        self.window_manager = window_manager or WindowManager()

    def run(
        self,
        plan: VerificationPlan | None,
        before_image: Any | None = None,
        after_image: Any | None = None,
        target: ResolvedTarget | None = None,
    ) -> tuple[bool, dict[str, Any]]:
        if plan is None:
            return True, {}

        if plan.post_delay:
            time.sleep(plan.post_delay)

        details: dict[str, Any] = {}
        success = True

        if plan.expected_window_title:
            matched = self.wait_until(lambda: self.window_title_contains(plan.expected_window_title), timeout=plan.timeout)
            details["window_title"] = matched
            success = success and matched

        if plan.expected_focus_name:
            matched = self.wait_until(lambda: self.focus_name_matches(plan.expected_focus_name), timeout=plan.timeout)
            details["focus_name"] = matched
            success = success and matched

        if plan.expected_clipboard is not None:
            matched = self.wait_until(lambda: pyperclip.paste() == plan.expected_clipboard, timeout=plan.timeout)
            details["clipboard"] = matched
            success = success and matched

        if plan.require_state_change:
            changed = before_image is not None and after_image is not None and self.screen_changed(before_image, after_image)
            details["state_changed"] = changed
            success = success and changed

        if target is not None:
            details["target_source"] = target.source
            details["target_confidence"] = target.confidence

        return success, details

    def window_title_contains(self, expected: str) -> bool:
        active = self.window_manager.get_active_window()
        if active is None:
            return False
        title = self.window_manager._control_name(active)
        return expected.casefold() in title.casefold()

    @staticmethod
    def focus_name_matches(expected: str) -> bool:
        try:
            focused = uiautomation.GetFocusedControl()
            actual = (focused.Name or "").strip()
        except Exception:
            return False
        return expected.casefold() in actual.casefold()

    @staticmethod
    def wait_until(predicate: Callable[[], bool], timeout: float = 3.0, interval: float = 0.2) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            if predicate():
                return True
            time.sleep(interval)
        return False

    @staticmethod
    def screen_changed(before_image: Any, after_image: Any, min_ratio: float = 0.003) -> bool:
        before_gray = np.array(before_image.convert("L"))
        after_gray = np.array(after_image.convert("L"))
        diff = np.abs(before_gray.astype(np.int16) - after_gray.astype(np.int16))
        changed_ratio = float(np.count_nonzero(diff > 12)) / float(diff.size)
        return changed_ratio >= min_ratio
