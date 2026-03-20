from __future__ import annotations

import math

import pyautogui
import pyperclip

from .models import Rect

pyautogui.MINIMUM_DURATION = 0
pyautogui.MINIMUM_SLEEP = 0
pyautogui.PAUSE = 0


class InputController:
    def __init__(self, failsafe: bool = True) -> None:
        pyautogui.FAILSAFE = failsafe
        self.failsafe = failsafe
        self.screen_width, self.screen_height = pyautogui.size()

    def get_mouse_position(self) -> tuple[int, int]:
        pos = pyautogui.position()
        return (pos.x, pos.y)

    def move_to(self, x: int, y: int, human: bool = False, duration: float | None = None) -> None:
        if duration is None:
            duration = self._human_duration(x, y) if human else 0.0
        tween = pyautogui.easeInOutQuad if human and duration > 0 else None
        pyautogui.moveTo(x, y, duration=duration, tween=tween)

    def click_point(
        self,
        point: tuple[int, int],
        button: str = "left",
        clicks: int = 1,
        interval: float = 0.1,
        human: bool = False,
    ) -> None:
        self.move_to(point[0], point[1], human=human)
        pyautogui.click(x=point[0], y=point[1], button=button, clicks=clicks, interval=interval)

    def click_rect(self, rect: Rect, **kwargs) -> None:
        self.click_point(rect.center, **kwargs)

    def drag(self, start: tuple[int, int], end: tuple[int, int], button: str = "left", duration: float = 0.4) -> None:
        self.move_to(start[0], start[1], human=True)
        pyautogui.dragTo(end[0], end[1], duration=duration, button=button)

    def scroll(self, clicks: int, point: tuple[int, int] | None = None, horizontal: bool = False) -> None:
        if point is not None:
            self.move_to(point[0], point[1], human=False)
        if horizontal:
            pyautogui.hscroll(clicks)
        else:
            pyautogui.scroll(clicks)

    def press(self, key: str, presses: int = 1, interval: float = 0.1) -> None:
        pyautogui.press(key, presses=presses, interval=interval)

    def hotkey(self, *keys: str, interval: float = 0.05) -> None:
        pyautogui.hotkey(*keys, interval=interval)

    def type_text(self, text: str, human: bool = False, wpm: int = 85) -> None:
        interval = self._typing_interval(wpm) if human else 0.0
        pyautogui.write(text, interval=interval)

    def paste_text(self, text: str) -> None:
        pyperclip.copy(text)
        self.hotkey("ctrl", "v")

    def is_safe(self) -> bool:
        if not self.failsafe:
            return True
        x, y = self.get_mouse_position()
        corners = {
            (0, 0),
            (self.screen_width - 1, 0),
            (0, self.screen_height - 1),
            (self.screen_width - 1, self.screen_height - 1),
        }
        return (x, y) not in corners

    def _human_duration(self, x: int, y: int) -> float:
        current_x, current_y = self.get_mouse_position()
        distance = math.dist((current_x, current_y), (x, y))
        return max(0.08, min(0.45, distance / 1800.0))

    @staticmethod
    def _typing_interval(wpm: int) -> float:
        chars_per_second = max(1.0, (wpm * 5) / 60.0)
        return 1.0 / chars_per_second
