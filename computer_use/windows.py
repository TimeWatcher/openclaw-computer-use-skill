from __future__ import annotations

import re
import time
from typing import Any

import pygetwindow as gw
from pywinauto import Desktop
from rapidfuzz import fuzz

from .models import Rect, SelectorSpec


class WindowManager:
    def list_windows(self, backend: str = "uia") -> list[Any]:
        return list(Desktop(backend=backend).windows())

    def get_active_window(self, backend: str = "uia") -> Any | None:
        active = gw.getActiveWindow()
        handle = getattr(active, "_hWnd", None)
        if handle is None:
            return None
        try:
            return Desktop(backend=backend).window(handle=handle)
        except Exception:
            return None

    def find_window(self, selector: SelectorSpec | None = None, backend: str | None = None) -> Any | None:
        selector = selector or SelectorSpec()
        backend = backend or selector.backend
        if selector.window_handle is not None:
            try:
                return Desktop(backend=backend).window(handle=selector.window_handle)
            except Exception:
                return None

        active = self.get_active_window(backend=backend) if selector.prefer_active_window else None
        if active is not None and self._matches_window(active, selector):
            return active

        for window in self.list_windows(backend=backend):
            if self._matches_window(window, selector):
                return window
        return None

    def activate_window(self, selector: SelectorSpec) -> Any | None:
        window = self.find_window(selector)
        if window is None:
            return None
        try:
            window.set_focus()
        except Exception:
            try:
                window.restore()
                window.set_focus()
            except Exception:
                return None
        return window

    def wait_for_window(self, selector: SelectorSpec, timeout: float | None = None) -> Any | None:
        deadline = time.time() + (timeout or selector.timeout)
        while time.time() < deadline:
            window = self.find_window(selector)
            if window is not None:
                return window
            time.sleep(0.2)
        return None

    def get_rect(self, wrapper: Any) -> Rect:
        rect = wrapper.rectangle()
        return Rect(left=int(rect.left), top=int(rect.top), right=int(rect.right), bottom=int(rect.bottom))

    def find_control(self, selector: SelectorSpec, window: Any | None = None) -> Any | None:
        window = window or self.find_window(selector)
        if window is None:
            return None

        descendants = [window] + list(window.descendants())
        matches: list[tuple[float, Any]] = []
        for control in descendants:
            if not self._control_state_ok(control, selector):
                continue
            score = self._score_control(control, selector)
            if score > 0:
                matches.append((score, control))

        if not matches:
            return None

        matches.sort(key=lambda item: item[0], reverse=True)
        index = min(selector.index, len(matches) - 1)
        return matches[index][1]

    def dump_tree(self, selector: SelectorSpec, max_depth: int = 4, max_children: int = 50) -> list[str]:
        window = self.find_window(selector)
        if window is None:
            raise LookupError("Window not found for tree dump.")

        lines: list[str] = []

        def walk(control: Any, depth: int) -> None:
            indent = "  " * depth
            lines.append(
                f"{indent}- name={self._control_name(control)!r} "
                f"type={self._control_type(control)!r} "
                f"auto_id={self._control_auto_id(control)!r} "
                f"class={self._control_class(control)!r}"
            )
            if depth >= max_depth:
                return
            children = list(control.children())
            for child in children[:max_children]:
                walk(child, depth + 1)
            if len(children) > max_children:
                lines.append(f"{indent}  ... ({len(children) - max_children} more children)")

        walk(window, 0)
        return lines

    def _matches_window(self, window: Any, selector: SelectorSpec) -> bool:
        title = self._control_name(window)
        if selector.window_title and selector.window_title.casefold() not in title.casefold():
            return False
        if selector.window_title_regex and re.search(selector.window_title_regex, title, flags=re.IGNORECASE) is None:
            return False
        return True

    def _control_state_ok(self, control: Any, selector: SelectorSpec) -> bool:
        try:
            if selector.require_visible and hasattr(control, "is_visible") and not control.is_visible():
                return False
            if selector.require_enabled and hasattr(control, "is_enabled") and not control.is_enabled():
                return False
        except Exception:
            return False
        return True

    def _score_control(self, control: Any, selector: SelectorSpec) -> float:
        name = self._control_name(control)
        control_type = self._control_type(control)
        class_name = self._control_class(control)
        auto_id = self._control_auto_id(control)

        score = 0.0

        if selector.automation_id:
            if auto_id == selector.automation_id:
                score += 120.0
            else:
                return 0.0

        if selector.control_type:
            if control_type.casefold() == selector.control_type.casefold():
                score += 35.0
            else:
                return 0.0 if not any([selector.name, selector.text, selector.class_name]) else score

        if selector.class_name:
            if class_name.casefold() == selector.class_name.casefold():
                score += 20.0
            else:
                return 0.0 if not any([selector.name, selector.text]) else score

        for expected in (selector.name, selector.text):
            if not expected:
                continue
            if name == expected:
                score += 100.0
                continue
            if name.casefold() == expected.casefold():
                score += 95.0
                continue
            if selector.allow_fuzzy and name:
                score += fuzz.WRatio(name, expected) * 0.7

        if not any([selector.automation_id, selector.name, selector.text, selector.class_name, selector.control_type]):
            score += 1.0

        return score

    @staticmethod
    def _control_name(control: Any) -> str:
        try:
            value = control.window_text()
            if value:
                return str(value)
        except Exception:
            pass
        return str(getattr(getattr(control, "element_info", None), "name", "") or "")

    @staticmethod
    def _control_type(control: Any) -> str:
        element_info = getattr(control, "element_info", None)
        value = getattr(element_info, "control_type", None)
        if value:
            return str(value)
        try:
            return str(control.friendly_class_name())
        except Exception:
            return ""

    @staticmethod
    def _control_class(control: Any) -> str:
        element_info = getattr(control, "element_info", None)
        value = getattr(element_info, "class_name", None)
        if value:
            return str(value)
        return ""

    @staticmethod
    def _control_auto_id(control: Any) -> str:
        element_info = getattr(control, "element_info", None)
        value = getattr(element_info, "automation_id", None)
        if value:
            return str(value)
        return ""
